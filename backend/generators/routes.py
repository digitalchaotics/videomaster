"""Generator API Routes"""

import time
import uuid
from typing import Optional
from pathlib import Path
from fastapi import APIRouter, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from .manager import generator_manager
from artifacts.storage import artifact_storage
from job_queue.manager import queue_manager
from job_queue.models import GenerationJob, JobType, JobStatus

router = APIRouter()


class GenerateRequest(BaseModel):
    """Video generation request"""
    generator: str
    prompt: str
    negative_prompt: str = ""
    duration: float = 5.0
    width: int = 512
    height: int = 512
    steps: int = 25
    guidance: float = 7.5
    seed: int = -1
    image_path: Optional[str] = None
    
    # For fal.ai
    fal_model: Optional[str] = None
    
    # For storyboard context
    story_id: Optional[str] = None
    scene_id: Optional[str] = None
    shot_id: Optional[str] = None


class BatchGenerateRequest(BaseModel):
    """Batch generation request for variants"""
    prompt: str
    negative_prompt: str = ""
    duration: float = 5.0
    width: int = 512
    height: int = 512
    
    # List of generators to use
    generators: list[str]
    
    # Settings per generator (optional overrides)
    settings: dict = {}
    
    # How many variants per generator
    variants_per_generator: int = 1
    
    # Storyboard context
    story_id: Optional[str] = None
    scene_id: Optional[str] = None
    shot_id: Optional[str] = None


@router.get("")
async def list_generators():
    """List all available generators"""
    return generator_manager.list_generators()


# Job routes MUST come BEFORE /{generator_id} to avoid conflicts
@router.get("/jobs")
async def list_jobs(status: Optional[str] = None, limit: int = 100):
    """List all jobs"""
    from job_queue.models import JobStatus
    job_status = JobStatus(status) if status else None
    jobs = await queue_manager.list_jobs(status=job_status, limit=limit)
    return [job.to_dict() for job in jobs]


@router.get("/jobs/{job_id}")
async def get_job_status_route(job_id: str):
    """Get job status"""
    job = await queue_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
    return job.to_dict()


@router.delete("/jobs/{job_id}")
async def cancel_job_route(job_id: str):
    """Cancel a job"""
    success = await queue_manager.cancel_job(job_id)
    if not success:
        raise HTTPException(status_code=400, detail="Job cannot be cancelled")
    return {"success": True, "message": "Job cancelled"}


@router.get("/{generator_id}")
async def get_generator(generator_id: str):
    """Get specific generator info"""
    caps = generator_manager.get_capabilities(generator_id)
    if not caps:
        raise HTTPException(status_code=404, detail=f"Generator not found: {generator_id}")
    
    return {
        "id": generator_id,
        "name": caps.display_name,
        "type": caps.type.value,
        "capabilities": {
            "text_to_video": caps.text_to_video,
            "image_to_video": caps.image_to_video,
            "min_duration": caps.min_duration,
            "max_duration": caps.max_duration,
            "min_resolution": caps.min_resolution,
            "max_resolution": caps.max_resolution,
            "min_steps": caps.min_steps,
            "max_steps": caps.max_steps,
            "default_steps": caps.default_steps,
            "min_guidance": caps.min_guidance,
            "max_guidance": caps.max_guidance,
            "default_guidance": caps.default_guidance,
            "vram_required_gb": caps.vram_required_gb,
            "supports_negative_prompt": caps.supports_negative_prompt,
            "supports_seed": caps.supports_seed,
            "supports_audio": caps.supports_audio,
        }
    }


@router.get("/fal/models")
async def list_fal_models():
    """List available fal.ai models"""
    from .fal_client import FAL_MODELS
    return [
        {
            "id": model_id,
            "name": info["name"],
            "text_to_video": info["t2v"],
            "image_to_video": info["i2v"],
            "max_duration": info["max_duration"],
            "cost_per_second": info.get("cost_per_second", 0.10),
            "supports_audio": info.get("supports_audio", False),
        }
        for model_id, info in FAL_MODELS.items()
    ]


@router.post("/generate")
async def generate_video(request: GenerateRequest):
    """Queue a video generation job"""
    try:
        # Determine job type based on generator
        job_type = JobType.REMOTE if request.generator == "fal" else JobType.LOCAL
        
        # Create job
        job = GenerationJob(
            job_id=f"{request.generator}_{int(time.time())}_{uuid.uuid4().hex[:8]}",
            job_type=job_type,
            generator_id=request.generator,
            prompt=request.prompt,
            negative_prompt=request.negative_prompt,
            duration=request.duration,
            width=request.width,
            height=request.height,
            steps=request.steps,
            guidance=request.guidance,
            seed=request.seed,
            image_path=request.image_path,
            fal_model=request.fal_model,
            story_id=request.story_id,
            scene_id=request.scene_id,
            shot_id=request.shot_id,
        )
        
        # Submit to queue
        job_id = await queue_manager.submit_job(job)
        
        return {
            "job_id": job_id,
            "status": "queued",
            "message": f"Job queued for {request.generator} generation"
        }
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/batch")
async def batch_generate(request: BatchGenerateRequest, background_tasks: BackgroundTasks):
    """Queue batch generation of variants"""
    
    job_id = f"batch_{int(__import__('time').time())}"
    
    async def run_batch():
        results = []
        for gen_id in request.generators:
            gen_settings = request.settings.get(gen_id, {})
            
            for i in range(request.variants_per_generator):
                # Use different seed for each variant
                seed = gen_settings.get("seed", -1)
                if seed == -1 and i > 0:
                    import random
                    seed = random.randint(0, 2**32 - 1)
                
                result = await generator_manager.generate(
                    generator_id=gen_id,
                    prompt=request.prompt,
                    negative_prompt=request.negative_prompt,
                    duration=request.duration,
                    resolution=(request.width, request.height),
                    steps=gen_settings.get("steps", 25),
                    guidance=gen_settings.get("guidance", 7.5),
                    seed=seed,
                )
                
                result.story_id = request.story_id
                result.scene_id = request.scene_id
                result.shot_id = request.shot_id
                
                if result.success:
                    await artifact_storage.save(result)
                
                results.append(result.to_dict())
        
        return results
    
    background_tasks.add_task(run_batch)
    
    return {"job_id": job_id, "status": "queued", "total": len(request.generators) * request.variants_per_generator}


@router.get("/jobs/{job_id}")
async def get_job_status(job_id: str):
    """Get job status"""
    job = await queue_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job not found: {job_id}")
    return job.to_dict()


@router.get("/jobs")
async def list_jobs(status: Optional[str] = None, limit: int = 100):
    """List all jobs"""
    job_status = JobStatus(status) if status else None
    jobs = await queue_manager.list_jobs(status=job_status, limit=limit)
    return [job.to_dict() for job in jobs]


@router.delete("/jobs/{job_id}")
async def cancel_job(job_id: str):
    """Cancel a job"""
    success = await queue_manager.cancel_job(job_id)
    if not success:
        raise HTTPException(status_code=400, detail="Job cannot be cancelled")
    return {"success": True, "message": "Job cancelled"}


@router.websocket("/ws/queue")
async def queue_websocket(websocket: WebSocket):
    """WebSocket for real-time queue updates"""
    await websocket.accept()
    
    async def send_update(job_id: str, progress: float, message: str):
        try:
            await websocket.send_json({
                "job_id": job_id,
                "progress": progress,
                "message": message
            })
        except:
            pass
    
    queue_manager.register_progress_callback(send_update)
    
    try:
        while True:
            # Keep connection alive
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass


@router.get("/estimate/{generator_id}")
async def estimate_time(
    generator_id: str,
    duration: float = 5.0,
    width: int = 512,
    height: int = 512,
    steps: int = 25
):
    """Estimate generation time"""
    caps = generator_manager.get_capabilities(generator_id)
    if not caps:
        raise HTTPException(status_code=404, detail=f"Generator not found: {generator_id}")
    
    # Simple estimation
    pixels = width * height
    base_pixels = 512 * 512
    pixel_factor = pixels / base_pixels
    step_factor = steps / caps.default_steps
    
    estimated_seconds = duration * caps.estimated_time_per_second * pixel_factor * step_factor
    
    return {
        "generator": generator_id,
        "estimated_seconds": round(estimated_seconds, 1),
        "estimated_minutes": round(estimated_seconds / 60, 2),
    }
