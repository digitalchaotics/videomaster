"""Storyteller API Routes"""

from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .engine import storyteller
from .prompt_composer import prompt_composer
from .critic import critic
from storyboard.editor import storyboard_editor

router = APIRouter()


class ExpandConceptRequest(BaseModel):
    concept: str
    genre: str = ""
    tone: str = ""


class GenerateScenesRequest(BaseModel):
    story_id: str
    scene_count: int = 5


class GenerateShotsRequest(BaseModel):
    story_id: str
    scene_id: str
    shot_count: int = 4


class EnhancePromptRequest(BaseModel):
    prompt: str
    style: str = ""
    context: str = ""


class ReviewPromptRequest(BaseModel):
    prompt: str
    intended_content: str
    story_context: str = ""


class FeedbackRequest(BaseModel):
    story_id: str
    feedback: str
    feedback_type: str = "general"


@router.get("/models")
async def list_ollama_models():
    """List available Ollama models"""
    models = await storyteller.list_models()
    return {"models": models}


@router.post("/models/{model}")
async def set_ollama_model(model: str):
    """Set the Ollama model to use"""
    storyteller.set_model(model)
    return {"status": "ok", "model": model}


@router.post("/expand")
async def expand_concept(request: ExpandConceptRequest):
    """Expand a story concept into full structure"""
    result = await storyteller.expand_concept(
        concept=request.concept,
        genre=request.genre,
        tone=request.tone
    )
    return result


@router.post("/generate-scenes")
async def generate_scenes(request: GenerateScenesRequest):
    """Generate scene breakdown for a story"""
    story = await storyboard_editor.get_story(request.story_id)
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    
    scenes = await storyteller.generate_scene_breakdown(story, request.scene_count)
    return {"scenes": scenes}


@router.post("/generate-shots")
async def generate_shots(request: GenerateShotsRequest):
    """Generate shot list for a scene"""
    story = await storyboard_editor.get_story(request.story_id)
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    
    scene = story.get_scene(request.scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    
    # Get characters in scene
    chars = [c for c in story.characters if c.id in scene.character_ids]
    
    shots = await storyteller.generate_shot_list(scene, chars, request.shot_count)
    return {"shots": shots}


@router.post("/enhance-prompt")
async def enhance_prompt(request: EnhancePromptRequest):
    """Enhance a generation prompt"""
    enhanced = await storyteller.enhance_prompt(
        prompt=request.prompt,
        style=request.style,
        context=request.context
    )
    return {"original": request.prompt, "enhanced": enhanced}


@router.post("/compose-prompt/{story_id}/{scene_id}/{shot_id}")
async def compose_shot_prompt(story_id: str, scene_id: str, shot_id: str):
    """Compose a generation prompt from storyboard elements"""
    story = await storyboard_editor.get_story(story_id)
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    
    scene = story.get_scene(scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    
    shot = None
    for s in scene.shots:
        if s.id == shot_id:
            shot = s
            break
    
    if not shot:
        raise HTTPException(status_code=404, detail="Shot not found")
    
    # Get characters
    chars = [c for c in story.characters if c.id in shot.character_ids]
    
    prompt = prompt_composer.compose_shot_prompt(shot, scene, chars, story)
    negative = prompt_composer.compose_negative_prompt(shot)
    
    return {
        "prompt": prompt,
        "negative_prompt": negative,
        "shot_id": shot_id
    }


@router.post("/critique/{story_id}")
async def critique_story(story_id: str):
    """Get AI critique of a story"""
    story = await storyboard_editor.get_story(story_id)
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    
    critique = await storyteller.critique_story(story)
    return critique


@router.post("/review-prompt")
async def review_prompt(request: ReviewPromptRequest):
    """Review a generation prompt before execution"""
    review = await critic.review_generation_prompt(
        prompt=request.prompt,
        intended_content=request.intended_content,
        story_context=request.story_context
    )
    return review


@router.post("/feedback")
async def add_feedback(request: FeedbackRequest):
    """Add human feedback to a story"""
    story = await storyboard_editor.get_story(request.story_id)
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    
    story = critic.add_human_feedback(story, request.feedback, request.feedback_type)
    await storyboard_editor.save_story(story)
    
    return {"status": "added", "total_feedback": len(story.human_feedback)}


@router.get("/feedback/{story_id}")
async def get_feedback(story_id: str):
    """Get feedback summary for a story"""
    story = await storyboard_editor.get_story(story_id)
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    
    summary = critic.get_feedback_summary(story)
    return summary


@router.post("/suggestions/{story_id}")
async def get_revision_suggestions(story_id: str, focus_area: str = "overall"):
    """Get revision suggestions based on feedback"""
    story = await storyboard_editor.get_story(story_id)
    if not story:
        raise HTTPException(status_code=404, detail="Story not found")
    
    suggestions = await critic.generate_revision_suggestions(story, focus_area)
    return {"suggestions": suggestions}
