"""Artifact Storage - Comprehensive metadata tracking for regeneration"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field, asdict
import uuid

from config import settings
from generators.base import VideoResult

logger = logging.getLogger(__name__)


@dataclass
class ArtifactMetadata:
    """Complete metadata for an artifact, enabling full recreation"""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "video"  # video, image, audio
    
    # File paths
    file_path: str = ""
    thumbnail_path: str = ""
    
    # Generation details (for recreation)
    generator: str = ""
    prompt: str = ""
    negative_prompt: str = ""
    seed: int = -1
    steps: int = 25
    guidance: float = 7.5
    duration: float = 5.0
    width: int = 512
    height: int = 512
    fps: int = 24
    
    # Additional generator-specific settings
    extra_settings: Dict[str, Any] = field(default_factory=dict)
    
    # Storyboard context
    story_id: Optional[str] = None
    scene_id: Optional[str] = None
    shot_id: Optional[str] = None
    
    # Status
    status: str = "complete"  # complete, failed, processing
    error: Optional[str] = None
    
    # Timing
    generation_time: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # User tags/notes
    tags: List[str] = field(default_factory=list)
    notes: str = ""
    favorite: bool = False
    
    def get_recreation_command(self) -> Dict[str, Any]:
        """Get the parameters needed to recreate this artifact"""
        return {
            "generator": self.generator,
            "prompt": self.prompt,
            "negative_prompt": self.negative_prompt,
            "seed": self.seed,
            "steps": self.steps,
            "guidance": self.guidance,
            "duration": self.duration,
            "width": self.width,
            "height": self.height,
            **self.extra_settings
        }


class ArtifactStorage:
    """Manages artifact storage and retrieval"""
    
    def __init__(self):
        self._artifacts_dir = settings.artifacts_dir
        self._index_file = self._artifacts_dir / "index.json"
        self._artifacts: Dict[str, ArtifactMetadata] = {}
        self._load_index()
    
    def _load_index(self):
        """Load artifact index from disk"""
        if self._index_file.exists():
            try:
                with open(self._index_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for item in data:
                        artifact = ArtifactMetadata(**item)
                        self._artifacts[artifact.id] = artifact
                logger.info(f"Loaded {len(self._artifacts)} artifacts from index")
            except Exception as e:
                logger.error(f"Failed to load artifact index: {e}")
    
    def _save_index(self):
        """Save artifact index to disk"""
        try:
            self._artifacts_dir.mkdir(parents=True, exist_ok=True)
            data = [asdict(a) for a in self._artifacts.values()]
            with open(self._index_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Failed to save artifact index: {e}")
    
    async def save(self, result: VideoResult) -> ArtifactMetadata:
        """Save a video result as an artifact"""
        artifact = ArtifactMetadata(
            id=result.id,
            type="video",
            file_path=str(result.video_path) if result.video_path else "",
            thumbnail_path=str(result.thumbnail_path) if result.thumbnail_path else "",
            generator=result.generator,
            prompt=result.prompt,
            negative_prompt=result.negative_prompt,
            seed=result.seed,
            steps=result.steps,
            guidance=result.guidance,
            duration=result.duration,
            width=result.resolution[0],
            height=result.resolution[1],
            story_id=result.story_id,
            scene_id=result.scene_id,
            shot_id=result.shot_id,
            status="complete" if result.success else "failed",
            error=result.error,
            generation_time=result.generation_time,
            created_at=result.created_at.isoformat(),
        )
        
        self._artifacts[artifact.id] = artifact
        self._save_index()
        
        # Also save individual metadata file
        await self._save_artifact_metadata(artifact)
        
        logger.info(f"Saved artifact: {artifact.id}")
        return artifact
    
    async def _save_artifact_metadata(self, artifact: ArtifactMetadata):
        """Save metadata alongside the artifact file"""
        if artifact.file_path:
            meta_path = Path(artifact.file_path).with_suffix('.json')
            with open(meta_path, 'w', encoding='utf-8') as f:
                json.dump(asdict(artifact), f, indent=2, default=str)
    
    async def get(self, artifact_id: str) -> Optional[ArtifactMetadata]:
        """Get artifact by ID"""
        return self._artifacts.get(artifact_id)
    
    async def list(
        self,
        story_id: Optional[str] = None,
        scene_id: Optional[str] = None,
        shot_id: Optional[str] = None,
        generator: Optional[str] = None,
        status: Optional[str] = None,
        favorites_only: bool = False,
        limit: int = 100,
        offset: int = 0
    ) -> List[ArtifactMetadata]:
        """List artifacts with optional filters"""
        filtered = []
        
        for artifact in self._artifacts.values():
            if story_id and artifact.story_id != story_id:
                continue
            if scene_id and artifact.scene_id != scene_id:
                continue
            if shot_id and artifact.shot_id != shot_id:
                continue
            if generator and artifact.generator != generator:
                continue
            if status and artifact.status != status:
                continue
            if favorites_only and not artifact.favorite:
                continue
            filtered.append(artifact)
        
        # Sort by created_at descending
        filtered.sort(key=lambda a: a.created_at, reverse=True)
        
        return filtered[offset:offset + limit]
    
    async def update(self, artifact_id: str, updates: Dict[str, Any]) -> Optional[ArtifactMetadata]:
        """Update artifact metadata"""
        if artifact_id not in self._artifacts:
            return None
        
        artifact = self._artifacts[artifact_id]
        
        # Update allowed fields
        allowed = ['tags', 'notes', 'favorite', 'status']
        for key in allowed:
            if key in updates:
                setattr(artifact, key, updates[key])
        
        self._artifacts[artifact_id] = artifact
        self._save_index()
        await self._save_artifact_metadata(artifact)
        
        return artifact
    
    async def delete(self, artifact_id: str) -> bool:
        """Delete an artifact"""
        if artifact_id not in self._artifacts:
            return False
        
        artifact = self._artifacts[artifact_id]
        
        # Delete files
        if artifact.file_path:
            file_path = Path(artifact.file_path)
            if file_path.exists():
                file_path.unlink()
            meta_path = file_path.with_suffix('.json')
            if meta_path.exists():
                meta_path.unlink()
        
        if artifact.thumbnail_path:
            thumb_path = Path(artifact.thumbnail_path)
            if thumb_path.exists():
                thumb_path.unlink()
        
        del self._artifacts[artifact_id]
        self._save_index()
        
        logger.info(f"Deleted artifact: {artifact_id}")
        return True
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get storage statistics"""
        total = len(self._artifacts)
        by_generator = {}
        by_status = {}
        total_duration = 0.0
        total_gen_time = 0.0
        
        for artifact in self._artifacts.values():
            gen = artifact.generator
            by_generator[gen] = by_generator.get(gen, 0) + 1
            by_status[artifact.status] = by_status.get(artifact.status, 0) + 1
            total_duration += artifact.duration
            total_gen_time += artifact.generation_time
        
        return {
            "total_artifacts": total,
            "by_generator": by_generator,
            "by_status": by_status,
            "total_video_duration": round(total_duration, 1),
            "total_generation_time": round(total_gen_time, 1),
        }
    
    async def search(self, query: str, limit: int = 50) -> List[ArtifactMetadata]:
        """Search artifacts by prompt or notes"""
        query_lower = query.lower()
        results = []
        
        for artifact in self._artifacts.values():
            if (query_lower in artifact.prompt.lower() or 
                query_lower in artifact.notes.lower() or
                any(query_lower in tag.lower() for tag in artifact.tags)):
                results.append(artifact)
        
        results.sort(key=lambda a: a.created_at, reverse=True)
        return results[:limit]


# Global instance
artifact_storage = ArtifactStorage()
