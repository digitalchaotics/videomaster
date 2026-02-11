"""Prompt Composer - Builds generation prompts from storyboard elements"""

import logging
from typing import Optional, List

from storyboard.models import Story, Scene, Shot, Character, VisualStyle

logger = logging.getLogger(__name__)


class PromptComposer:
    """
    Composes video generation prompts from storyboard elements.
    Ensures consistency by injecting character descriptions and style preferences.
    """
    
    def compose_shot_prompt(
        self,
        shot: Shot,
        scene: Scene,
        characters: List[Character],
        story: Optional[Story] = None
    ) -> str:
        """
        Compose a complete generation prompt for a shot.
        
        Components:
        1. Scene environment/setting
        2. Shot description and action
        3. Character descriptions (for consistency)
        4. Camera/shot type
        5. Visual style
        """
        parts = []
        
        # 1. Environment/Setting
        env = scene.get_environment_description()
        if env:
            parts.append(env)
        
        # 2. Shot description
        parts.append(shot.description)
        if shot.action:
            parts.append(shot.action)
        
        # 3. Characters in shot
        shot_chars = [c for c in characters if c.id in shot.character_ids]
        if shot_chars:
            for char in shot_chars:
                char_desc = char.get_visual_description()
                if char_desc:
                    parts.append(f"{char.name}: {char_desc}")
        
        # 4. Camera/Shot type
        shot_info = [shot.shot_type.value.replace("_", " ") + " shot"]
        if shot.camera_behavior.value != "static":
            shot_info.append(shot.camera_behavior.value.replace("_", " ") + " camera")
        parts.append(", ".join(shot_info))
        
        # 5. Visual style
        style_str = shot.style.to_prompt_string()
        parts.append(style_str)
        
        # Combine
        prompt = ", ".join(filter(None, parts))
        
        logger.debug(f"Composed prompt for shot {shot.id}: {prompt[:100]}...")
        return prompt
    
    def compose_negative_prompt(
        self,
        shot: Shot,
        base_negatives: Optional[List[str]] = None
    ) -> str:
        """
        Compose negative prompt for a shot.
        """
        negatives = base_negatives or []
        
        # Standard quality negatives
        standard = [
            "blurry",
            "low quality",
            "distorted",
            "deformed",
            "ugly",
            "bad anatomy",
            "extra limbs",
            "watermark",
            "text",
            "logo",
        ]
        
        # Add character-specific if relevant
        if shot.character_ids:
            standard.extend([
                "wrong face",
                "inconsistent appearance",
                "different person",
            ])
        
        all_negatives = list(set(negatives + standard))
        return ", ".join(all_negatives)
    
    def verify_prompt_alignment(
        self,
        prompt: str,
        shot: Shot,
        scene: Scene,
        story: Story
    ) -> dict:
        """
        Verify that a prompt aligns with the story/scene/shot intent.
        Returns a verification report.
        """
        issues = []
        suggestions = []
        
        # Check for key elements
        prompt_lower = prompt.lower()
        
        # Check story themes
        for theme in story.themes:
            if theme.lower() not in prompt_lower:
                suggestions.append(f"Consider including theme: {theme}")
        
        # Check scene location
        if scene.location and scene.location.lower() not in prompt_lower:
            issues.append(f"Scene location '{scene.location}' not in prompt")
        
        # Check scene mood
        if scene.mood and scene.mood.lower() not in prompt_lower:
            suggestions.append(f"Consider including mood: {scene.mood}")
        
        # Check shot action
        if shot.action and shot.action.lower() not in prompt_lower:
            issues.append(f"Shot action not clearly described")
        
        # Score alignment
        if not issues:
            score = 1.0
        else:
            score = max(0, 1.0 - (len(issues) * 0.2))
        
        return {
            "aligned": len(issues) == 0,
            "score": score,
            "issues": issues,
            "suggestions": suggestions,
            "prompt": prompt
        }
    
    def compose_batch_variants(
        self,
        shot: Shot,
        scene: Scene,
        characters: List[Character],
        variant_count: int = 3
    ) -> List[dict]:
        """
        Create variant prompts for batch generation.
        Each variant has slightly different emphasis or style tweaks.
        """
        base_prompt = self.compose_shot_prompt(shot, scene, characters)
        base_negative = self.compose_negative_prompt(shot)
        
        variants = []
        
        # Variant 1: Base prompt
        variants.append({
            "prompt": base_prompt,
            "negative_prompt": base_negative,
            "style_modifier": "none"
        })
        
        # Variant 2: More cinematic emphasis
        variants.append({
            "prompt": f"cinematic, {base_prompt}, masterpiece quality, professional cinematography",
            "negative_prompt": base_negative + ", amateur",
            "style_modifier": "cinematic"
        })
        
        # Variant 3: More dynamic emphasis
        variants.append({
            "prompt": f"dynamic motion, {base_prompt}, fluid movement, action captured",
            "negative_prompt": base_negative + ", static, frozen",
            "style_modifier": "dynamic"
        })
        
        # Add more variants if needed
        if variant_count > 3:
            # Variant 4: Artistic emphasis
            variants.append({
                "prompt": f"artistic, {base_prompt}, beautiful composition, award-winning",
                "negative_prompt": base_negative,
                "style_modifier": "artistic"
            })
        
        return variants[:variant_count]


# Global instance
prompt_composer = PromptComposer()
