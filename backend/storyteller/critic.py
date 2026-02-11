"""Critic - AI and Human feedback integration"""

import logging
from datetime import datetime
from typing import Optional, List, Dict, Any

from storyboard.models import Story
from config import settings

logger = logging.getLogger(__name__)


class Critic:
    """
    Manages AI self-criticism and human feedback loops.
    """
    
    def __init__(self):
        pass
    
    async def get_ai_review(
        self,
        content_type: str,
        content: str,
        context: str = ""
    ) -> Dict[str, Any]:
        """
        Get AI review of content (prompt, scene, shot, etc.)
        """
        import ollama
        
        system = """You are a film critic and creative director reviewing AI-generated content.
Provide constructive, specific feedback.
Respond in JSON:
{
    "rating": 1-10,
    "strengths": ["what works well"],
    "issues": ["specific problems"],
    "suggestions": ["actionable improvements"],
    "approved": true/false
}"""
        
        prompt = f"""Review this {content_type}:

CONTENT:
{content}

{f"CONTEXT: {context}" if context else ""}

Provide a detailed review focusing on quality and alignment with professional standards."""

        try:
            client = ollama.Client(host=settings.ollama.host)
            response = client.chat(
                model=settings.ollama.default_model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt}
                ]
            )
            
            import json
            result = response['message']['content']
            start = result.find('{')
            end = result.rfind('}') + 1
            if start >= 0 and end > start:
                return json.loads(result[start:end])
                
        except Exception as e:
            logger.error(f"AI review failed: {e}")
        
        return {"error": "Review failed", "approved": False}
    
    async def review_generation_prompt(
        self,
        prompt: str,
        intended_content: str,
        story_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Review a generation prompt before executing.
        """
        context = f"Intended content: {intended_content}"
        if story_context:
            context += f"\nStory context: {story_context}"
        
        review = await self.get_ai_review(
            content_type="video generation prompt",
            content=prompt,
            context=context
        )
        
        # Add recommendation
        if review.get("rating", 0) >= 7:
            review["recommendation"] = "proceed"
        elif review.get("rating", 0) >= 5:
            review["recommendation"] = "revise_optional"
        else:
            review["recommendation"] = "revise_required"
        
        return review
    
    def add_human_feedback(
        self,
        story: Story,
        feedback: str,
        feedback_type: str = "general"
    ) -> Story:
        """
        Add human feedback to a story.
        """
        timestamp = datetime.now().isoformat()
        formatted = f"[{timestamp}] [{feedback_type}] {feedback}"
        story.human_feedback.append(formatted)
        return story
    
    def get_feedback_summary(self, story: Story) -> Dict[str, Any]:
        """
        Summarize all feedback for a story.
        """
        feedback_by_type = {}
        for fb in story.human_feedback:
            # Parse feedback format: [timestamp] [type] content
            try:
                parts = fb.split("] ")
                if len(parts) >= 3:
                    fb_type = parts[1].strip("[")
                    content = "] ".join(parts[2:])
                    if fb_type not in feedback_by_type:
                        feedback_by_type[fb_type] = []
                    feedback_by_type[fb_type].append(content)
            except:
                if "general" not in feedback_by_type:
                    feedback_by_type["general"] = []
                feedback_by_type["general"].append(fb)
        
        return {
            "total_feedback": len(story.human_feedback),
            "by_type": feedback_by_type,
            "ai_notes": story.ai_notes
        }
    
    async def generate_revision_suggestions(
        self,
        story: Story,
        focus_area: str = "overall"
    ) -> List[str]:
        """
        Generate revision suggestions based on feedback.
        """
        import ollama
        
        feedback_summary = self.get_feedback_summary(story)
        
        prompt = f"""Based on the following feedback, generate specific revision suggestions:

STORY: {story.title}
SYNOPSIS: {story.synopsis}

FEEDBACK:
{feedback_summary}

FOCUS AREA: {focus_area}

Provide 3-5 specific, actionable revision suggestions."""

        try:
            client = ollama.Client(host=settings.ollama.host)
            response = client.chat(
                model=settings.ollama.default_model,
                messages=[{"role": "user", "content": prompt}]
            )
            
            # Parse suggestions from response
            content = response['message']['content']
            suggestions = []
            for line in content.split('\n'):
                line = line.strip()
                if line and (line[0].isdigit() or line.startswith('-') or line.startswith('•')):
                    # Clean up the line
                    clean = line.lstrip('0123456789.-•) ').strip()
                    if clean:
                        suggestions.append(clean)
            
            return suggestions[:5]
            
        except Exception as e:
            logger.error(f"Failed to generate suggestions: {e}")
            return []


# Global instance
critic = Critic()
