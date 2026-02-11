"""Mochi 1 Generator - Genmo AI's high-fidelity video model"""

import asyncio
import logging
import random
import time
from pathlib import Path
from typing import Optional, Dict, Callable

import torch

from .base import BaseGenerator, VideoResult, GeneratorCapabilities, GeneratorType
from config import settings

logger = logging.getLogger(__name__)


class MochiGenerator(BaseGenerator):
    """
    Mochi 1 from Genmo AI.
    High-fidelity motion and strong prompt adherence.
    
    Hugging Face: genmo/mochi-1-preview
    """
    
    MODEL_ID = "genmo/mochi-1-preview"
    
    def __init__(self):
        super().__init__()
        self._pipe = None
    
    def get_capabilities(self) -> GeneratorCapabilities:
        return GeneratorCapabilities(
            name="mochi",
            display_name="Mochi 1 (Genmo)",
            type=GeneratorType.LOCAL,
            text_to_video=True,
            image_to_video=True,
            min_duration=2.0,
            max_duration=5.0,
            min_resolution=(480, 480),
            max_resolution=(848, 480),
            supported_aspect_ratios=["16:9", "1:1"],
            min_steps=40,
            max_steps=100,
            default_steps=64,
            min_guidance=3.0,
            max_guidance=10.0,
            default_guidance=4.5,
            vram_required_gb=22.0,
            estimated_time_per_second=80.0,
            supports_negative_prompt=True,
            supports_seed=True,
        )
    
    async def load(self) -> bool:
        """Load the Mochi model"""
        if self._loaded:
            return True
        
        try:
            logger.info(f"Loading Mochi 1 from {self.MODEL_ID}...")
            
            from diffusers import MochiPipeline
            
            self._pipe = MochiPipeline.from_pretrained(
                self.MODEL_ID,
                torch_dtype=torch.bfloat16,
            )
            self._pipe.to(settings.device)
            
            # Enable memory optimizations
            self._pipe.enable_model_cpu_offload()
            self._pipe.enable_vae_tiling()
            
            self._loaded = True
            logger.info("Mochi 1 loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load Mochi 1: {e}")
            return False
    
    async def unload(self) -> None:
        """Unload the model"""
        if self._pipe:
            del self._pipe
            self._pipe = None
        
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        
        self._loaded = False
        logger.info("Mochi 1 unloaded")
    
    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        duration: float = 4.0,
        resolution: tuple = (848, 480),
        steps: int = 64,
        guidance: float = 4.5,
        seed: int = -1,
        image_path: Optional[Path] = None,
        callback: Optional[Callable[[int, int, Dict], None]] = None,
        **kwargs
    ) -> VideoResult:
        """Generate video with Mochi 1"""
        
        if not self._loaded:
            await self.load()
        
        start_time = time.time()
        
        if seed == -1:
            seed = random.randint(0, 2**32 - 1)
        
        generator = torch.Generator(device=settings.device).manual_seed(seed)
        
        # Mochi uses ~30 fps
        fps = 30
        num_frames = int(duration * fps)
        num_frames = max(84, min(163, (num_frames // 6) * 6 + 1))  # Mochi requirements
        
        try:
            loop = asyncio.get_event_loop()
            
            def _generate():
                # Wrapper to adapt diffusers callback to our interface
                def step_callback(pipe, step, timestep, callback_kwargs):
                    if callback:
                        callback(step, steps, {})
                    return callback_kwargs

                output = self._pipe(
                    prompt=prompt,
                    negative_prompt=negative_prompt if negative_prompt else None,
                    num_inference_steps=steps,
                    guidance_scale=guidance,
                    num_frames=num_frames,
                    width=resolution[0],
                    height=resolution[1],
                    generator=generator,
                    callback_on_step_end=step_callback,
                )
                return output.frames[0]
            
            frames = await loop.run_in_executor(None, _generate)
            
            # Save video
            output_dir = settings.artifacts_dir / "videos"
            output_dir.mkdir(parents=True, exist_ok=True)
            
            video_id = f"mochi_{int(time.time())}_{seed}"
            video_path = output_dir / f"{video_id}.mp4"
            
            from diffusers.utils import export_to_video
            export_to_video(frames, str(video_path), fps=fps)
            
            # Thumbnail
            thumb_dir = settings.artifacts_dir / "thumbnails"
            thumb_dir.mkdir(parents=True, exist_ok=True)
            thumb_path = thumb_dir / f"{video_id}.jpg"
            
            if hasattr(frames[0], 'save'):
                frames[0].save(str(thumb_path))
            else:
                import cv2
                import numpy as np
                frame_array = np.array(frames[0])
                cv2.imwrite(str(thumb_path), cv2.cvtColor(frame_array, cv2.COLOR_RGB2BGR))
            
            generation_time = time.time() - start_time
            logger.info(f"Mochi generation complete in {generation_time:.1f}s")
            
            return VideoResult(
                success=True,
                video_path=video_path,
                thumbnail_path=thumb_path,
                generator="mochi",
                prompt=prompt,
                negative_prompt=negative_prompt,
                seed=seed,
                steps=steps,
                guidance=guidance,
                duration=num_frames / fps,
                resolution=resolution,
                generation_time=generation_time,
            )
            
        except Exception as e:
            logger.error(f"Mochi generation failed: {e}")
            return VideoResult(
                success=False,
                error=str(e),
                generator="mochi",
                prompt=prompt,
                negative_prompt=negative_prompt,
                seed=seed,
                steps=steps,
                guidance=guidance,
                duration=duration,
                resolution=resolution,
                generation_time=time.time() - start_time,
            )
