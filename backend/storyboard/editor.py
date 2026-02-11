"""Storyboard Editor - CRUD operations for storyboard elements"""

import json
import logging
from pathlib import Path
from typing import Optional, List
from datetime import datetime

from .models import Story, Scene, Shot, Character
from config import settings

logger = logging.getLogger(__name__)


class StoryboardEditor:
    """Manages storyboard CRUD operations and persistence"""
    
    def __init__(self):
        self._stories_dir = settings.storyboards_dir
        self._stories_dir.mkdir(parents=True, exist_ok=True)
    
    def _story_path(self, story_id: str) -> Path:
        """Get path to story file"""
        return self._stories_dir / f"{story_id}.json"
    
    # === Story Operations ===
    
    async def create_story(self, title: str, synopsis: str = "") -> Story:
        """Create a new story"""
        story = Story(title=title, synopsis=synopsis)
        await self.save_story(story)
        logger.info(f"Created story: {story.id} - {title}")
        return story
    
    async def save_story(self, story: Story) -> None:
        """Save story to disk"""
        story.updated_at = datetime.now()
        path = self._story_path(story.id)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(story.model_dump(mode='json'), f, indent=2, default=str)
    
    async def get_story(self, story_id: str) -> Optional[Story]:
        """Load a story by ID"""
        path = self._story_path(story_id)
        if not path.exists():
            return None
        
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        return Story(**data)
    
    async def list_stories(self) -> List[dict]:
        """List all stories (basic info only)"""
        stories = []
        for path in self._stories_dir.glob("*.json"):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                stories.append({
                    "id": data["id"],
                    "title": data["title"],
                    "synopsis": data.get("synopsis", ""),
                    "status": data.get("status", "draft"),
                    "scene_count": len(data.get("scenes", [])),
                    "character_count": len(data.get("characters", [])),
                    "created_at": data.get("created_at"),
                    "updated_at": data.get("updated_at"),
                })
            except Exception as e:
                logger.warning(f"Failed to read story {path}: {e}")
        
        return sorted(stories, key=lambda x: x.get("updated_at", ""), reverse=True)
    
    async def delete_story(self, story_id: str) -> bool:
        """Delete a story"""
        path = self._story_path(story_id)
        if path.exists():
            path.unlink()
            logger.info(f"Deleted story: {story_id}")
            return True
        return False
    
    # === Character Operations ===
    
    async def add_character(self, story_id: str, character: Character) -> Optional[Character]:
        """Add a character to a story"""
        story = await self.get_story(story_id)
        if not story:
            return None
        
        story.characters.append(character)
        await self.save_story(story)
        logger.info(f"Added character {character.name} to story {story_id}")
        return character
    
    async def update_character(self, story_id: str, character_id: str, updates: dict) -> Optional[Character]:
        """Update a character"""
        story = await self.get_story(story_id)
        if not story:
            return None
        
        for i, char in enumerate(story.characters):
            if char.id == character_id:
                # Update fields
                for key, value in updates.items():
                    if hasattr(char, key):
                        setattr(char, key, value)
                char.updated_at = datetime.now()
                story.characters[i] = char
                await self.save_story(story)
                return char
        
        return None
    
    async def delete_character(self, story_id: str, character_id: str) -> bool:
        """Delete a character from a story"""
        story = await self.get_story(story_id)
        if not story:
            return False
        
        story.characters = [c for c in story.characters if c.id != character_id]
        await self.save_story(story)
        return True
    
    # === Scene Operations ===
    
    async def add_scene(self, story_id: str, scene: Scene) -> Optional[Scene]:
        """Add a scene to a story"""
        story = await self.get_story(story_id)
        if not story:
            return None
        
        scene.story_id = story_id
        scene.order = len(story.scenes)
        story.scenes.append(scene)
        await self.save_story(story)
        logger.info(f"Added scene {scene.title} to story {story_id}")
        return scene
    
    async def update_scene(self, story_id: str, scene_id: str, updates: dict) -> Optional[Scene]:
        """Update a scene"""
        story = await self.get_story(story_id)
        if not story:
            return None
        
        for i, scene in enumerate(story.scenes):
            if scene.id == scene_id:
                for key, value in updates.items():
                    if hasattr(scene, key) and key != 'shots':
                        setattr(scene, key, value)
                scene.updated_at = datetime.now()
                story.scenes[i] = scene
                await self.save_story(story)
                return scene
        
        return None
    
    async def delete_scene(self, story_id: str, scene_id: str) -> bool:
        """Delete a scene from a story"""
        story = await self.get_story(story_id)
        if not story:
            return False
        
        story.scenes = [s for s in story.scenes if s.id != scene_id]
        # Reorder remaining scenes
        for i, scene in enumerate(story.scenes):
            scene.order = i
        
        await self.save_story(story)
        return True
    
    async def reorder_scenes(self, story_id: str, scene_ids: List[str]) -> bool:
        """Reorder scenes by providing ordered list of IDs"""
        story = await self.get_story(story_id)
        if not story:
            return False
        
        scene_map = {s.id: s for s in story.scenes}
        reordered = []
        for i, sid in enumerate(scene_ids):
            if sid in scene_map:
                scene_map[sid].order = i
                reordered.append(scene_map[sid])
        
        story.scenes = reordered
        await self.save_story(story)
        return True
    
    # === Shot Operations ===
    
    async def add_shot(self, story_id: str, scene_id: str, shot: Shot) -> Optional[Shot]:
        """Add a shot to a scene"""
        story = await self.get_story(story_id)
        if not story:
            return None
        
        for scene in story.scenes:
            if scene.id == scene_id:
                shot.scene_id = scene_id
                shot.order = len(scene.shots)
                scene.shots.append(shot)
                await self.save_story(story)
                logger.info(f"Added shot to scene {scene_id}")
                return shot
        
        return None
    
    async def update_shot(self, story_id: str, scene_id: str, shot_id: str, updates: dict) -> Optional[Shot]:
        """Update a shot"""
        story = await self.get_story(story_id)
        if not story:
            return None
        
        for scene in story.scenes:
            if scene.id == scene_id:
                for i, shot in enumerate(scene.shots):
                    if shot.id == shot_id:
                        for key, value in updates.items():
                            if hasattr(shot, key):
                                setattr(shot, key, value)
                        shot.updated_at = datetime.now()
                        scene.shots[i] = shot
                        await self.save_story(story)
                        return shot
        
        return None
    
    async def delete_shot(self, story_id: str, scene_id: str, shot_id: str) -> bool:
        """Delete a shot from a scene"""
        story = await self.get_story(story_id)
        if not story:
            return False
        
        for scene in story.scenes:
            if scene.id == scene_id:
                scene.shots = [s for s in scene.shots if s.id != shot_id]
                for i, shot in enumerate(scene.shots):
                    shot.order = i
                await self.save_story(story)
                return True
        
        return False
    
    async def reorder_shots(self, story_id: str, scene_id: str, shot_ids: List[str]) -> bool:
        """Reorder shots within a scene"""
        story = await self.get_story(story_id)
        if not story:
            return False
        
        for scene in story.scenes:
            if scene.id == scene_id:
                shot_map = {s.id: s for s in scene.shots}
                reordered = []
                for i, sid in enumerate(shot_ids):
                    if sid in shot_map:
                        shot_map[sid].order = i
                        reordered.append(shot_map[sid])
                scene.shots = reordered
                await self.save_story(story)
                return True
        
        return False
    
    # === Variant Management ===
    
    async def add_shot_variant(self, story_id: str, scene_id: str, shot_id: str, artifact_id: str) -> bool:
        """Add a generated variant to a shot"""
        story = await self.get_story(story_id)
        if not story:
            return False
        
        for scene in story.scenes:
            if scene.id == scene_id:
                for shot in scene.shots:
                    if shot.id == shot_id:
                        if artifact_id not in shot.generated_variants:
                            shot.generated_variants.append(artifact_id)
                        await self.save_story(story)
                        return True
        
        return False
    
    async def select_shot_variant(self, story_id: str, scene_id: str, shot_id: str, artifact_id: str) -> bool:
        """Select a variant as the final choice for a shot"""
        story = await self.get_story(story_id)
        if not story:
            return False
        
        for scene in story.scenes:
            if scene.id == scene_id:
                for shot in scene.shots:
                    if shot.id == shot_id:
                        shot.selected_variant = artifact_id
                        await self.save_story(story)
                        return True
        
        return False


# Global instance
storyboard_editor = StoryboardEditor()
