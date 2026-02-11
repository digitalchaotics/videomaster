"""Job Queue Data Models"""

from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    """Status of a generation job"""
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobType(str, Enum):
    """Type of generation job"""
    LOCAL = "local"    # Local GPU generation (FIFO queue)
    REMOTE = "remote"  # Remote cloud generation (parallel)


class GenerationJob(BaseModel):
    """Video generation job"""
    
    # Job metadata
    job_id: str
    status: JobStatus = JobStatus.QUEUED
    job_type: JobType
    
    # Generator and parameters
    generator_id: str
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
    
    # Progress tracking
    progress: float = Field(default=0.0, ge=0.0, le=1.0)
    progress_message: str = ""
    
    # Timestamps
    queued_at: datetime = Field(default_factory=datetime.now)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Results
    result: Optional[Dict[str, Any]] = None  # VideoResult dict when completed
    error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for API responses"""
        data = self.model_dump()
        # Convert datetime to ISO strings
        data["queued_at"] = self.queued_at.isoformat()
        data["started_at"] = self.started_at.isoformat() if self.started_at else None
        data["completed_at"] = self.completed_at.isoformat() if self.completed_at else None
        return data
