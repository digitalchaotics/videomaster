"""Queue Manager - coordinates job execution"""

import asyncio
import logging
from collections import deque
from datetime import datetime
from typing import Dict, List, Optional, Callable
from pathlib import Path

from .models import GenerationJob, JobStatus, JobType
from .storage import QueueStorage
from generators.manager import generator_manager
from config import settings

logger = logging.getLogger(__name__)


class QueueManager:
    """
    Manages video generation job queue with separate handling for:
    - Local GPU jobs: FIFO queue (one at a time)
    - Remote cloud jobs: Parallel execution (no GPU constraints)
    """
    
    def __init__(self):
        self.local_queue: deque[GenerationJob] = deque()  # FIFO queue
        self.remote_jobs: Dict[str, GenerationJob] = {}   # job_id -> job
        self.all_jobs: Dict[str, GenerationJob] = {}      # All jobs for quick lookup
        
        self.active_local_job: Optional[GenerationJob] = None
        self.cancelled_jobs: set = set()  # Track cancelled job IDs
        self.lock = asyncio.Lock()
        self.storage = QueueStorage(settings.data_dir / "queue.json")
        
        # Progress callbacks for WebSocket updates
        self.progress_callbacks: List[Callable] = []
        
        # Worker tasks
        self.local_worker_task: Optional[asyncio.Task] = None
        self.remote_worker_tasks: Dict[str, asyncio.Task] = {}
    
    async def initialize(self):
        """Initialize queue manager and restore previous state"""
        logger.info("Initializing queue manager...")
        
        # Load persisted jobs
        jobs = await self.storage.load_jobs()
        
        for job in jobs:
            # Reset running jobs to queued (server was restarted)
            if job.status == JobStatus.RUNNING:
                job.status = JobStatus.QUEUED
                job.progress = 0.0
                job.progress_message = "Restored after restart"
            
            # Add to appropriate queue
            if job.status in (JobStatus.QUEUED, JobStatus.RUNNING):
                if job.job_type == JobType.LOCAL:
                    self.local_queue.append(job)
                else:
                    self.remote_jobs[job.job_id] = job
            
            self.all_jobs[job.job_id] = job
        
        # Start workers
        self.local_worker_task = asyncio.create_task(self._process_local_queue())
        
        logger.info(f"Queue manager initialized with {len(self.local_queue)} local, {len(self.remote_jobs)} remote jobs")
    
    async def submit_job(self, job: GenerationJob) -> str:
        """Submit a new job to the queue"""
        async with self.lock:
            self.all_jobs[job.job_id] = job
            
            if job.job_type == JobType.LOCAL:
                self.local_queue.append(job)
                logger.info(f"Queued local job {job.job_id} ({job.generator_id})")
            else:
                self.remote_jobs[job.job_id] = job
                # Start remote job immediately
                task = asyncio.create_task(self._process_remote_job(job))
                self.remote_worker_tasks[job.job_id] = task
                logger.info(f"Started remote job {job.job_id} ({job.generator_id})")
            
            await self._save_queue()
            await self._notify_progress(job.job_id, 0.0, "Job queued")
        
        return job.job_id
    
    async def get_job(self, job_id: str) -> Optional[GenerationJob]:
        """Get job by ID"""
        return self.all_jobs.get(job_id)
    
    async def list_jobs(self, status: Optional[JobStatus] = None, limit: int = 100) -> List[GenerationJob]:
        """List jobs, optionally filtered by status"""
        jobs = list(self.all_jobs.values())
        
        if status:
            jobs = [j for j in jobs if j.status == status]
        
        # Sort by queued_at descending (newest first)
        jobs.sort(key=lambda j: j.queued_at, reverse=True)
        
        return jobs[:limit]
    
    async def cancel_job(self, job_id: str) -> bool:
        """Cancel a job"""
        async with self.lock:
            job = self.all_jobs.get(job_id)
            if not job:
                return False
            
            if job.status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED):
                return False  # Already finished
            
            # Mark as cancelled
            job.status = JobStatus.CANCELLED
            job.completed_at = datetime.now()
            job.error = "Cancelled by user"
            
            # Add to cancelled set for running jobs to check
            self.cancelled_jobs.add(job_id)
            
            # Remove from queues
            if job.job_type == JobType.LOCAL:
                try:
                    self.local_queue.remove(job)
                except ValueError:
                    pass  # Not in queue (maybe running)
            else:
                self.remote_jobs.pop(job_id, None)
                # Cancel task if running
                task = self.remote_worker_tasks.pop(job_id, None)
                if task:
                    task.cancel()
            
            await self._save_queue()
            await self._notify_progress(job_id, 1.0, "Cancelled")
            
            logger.info(f"Cancelled job {job_id}")
            return True
    
    async def update_progress(self, job_id: str, progress: float, message: str):
        """Update job progress"""
        job = self.all_jobs.get(job_id)
        if job:
            job.progress = max(0.0, min(1.0, progress))
            job.progress_message = message
            await self._notify_progress(job_id, progress, message)
    
    def register_progress_callback(self, callback: Callable):
        """Register callback for progress updates (for WebSocket)"""
        self.progress_callbacks.append(callback)
    
    def is_job_cancelled(self, job_id: str) -> bool:
        """Check if a job has been cancelled"""
        return job_id in self.cancelled_jobs
    
    async def _process_local_queue(self):
        """Worker: process local GPU jobs one at a time (FIFO)"""
        logger.info("Local queue worker started")
        
        while True:
            try:
                # Wait for a job
                while not self.local_queue:
                    await asyncio.sleep(1)
                
                async with self.lock:
                    if not self.local_queue:
                        continue
                    
                    job = self.local_queue.popleft()
                    self.active_local_job = job
                
                # Process job
                await self._execute_job(job)
                
                async with self.lock:
                    self.active_local_job = None
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in local queue worker: {e}")
                await asyncio.sleep(1)
    
    async def _process_remote_job(self, job: GenerationJob):
        """Worker: process a remote job (can run many in parallel)"""
        try:
            await self._execute_job(job)
        finally:
            self.remote_jobs.pop(job.job_id, None)
            self.remote_worker_tasks.pop(job.job_id, None)
    
    async def _execute_job(self, job: GenerationJob):
        """Execute a single generation job"""
        try:
            # Check if already cancelled before starting
            if self.is_job_cancelled(job.job_id):
                job.status = JobStatus.CANCELLED
                job.completed_at = datetime.now()
                job.error = "Cancelled before execution"
                logger.info(f"Job {job.job_id} was cancelled before execution")
                return
            
            # Update status
            job.status = JobStatus.RUNNING
            job.started_at = datetime.now()
            await self._save_queue()
            await self._notify_progress(job.job_id, 0.1, f"Starting {job.generator_id} generation...")
            
            logger.info(f"Executing job {job.job_id}: {job.generator_id}")
            
            # Capture the running loop for the callback
            loop = asyncio.get_running_loop()

            # Create progress callback
            def sync_callback(step: int, total_steps: int, logs: Dict = None):
                # Check for cancellation
                if self.is_job_cancelled(job.job_id):
                    raise RuntimeError("Job cancelled by user")
                
                # Update progress
                progress = step / total_steps
                message = f"Generating... {int(progress * 100)}%"
                
                # Fire and forget progress update
                asyncio.run_coroutine_threadsafe(
                    self.update_progress(job.job_id, progress, message),
                    loop
                )

            # Generate video
            result = await generator_manager.generate(
                generator_id=job.generator_id,
                prompt=job.prompt,
                negative_prompt=job.negative_prompt,
                duration=job.duration,
                resolution=(job.width, job.height),
                steps=job.steps,
                guidance=job.guidance,
                seed=job.seed,
                image_path=Path(job.image_path) if job.image_path else None,
                model_id=job.fal_model,  # For fal.ai
                callback=sync_callback,
            )
            
            # Check if cancelled after generation
            if self.is_job_cancelled(job.job_id):
                job.status = JobStatus.CANCELLED
                job.completed_at = datetime.now()
                job.error = "Cancelled after generation"
                logger.info(f"Job {job.job_id} was cancelled after generation")
                return
            
            # Store result
            job.result = result.to_dict()
            
            if result.success:
                job.status = JobStatus.COMPLETED
                job.completed_at = datetime.now()
                job.progress = 1.0
                job.progress_message = "Generation complete"
                
                # Import here to avoid circular dependency
                from artifacts.storage import artifact_storage
                await artifact_storage.save(result)
                
                logger.info(f"Job {job.job_id} completed successfully")
            else:
                job.status = JobStatus.FAILED
                job.completed_at = datetime.now()
                job.error = result.error
                job.progress_message = f"Failed: {result.error}"
                logger.error(f"Job {job.job_id} failed: {result.error}")
            
        except RuntimeError as e:
            if "cancelled" in str(e).lower():
                job.status = JobStatus.CANCELLED
                job.completed_at = datetime.now()
                job.error = "Cancelled by user"
                job.progress_message = "Cancelled"
                logger.info(f"Job {job.job_id} cancelled during execution")
            else:
                job.status = JobStatus.FAILED
                job.completed_at = datetime.now()
                job.error = str(e)
                job.progress_message = f"Error: {str(e)}"
                logger.error(f"Job {job.job_id} failed with exception: {e}")
        except Exception as e:
            job.status = JobStatus.FAILED
            job.completed_at = datetime.now()
            job.error = str(e)
            job.progress_message = f"Error: {str(e)}"
            logger.error(f"Job {job.job_id} failed with exception: {e}")
        
        finally:
            # Clean up cancelled flag
            self.cancelled_jobs.discard(job.job_id)
            await self._save_queue()
            await self._notify_progress(job.job_id, job.progress, job.progress_message)
    
    async def _save_queue(self):
        """Save queue state to disk"""
        all_jobs = list(self.all_jobs.values())
        await self.storage.save_jobs(all_jobs)
    
    async def _notify_progress(self, job_id: str, progress: float, message: str):
        """Notify registered callbacks of progress update"""
        for callback in self.progress_callbacks:
            try:
                await callback(job_id, progress, message)
            except Exception as e:
                logger.error(f"Error in progress callback: {e}")
    
    async def cleanup(self):
        """Cleanup resources"""
        if self.local_worker_task:
            self.local_worker_task.cancel()
        
        for task in self.remote_worker_tasks.values():
            task.cancel()
        
        await self._save_queue()


# Global instance
queue_manager = QueueManager()
