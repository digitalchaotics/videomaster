"""Generator Manager - coordinates all video generators"""

import asyncio
import logging
from typing import Dict, Optional, List, Callable
from pathlib import Path

from .base import BaseGenerator, VideoResult, GeneratorCapabilities, GeneratorType

logger = logging.getLogger(__name__)


class GeneratorManager:
    """
    Manages all available generators.
    Only one generator is loaded at a time to conserve VRAM.
    """
    
    def __init__(self):
        self._generators: Dict[str, BaseGenerator] = {}
        self._current_generator: Optional[str] = None
        self._lock = asyncio.Lock()
        self._initialized = False
    
    async def initialize(self):
        """Initialize and register all available generators"""
        if self._initialized:
            return
        
        logger.info("Initializing generator manager...")
        
        # Register local generators
        try:
            from .ltx import LTXGenerator
            self._generators["ltx"] = LTXGenerator()
            logger.info("Registered LTXVideo generator")
        except ImportError as e:
            logger.warning(f"LTXVideo not available: {e}")
        
        try:
            from .ltx2 import LTX2Generator
            self._generators["ltx2"] = LTX2Generator()
            logger.info("Registered LTX-2 generator")
        except ImportError as e:
            logger.warning(f"LTX-2 not available: {e}")
        
        try:
            from .wan import WanGenerator
            self._generators["wan"] = WanGenerator()
            logger.info("Registered Wan 2.1 generator")
        except ImportError as e:
            logger.warning(f"Wan not available: {e}")
        
        try:
            from .hunyuan import HunyuanGenerator
            self._generators["hunyuan"] = HunyuanGenerator()
            logger.info("Registered HunyuanVideo generator")
        except ImportError as e:
            logger.warning(f"HunyuanVideo not available: {e}")
        
        try:
            from .cogvideo import CogVideoGenerator
            self._generators["cogvideo"] = CogVideoGenerator()
            logger.info("Registered CogVideoX generator")
        except ImportError as e:
            logger.warning(f"CogVideoX not available: {e}")
        
        try:
            from .mochi import MochiGenerator
            self._generators["mochi"] = MochiGenerator()
            logger.info("Registered Mochi 1 generator")
        except ImportError as e:
            logger.warning(f"Mochi not available: {e}")
        
        # Register fal.ai cloud generators
        try:
            from .fal_client import FalGenerator
            self._generators["fal"] = FalGenerator()
            logger.info("Registered fal.ai cloud generator")
        except ImportError as e:
            logger.warning(f"fal.ai client not available: {e}")
        
        self._initialized = True
        logger.info(f"Generator manager initialized with {len(self._generators)} generators")
    
    def list_generators(self) -> List[Dict]:
        """List all available generators with their capabilities"""
        result = []
        for name, gen in self._generators.items():
            caps = gen.get_capabilities()
            result.append({
                "id": name,
                "name": caps.display_name,
                "type": caps.type.value,
                "loaded": gen.is_loaded(),
                "text_to_video": caps.text_to_video,
                "image_to_video": caps.image_to_video,
                "min_duration": caps.min_duration,
                "max_duration": caps.max_duration,
                "max_resolution": caps.max_resolution,
                "default_steps": caps.default_steps,
                "default_guidance": caps.default_guidance,
                "vram_required_gb": caps.vram_required_gb,
                "supports_audio": caps.supports_audio,
            })
        return result
    
    def get_capabilities(self, generator_id: str) -> Optional[GeneratorCapabilities]:
        """Get capabilities for a specific generator"""
        if generator_id in self._generators:
            return self._generators[generator_id].get_capabilities()
        return None
    
    async def _ensure_loaded(self, generator_id: str) -> BaseGenerator:
        """Ensure the specified generator is loaded, unloading others first"""
        async with self._lock:
            if generator_id not in self._generators:
                raise ValueError(f"Unknown generator: {generator_id}")
            
            generator = self._generators[generator_id]
            
            # Already loaded?
            if generator.is_loaded():
                return generator
            
            # Unload current generator if different
            if self._current_generator and self._current_generator != generator_id:
                current = self._generators[self._current_generator]
                if current.is_loaded():
                    logger.info(f"Unloading {self._current_generator} to free VRAM...")
                    await current.unload()
            
            # Load the requested generator
            logger.info(f"Loading {generator_id}...")
            success = await generator.load()
            if not success:
                raise RuntimeError(f"Failed to load generator: {generator_id}")
            
            self._current_generator = generator_id
            return generator
    
    async def generate(
        self,
        generator_id: str,
        prompt: str,
        negative_prompt: str = "",
        duration: float = 5.0,
        resolution: tuple = (512, 512),
        steps: int = 25,
        guidance: float = 7.5,
        seed: int = -1,
        image_path: Optional[Path] = None,
        callback: Optional[Callable[[int, int, Dict], None]] = None,
        **kwargs
    ) -> VideoResult:
        """Generate a video using the specified generator"""
        
        generator = await self._ensure_loaded(generator_id)
        
        # Validate params
        validated = generator.validate_params(duration, resolution, steps, guidance)
        
        logger.info(f"Generating with {generator_id}: '{prompt[:50]}...'")
        
        result = await generator.generate(
            prompt=prompt,
            negative_prompt=negative_prompt,
            duration=validated["duration"],
            resolution=validated["resolution"],
            steps=validated["steps"],
            guidance=validated["guidance"],
            seed=seed,
            image_path=image_path,
            callback=callback,
            **kwargs
        )
        
        result.generator = generator_id
        return result
    
    async def cleanup(self):
        """Unload all generators"""
        async with self._lock:
            for name, gen in self._generators.items():
                if gen.is_loaded():
                    logger.info(f"Unloading {name}...")
                    await gen.unload()
            self._current_generator = None


# Global instance
generator_manager = GeneratorManager()
