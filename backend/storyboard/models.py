"""Storyboard Data Models"""

from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
import uuid


class CameraBehavior(str, Enum):
    """Camera movement types"""
    STATIC = "static"
    PAN_LEFT = "pan_left"
    PAN_RIGHT = "pan_right"
    TILT_UP = "tilt_up"
    TILT_DOWN = "tilt_down"
    ZOOM_IN = "zoom_in"
    ZOOM_OUT = "zoom_out"
    DOLLY_IN = "dolly_in"
    DOLLY_OUT = "dolly_out"
    TRACKING = "tracking"
    CRANE_UP = "crane_up"
    CRANE_DOWN = "crane_down"
    HANDHELD = "handheld"
    STEADICAM = "steadicam"
    DRONE = "drone"
    ORBIT = "orbit"


class ShotType(str, Enum):
    """Standard cinematography shot types"""
    EXTREME_WIDE = "extreme_wide"
    WIDE = "wide"
    FULL = "full"
    MEDIUM_WIDE = "medium_wide"
    COWBOY = "cowboy"  # Thighs up
    MEDIUM = "medium"
    MEDIUM_CLOSE = "medium_close"
    CLOSE_UP = "close_up"
    EXTREME_CLOSE_UP = "extreme_close_up"
    INSERT = "insert"
    OVER_SHOULDER = "over_shoulder"
    POV = "pov"
    BIRD_EYE = "bird_eye"
    LOW_ANGLE = "low_angle"
    HIGH_ANGLE = "high_angle"
    DUTCH_ANGLE = "dutch_angle"


class VisualStyle(BaseModel):
    """Visual/photographic style settings"""
    style_name: str = "cinematic"
    lighting: str = "natural"  # natural, studio, dramatic, soft, hard, rim, etc.
    color_grade: str = "neutral"  # neutral, warm, cool, teal_orange, desaturated, etc.
    lens: str = "standard"  # wide, standard, telephoto, macro, anamorphic
    depth_of_field: str = "medium"  # shallow, medium, deep
    film_grain: bool = False
    motion_blur: bool = True
    additional_tags: List[str] = Field(default_factory=list)
    
    def to_prompt_string(self) -> str:
        """Convert style to prompt modifiers"""
        parts = [self.style_name]
        parts.append(f"{self.lighting} lighting")
        parts.append(f"{self.color_grade} color grading")
        parts.append(f"{self.lens} lens")
        parts.append(f"{self.depth_of_field} depth of field")
        if self.film_grain:
            parts.append("film grain")
        if self.additional_tags:
            parts.extend(self.additional_tags)
        return ", ".join(parts)


class Character(BaseModel):
    """Character definition for the story"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str  # Physical description
    personality: str = ""  # Personality traits
    role: str = ""  # Role in story (protagonist, antagonist, etc.)
    
    # Visual references
    reference_images: List[str] = Field(default_factory=list)  # Paths to reference images
    
    # Detailed appearance for consistency
    age: str = ""
    gender: str = ""
    ethnicity: str = ""
    hair: str = ""  # Color, style, length
    eyes: str = ""
    build: str = ""  # Slim, athletic, etc.
    clothing_style: str = ""
    distinguishing_features: str = ""
    
    # Voice (for future audio)
    voice_notes: str = ""
    
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    
    def get_visual_description(self) -> str:
        """Get a complete visual description for prompts"""
        parts = [self.description]
        if self.age:
            parts.append(f"{self.age} years old")
        if self.gender:
            parts.append(self.gender)
        if self.ethnicity:
            parts.append(self.ethnicity)
        if self.hair:
            parts.append(f"{self.hair} hair")
        if self.eyes:
            parts.append(f"{self.eyes} eyes")
        if self.build:
            parts.append(f"{self.build} build")
        if self.clothing_style:
            parts.append(f"wearing {self.clothing_style}")
        if self.distinguishing_features:
            parts.append(self.distinguishing_features)
        return ", ".join(filter(None, parts))


class Shot(BaseModel):
    """Individual shot within a scene"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    scene_id: str
    order: int = 0
    
    # Description
    description: str  # What happens in this shot
    action: str = ""  # Specific action/motion
    dialogue: str = ""  # Any dialogue
    
    # Visual composition
    shot_type: ShotType = ShotType.MEDIUM
    camera_behavior: CameraBehavior = CameraBehavior.STATIC
    style: VisualStyle = Field(default_factory=VisualStyle)
    
    # Characters in shot
    character_ids: List[str] = Field(default_factory=list)
    
    # Technical
    duration: float = 3.0  # Seconds
    
    # Generation preferences
    preferred_generators: List[str] = Field(default_factory=list)
    generation_notes: str = ""  # Additional notes for generation
    
    # Generated artifacts
    generated_variants: List[str] = Field(default_factory=list)  # Artifact IDs
    selected_variant: Optional[str] = None  # Chosen artifact ID
    
    # Reference
    reference_images: List[str] = Field(default_factory=list)
    storyboard_sketch: Optional[str] = None  # Path to sketch
    
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class Scene(BaseModel):
    """Scene containing multiple shots"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    story_id: str
    order: int = 0
    
    # Description
    title: str
    description: str  # What happens in this scene
    location: str = ""  # Where the scene takes place
    time_of_day: str = ""  # Morning, night, etc.
    weather: str = ""  # Sunny, rainy, etc.
    mood: str = ""  # Tense, romantic, etc.
    
    # Characters present
    character_ids: List[str] = Field(default_factory=list)
    
    # Shots
    shots: List[Shot] = Field(default_factory=list)
    
    # Notes
    director_notes: str = ""
    production_notes: str = ""
    
    # Reference
    reference_images: List[str] = Field(default_factory=list)
    
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    
    def get_environment_description(self) -> str:
        """Get environment description for prompts"""
        parts = [self.location]
        if self.time_of_day:
            parts.append(self.time_of_day)
        if self.weather:
            parts.append(self.weather)
        if self.mood:
            parts.append(f"{self.mood} atmosphere")
        return ", ".join(filter(None, parts))


class Story(BaseModel):
    """Complete story/project"""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    
    # Basic info
    title: str
    synopsis: str = ""  # Brief overview
    logline: str = ""  # One-sentence summary
    
    # Genre and style
    genre: str = ""
    themes: List[str] = Field(default_factory=list)
    target_audience: str = ""
    tone: str = ""  # Light, dark, satirical, etc.
    
    # Visual style (default for all scenes)
    default_style: VisualStyle = Field(default_factory=VisualStyle)
    
    # Characters
    characters: List[Character] = Field(default_factory=list)
    
    # Scenes
    scenes: List[Scene] = Field(default_factory=list)
    
    # AI collaboration
    ai_notes: str = ""  # AI-generated notes
    human_feedback: List[str] = Field(default_factory=list)  # Human critique
    
    # Status
    status: str = "draft"  # draft, in_progress, review, complete
    
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    
    def get_character(self, character_id: str) -> Optional[Character]:
        """Find character by ID"""
        for char in self.characters:
            if char.id == character_id:
                return char
        return None
    
    def get_scene(self, scene_id: str) -> Optional[Scene]:
        """Find scene by ID"""
        for scene in self.scenes:
            if scene.id == scene_id:
                return scene
        return None
    
    def get_total_duration(self) -> float:
        """Calculate total estimated duration"""
        total = 0.0
        for scene in self.scenes:
            for shot in scene.shots:
                total += shot.duration
        return total
