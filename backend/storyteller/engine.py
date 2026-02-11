"""AI Storyteller Engine - Uses Ollama for story generation and expansion"""

import logging
from typing import Optional, List, Dict, Any
import json

import ollama

from config import settings
from storyboard.models import Story, Scene, Shot, Character

logger = logging.getLogger(__name__)


class StorytellerEngine:
    """
    AI-driven story generation using local Ollama LLM.
    Handles story creation, expansion, scene breakdown, and shot description.
    """
    
    def __init__(self):
        self._model = settings.ollama.default_model
        self._host = settings.ollama.host
    
    def set_model(self, model: str):
        """Set the Ollama model to use"""
        self._model = model
    
    async def _chat(self, system: str, prompt: str, temperature: float = 0.7) -> str:
        """Send a chat request to Ollama"""
        try:
            client = ollama.Client(host=self._host)
            response = client.chat(
                model=self._model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt}
                ],
                options={"temperature": temperature}
            )
            return response['message']['content']
        except Exception as e:
            logger.error(f"Ollama chat failed: {e}")
            raise
    
    async def list_models(self) -> List[str]:
        """List available Ollama models"""
        try:
            client = ollama.Client(host=self._host)
            models = client.list()
            return [m['name'] for m in models.get('models', [])]
        except Exception as e:
            logger.error(f"Failed to list Ollama models: {e}")
            return []
    
    async def expand_concept(self, concept: str, genre: str = "", tone: str = "") -> Dict[str, Any]:
        """
        Expand a story concept into a full synopsis, themes, and structure.
        """
        system = """You are a professional screenwriter and story developer. 
Your task is to expand a brief story concept into a compelling narrative structure.
Always respond in valid JSON format with the following structure:
{
    "title": "Story Title",
    "logline": "One-sentence story hook",
    "synopsis": "2-3 paragraph narrative summary",
    "themes": ["theme1", "theme2"],
    "tone": "emotional tone description",
    "suggested_characters": [
        {"name": "Character Name", "role": "protagonist/antagonist/etc", "description": "brief description"}
    ],
    "suggested_scenes": [
        {"title": "Scene Title", "description": "What happens", "mood": "emotional quality"}
    ]
}"""

        prompt = f"""Expand this story concept into a full narrative structure:

CONCEPT: {concept}
{f"GENRE: {genre}" if genre else ""}
{f"TONE: {tone}" if tone else ""}

Provide a compelling title, logline, detailed synopsis, themes, character suggestions, and scene breakdown.
Respond only with valid JSON."""

        response = await self._chat(system, prompt, temperature=0.8)
        
        # Parse JSON from response
        try:
            # Try to find JSON in the response
            start = response.find('{')
            end = response.rfind('}') + 1
            if start >= 0 and end > start:
                return json.loads(response[start:end])
        except json.JSONDecodeError:
            logger.warning("Failed to parse story expansion as JSON")
        
        return {"error": "Failed to parse response", "raw": response}
    
    async def generate_scene_breakdown(self, story: Story, scene_count: int = 5) -> List[Dict[str, Any]]:
        """
        Generate a scene breakdown for a story.
        """
        system = """You are a professional screenwriter creating scene breakdowns.
Respond in valid JSON format as an array of scene objects:
[
    {
        "title": "Scene Title",
        "description": "Detailed scene description",
        "location": "Setting",
        "time_of_day": "morning/afternoon/evening/night",
        "mood": "emotional atmosphere",
        "characters": ["character names involved"]
    }
]"""

        character_list = ", ".join([c.name for c in story.characters]) if story.characters else "to be determined"
        
        prompt = f"""Create a {scene_count}-scene breakdown for this story:

TITLE: {story.title}
SYNOPSIS: {story.synopsis}
GENRE: {story.genre or "general"}
CHARACTERS: {character_list}

Create {scene_count} scenes that tell a complete story arc with rising action, climax, and resolution.
Respond only with valid JSON array."""

        response = await self._chat(system, prompt, temperature=0.7)
        
        try:
            start = response.find('[')
            end = response.rfind(']') + 1
            if start >= 0 and end > start:
                return json.loads(response[start:end])
        except json.JSONDecodeError:
            logger.warning("Failed to parse scene breakdown as JSON")
        
        return []
    
    async def generate_shot_list(self, scene: Scene, characters: List[Character], shot_count: int = 4) -> List[Dict[str, Any]]:
        """
        Generate a shot list for a scene.
        """
        system = """You are a professional cinematographer creating shot lists.
Respond in valid JSON format as an array of shot objects:
[
    {
        "description": "What happens in this shot",
        "action": "Specific action or motion",
        "shot_type": "wide/medium/close_up/extreme_close_up/over_shoulder/pov",
        "camera_behavior": "static/pan_left/pan_right/zoom_in/dolly_in/tracking/handheld",
        "duration": 3.0,
        "characters": ["character names in shot"],
        "visual_notes": "Lighting, composition, or style notes"
    }
]"""

        char_descriptions = "\n".join([f"- {c.name}: {c.description}" for c in characters])
        
        prompt = f"""Create {shot_count} shots for this scene:

SCENE: {scene.title}
DESCRIPTION: {scene.description}
LOCATION: {scene.location or "unspecified"}
TIME: {scene.time_of_day or "day"}
MOOD: {scene.mood or "neutral"}

CHARACTERS IN SCENE:
{char_descriptions or "No specific characters"}

Create {shot_count} cinematically interesting shots that visually tell this scene's story.
Vary shot types and camera movements for visual interest.
Respond only with valid JSON array."""

        response = await self._chat(system, prompt, temperature=0.7)
        
        try:
            start = response.find('[')
            end = response.rfind(']') + 1
            if start >= 0 and end > start:
                return json.loads(response[start:end])
        except json.JSONDecodeError:
            logger.warning("Failed to parse shot list as JSON")
        
        return []
    
    async def enhance_prompt(self, prompt: str, style: str = "", context: str = "") -> str:
        """
        Enhance a generation prompt for better video output.
        """
        system = """You are an expert at writing prompts for AI video generation.
Your task is to enhance the given prompt to produce better visual results.
Add cinematic details, lighting descriptions, and motion cues.
Keep the enhanced prompt concise but detailed (under 200 words).
Respond with only the enhanced prompt, no explanations."""

        user_prompt = f"""Enhance this video generation prompt:

ORIGINAL: {prompt}
{f"STYLE: {style}" if style else ""}
{f"CONTEXT: {context}" if context else ""}

Create an enhanced prompt that will produce better video results."""

        response = await self._chat(system, user_prompt, temperature=0.6)
        return response.strip()
    
    async def critique_story(self, story: Story) -> Dict[str, Any]:
        """
        AI self-criticism of the story structure.
        """
        system = """You are a professional story editor providing constructive criticism.
Analyze the story structure and provide actionable feedback.
Respond in valid JSON:
{
    "overall_rating": 1-10,
    "strengths": ["list of strengths"],
    "weaknesses": ["list of areas for improvement"],
    "suggestions": ["specific actionable suggestions"],
    "pacing_notes": "notes on story pacing",
    "character_notes": "notes on character development"
}"""

        scenes_summary = "\n".join([
            f"- Scene {i+1}: {s.title} - {s.description[:100]}..."
            for i, s in enumerate(story.scenes)
        ]) if story.scenes else "No scenes yet"
        
        chars_summary = "\n".join([
            f"- {c.name}: {c.role} - {c.description[:50]}..."
            for c in story.characters
        ]) if story.characters else "No characters yet"

        prompt = f"""Critique this story:

TITLE: {story.title}
LOGLINE: {story.logline or "None"}
SYNOPSIS: {story.synopsis or "None"}
GENRE: {story.genre or "Unspecified"}

CHARACTERS:
{chars_summary}

SCENES:
{scenes_summary}

Provide constructive criticism and suggestions for improvement.
Respond only with valid JSON."""

        response = await self._chat(system, prompt, temperature=0.5)
        
        try:
            start = response.find('{')
            end = response.rfind('}') + 1
            if start >= 0 and end > start:
                return json.loads(response[start:end])
        except json.JSONDecodeError:
            logger.warning("Failed to parse critique as JSON")
        
        return {"error": "Failed to parse response", "raw": response}


# Global instance
storyteller = StorytellerEngine()
