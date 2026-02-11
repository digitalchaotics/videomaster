"""Queue Storage - persistent job queue"""

import json
import aiofiles
import logging
from pathlib import Path
from typing import List
from .models import GenerationJob

logger = logging.getLogger(__name__)


class QueueStorage:
    """Handles persistent storage of job queue"""
    
    def __init__(self, filepath: Path):
        self.filepath = filepath
        self.filepath.parent.mkdir(parents=True, exist_ok=True)
    
    async def save_jobs(self, jobs: List[GenerationJob]):
        """Save all jobs to disk"""
        try:
            data = [job.model_dump(mode='json') for job in jobs]
            
            async with aiofiles.open(self.filepath, 'w') as f:
                await f.write(json.dumps(data, indent=2, default=str))
            
            logger.debug(f"Saved {len(jobs)} jobs to {self.filepath}")
        except Exception as e:
            logger.error(f"Failed to save queue: {e}")
    
    async def load_jobs(self) -> List[GenerationJob]:
        """Load jobs from disk"""
        if not self.filepath.exists():
            return []
        
        try:
            async with aiofiles.open(self.filepath, 'r') as f:
                content = await f.read()
                data = json.loads(content)
            
            jobs = [GenerationJob(**job_data) for job_data in data]
            logger.info(f"Loaded {len(jobs)} jobs from {self.filepath}")
            return jobs
            
        except Exception as e:
            logger.error(f"Failed to load queue: {e}")
            return []
