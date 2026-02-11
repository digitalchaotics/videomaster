"""Base classes for video generators"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional, List, Dict, Any, Callable
import uuid


class GeneratorType(str, Enum):
    """Types of generators"""
    LOCAL = "local"
    CLOUD = "cloud"


@dataclass
class GeneratorCapabilities:
    """Describes what a generator can do"""
    name: str
    display_name: str
    type: GeneratorType
    text_to_video: bool = True
    image_to_video: bool = False
    
    # Constraints
    min_duration: float = 2.0
    max_duration: float = 10.0
    min_resolution: tuple = (256, 256)
    max_resolution: tuple = (1280, 720)
    supported_aspect_ratios: List[str] = field(default_factory=lambda: ["16:9", "9:16", "1:1"])
    
    # Parameter ranges
    min_steps: int = 1
    max_steps: int = 100
    default_steps: int = 25
    min_guidance: float = 1.0
    max_guidance: float = 20.0
    default_guidance: float = 7.5
    
    # Performance estimates
    vram_required_gb: float = 8.0
    estimated_time_per_second: float = 60.0  # seconds of compute per second of video
    
    # Additional features
    supports_negative_prompt: bool = True
    supports_seed: bool = True
    supports_audio: bool = False


@dataclass
class VideoResult:
    """Result of a video generation"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    success: bool = True
    video_path: Optional[Path] = None
    thumbnail_path: Optional[Path] = None
    error: Optional[str] = None
    
    # Generation details for recreation
    generator: str = ""
    prompt: str = ""
    negative_prompt: str = ""
    seed: int = -1
    steps: int = 25
    guidance: float = 7.5
    duration: float = 5.0
    resolution: tuple = (512, 512)
    
    # Timing
    created_at: datetime = field(default_factory=datetime.now)
    generation_time: float = 0.0  # seconds
    
    # Context (optional storyboard links)
    story_id: Optional[str] = None
    scene_id: Optional[str] = None
    shot_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "id": self.id,
            "success": self.success,
            "video_path": str(self.video_path) if self.video_path else None,
            "thumbnail_path": str(self.thumbnail_path) if self.thumbnail_path else None,
            "error": self.error,
            "generator": self.generator,
            "prompt": self.prompt,
            "negative_prompt": self.negative_prompt,
            "seed": self.seed,
            "steps": self.steps,
            "guidance": self.guidance,
            "duration": self.duration,
            "resolution": list(self.resolution),
            "created_at": self.created_at.isoformat(),
            "generation_time": self.generation_time,
            "story_id": self.story_id,
            "scene_id": self.scene_id,
            "shot_id": self.shot_id,
        }


class BaseGenerator(ABC):
    """Abstract base class for all video generators"""
    
    def __init__(self):
        self._loaded = False
        self._model = None
    
    @abstractmethod
    def get_capabilities(self) -> GeneratorCapabilities:
        """Return the capabilities of this generator"""
        pass
    
    @abstractmethod
    async def load(self) -> bool:
        """Load the model into memory. Returns True if successful."""
        pass
    
    @abstractmethod
    async def unload(self) -> None:
        """Unload the model from memory to free resources"""
        pass
    
    @abstractmethod
    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        duration: float = 5.0,
        resolution: tuple = (512, 512),
        steps: int = 25,
        guidance: float = 7.5,
        seed: int = -1,
        image_path: Optional[Path] = None,  # For image-to-video
        callback: Optional[Callable[[int, int, Dict], None]] = None,
        **kwargs
    ) -> VideoResult:
        """
        Generate a video from the given prompt.
        
        Args:
            prompt: Text description of the video to generate
            negative_prompt: Things to avoid in generation
            duration: Video duration in seconds
            resolution: (width, height) tuple
            steps: Number of inference steps
            guidance: Guidance scale (higher = more prompt adherence)
            seed: Random seed (-1 for random)
            image_path: Optional starting image for img2vid
            **kwargs: Generator-specific parameters
            
        Returns:
            VideoResult with paths and metadata
        """
        pass
    
    def is_loaded(self) -> bool:
        """Check if model is currently loaded"""
        return self._loaded
    
    def estimate_time(self, duration: float, resolution: tuple, steps: int) -> float:
        """Estimate generation time in seconds"""
        caps = self.get_capabilities()
        pixels = resolution[0] * resolution[1]
        base_pixels = 512 * 512
        pixel_factor = pixels / base_pixels
        step_factor = steps / caps.default_steps
        
        return duration * caps.estimated_time_per_second * pixel_factor * step_factor
    
    def validate_params(
        self,
        duration: float,
        resolution: tuple,
        steps: int,
        guidance: float
    ) -> Dict[str, Any]:
        """Validate and clamp parameters to valid ranges"""
        caps = self.get_capabilities()
        
        return {
            "duration": max(caps.min_duration, min(caps.max_duration, duration)),
            "resolution": (
                max(caps.min_resolution[0], min(caps.max_resolution[0], resolution[0])),
                max(caps.min_resolution[1], min(caps.max_resolution[1], resolution[1]))
            ),
            "steps": max(caps.min_steps, min(caps.max_steps, steps)),
            "guidance": max(caps.min_guidance, min(caps.max_guidance, guidance))
        }
