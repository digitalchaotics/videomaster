"""Storyboard API Routes"""

from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .models import Story, Scene, Shot, Character, ShotType, CameraBehavior, VisualStyle
from .editor import storyboard_editor

router = APIRouter()


# === Request Models ===

class CreateStoryRequest(BaseModel):
    title: str
    synopsis: str = ""
    genre: str = ""
    logline: str = ""


class CreateCharacterRequest(BaseModel):
    name: str
    description: str
    personality: str = ""
    role: str = ""
    age: str = ""
    gender: str = ""
    ethnicity: str = ""
    hair: str = ""
    eyes: str = ""
    build: str = ""
    clothing_style: str = ""
    distinguishing_features: str = ""


class CreateSceneRequest(BaseModel):
    title: str
    description: str
    location: str = ""
    time_of_day: str = ""
    weather: str = ""
    mood: str = ""
    character_ids: list[str] = []


class CreateShotRequest(BaseModel):
    description: str
    action: str = ""
    dialogue: str = ""
    shot_type: str = "medium"
    camera_behavior: str = "static"
    duration: float = 3.0
    character_ids: list[str] = []
    preferred_generators: list[str] = []
    generation_notes: str = ""


# === Story Routes ===

@router.get("/stories")
async def list_stories():
    """List all stories"""
    return await storyboard_editor.list_stories()


@router.post("/stories")
async def create_story(request: CreateStoryRequest):
    """Create a new story"""
    story = await storyboard_editor.create_story(
        title=request.title,
        synopsis=request.synopsis
    )
    # Update additional fields
    story.genre = request.genre
    story.logline = request.logline
    await storyboard_editor.save_story(story)
    return story.model_dump(mode='json')


@router.get("/stories/{story_id}")
async def get_story(story_id: str):
    """Get a story by ID"""
    story = await storyboard_editor.get_story(story_id)
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    return story.model_dump(mode='json')


@router.put("/stories/{story_id}")
async def update_story(story_id: str, updates: dict):
    """Update a story"""
    story = await storyboard_editor.get_story(story_id)
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    
    # Update allowed fields
    allowed = ['title', 'synopsis', 'logline', 'genre', 'themes', 'target_audience', 'tone', 'status', 'ai_notes']
    for key in allowed:
        if key in updates:
            setattr(story, key, updates[key])
    
    await storyboard_editor.save_story(story)
    return story.model_dump(mode='json')


@router.delete("/stories/{story_id}")
async def delete_story(story_id: str):
    """Delete a story"""
    success = await storyboard_editor.delete_story(story_id)
    if not success:
        raise HTTPException(status_code=404, detail="Story not found")
    return {"status": "deleted"}


# === Character Routes ===

@router.get("/stories/{story_id}/characters")
async def list_characters(story_id: str):
    """List characters in a story"""
    story = await storyboard_editor.get_story(story_id)
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    return [c.model_dump(mode='json') for c in story.characters]


@router.post("/stories/{story_id}/characters")
async def create_character(story_id: str, request: CreateCharacterRequest):
    """Add a character to a story"""
    character = Character(**request.model_dump())
    result = await storyboard_editor.add_character(story_id, character)
    if not result:
        raise HTTPException(status_code=404, detail="Story not found")
    return result.model_dump(mode='json')


@router.put("/stories/{story_id}/characters/{character_id}")
async def update_character(story_id: str, character_id: str, updates: dict):
    """Update a character"""
    result = await storyboard_editor.update_character(story_id, character_id, updates)
    if not result:
        raise HTTPException(status_code=404, detail="Character not found")
    return result.model_dump(mode='json')


@router.delete("/stories/{story_id}/characters/{character_id}")
async def delete_character(story_id: str, character_id: str):
    """Delete a character"""
    success = await storyboard_editor.delete_character(story_id, character_id)
    if not success:
        raise HTTPException(status_code=404, detail="Character not found")
    return {"status": "deleted"}


# === Scene Routes ===

@router.get("/stories/{story_id}/scenes")
async def list_scenes(story_id: str):
    """List scenes in a story"""
    story = await storyboard_editor.get_story(story_id)
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    return [s.model_dump(mode='json') for s in story.scenes]


@router.post("/stories/{story_id}/scenes")
async def create_scene(story_id: str, request: CreateSceneRequest):
    """Add a scene to a story"""
    scene = Scene(
        story_id=story_id,
        **request.model_dump()
    )
    result = await storyboard_editor.add_scene(story_id, scene)
    if not result:
        raise HTTPException(status_code=404, detail="Story not found")
    return result.model_dump(mode='json')


@router.put("/stories/{story_id}/scenes/{scene_id}")
async def update_scene(story_id: str, scene_id: str, updates: dict):
    """Update a scene"""
    result = await storyboard_editor.update_scene(story_id, scene_id, updates)
    if not result:
        raise HTTPException(status_code=404, detail="Scene not found")
    return result.model_dump(mode='json')


@router.delete("/stories/{story_id}/scenes/{scene_id}")
async def delete_scene(story_id: str, scene_id: str):
    """Delete a scene"""
    success = await storyboard_editor.delete_scene(story_id, scene_id)
    if not success:
        raise HTTPException(status_code=404, detail="Scene not found")
    return {"status": "deleted"}


@router.post("/stories/{story_id}/scenes/reorder")
async def reorder_scenes(story_id: str, scene_ids: list[str]):
    """Reorder scenes"""
    success = await storyboard_editor.reorder_scenes(story_id, scene_ids)
    if not success:
        raise HTTPException(status_code=404, detail="Story not found")
    return {"status": "reordered"}


# === Shot Routes ===

@router.get("/stories/{story_id}/scenes/{scene_id}/shots")
async def list_shots(story_id: str, scene_id: str):
    """List shots in a scene"""
    story = await storyboard_editor.get_story(story_id)
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    
    scene = story.get_scene(scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    
    return [s.model_dump(mode='json') for s in scene.shots]


@router.post("/stories/{story_id}/scenes/{scene_id}/shots")
async def create_shot(story_id: str, scene_id: str, request: CreateShotRequest):
    """Add a shot to a scene"""
    
    # Convert string enums
    shot_type = ShotType(request.shot_type) if request.shot_type else ShotType.MEDIUM
    camera = CameraBehavior(request.camera_behavior) if request.camera_behavior else CameraBehavior.STATIC
    
    shot = Shot(
        scene_id=scene_id,
        description=request.description,
        action=request.action,
        dialogue=request.dialogue,
        shot_type=shot_type,
        camera_behavior=camera,
        duration=request.duration,
        character_ids=request.character_ids,
        preferred_generators=request.preferred_generators,
        generation_notes=request.generation_notes,
    )
    result = await storyboard_editor.add_shot(story_id, scene_id, shot)
    if not result:
        raise HTTPException(status_code=404, detail="Scene not found")
    return result.model_dump(mode='json')


@router.put("/stories/{story_id}/scenes/{scene_id}/shots/{shot_id}")
async def update_shot(story_id: str, scene_id: str, shot_id: str, updates: dict):
    """Update a shot"""
    
    # Handle enum conversions
    if 'shot_type' in updates:
        updates['shot_type'] = ShotType(updates['shot_type'])
    if 'camera_behavior' in updates:
        updates['camera_behavior'] = CameraBehavior(updates['camera_behavior'])
    
    result = await storyboard_editor.update_shot(story_id, scene_id, shot_id, updates)
    if not result:
        raise HTTPException(status_code=404, detail="Shot not found")
    return result.model_dump(mode='json')


@router.delete("/stories/{story_id}/scenes/{scene_id}/shots/{shot_id}")
async def delete_shot(story_id: str, scene_id: str, shot_id: str):
    """Delete a shot"""
    success = await storyboard_editor.delete_shot(story_id, scene_id, shot_id)
    if not success:
        raise HTTPException(status_code=404, detail="Shot not found")
    return {"status": "deleted"}


@router.post("/stories/{story_id}/scenes/{scene_id}/shots/reorder")
async def reorder_shots(story_id: str, scene_id: str, shot_ids: list[str]):
    """Reorder shots"""
    success = await storyboard_editor.reorder_shots(story_id, scene_id, shot_ids)
    if not success:
        raise HTTPException(status_code=404, detail="Scene not found")
    return {"status": "reordered"}


# === Variant Management ===

@router.post("/stories/{story_id}/scenes/{scene_id}/shots/{shot_id}/variants")
async def add_variant(story_id: str, scene_id: str, shot_id: str, artifact_id: str):
    """Add a generated variant to a shot"""
    success = await storyboard_editor.add_shot_variant(story_id, scene_id, shot_id, artifact_id)
    if not success:
        raise HTTPException(status_code=404, detail="Shot not found")
    return {"status": "added"}


@router.post("/stories/{story_id}/scenes/{scene_id}/shots/{shot_id}/select")
async def select_variant(story_id: str, scene_id: str, shot_id: str, artifact_id: str):
    """Select a variant as the final choice"""
    success = await storyboard_editor.select_shot_variant(story_id, scene_id, shot_id, artifact_id)
    if not success:
        raise HTTPException(status_code=404, detail="Shot not found")
    return {"status": "selected"}


# === Utility ===

@router.get("/enums/shot-types")
async def get_shot_types():
    """Get available shot types"""
    return [{"value": t.value, "name": t.name.replace("_", " ").title()} for t in ShotType]


@router.get("/enums/camera-behaviors")
async def get_camera_behaviors():
    """Get available camera behaviors"""
    return [{"value": b.value, "name": b.name.replace("_", " ").title()} for b in CameraBehavior]
