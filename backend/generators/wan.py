"""Wan 2.1/2.2 Video Generator - Alibaba's open-source model"""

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


class WanGenerator(BaseGenerator):
    """
    Wan 2.1/2.2 video generator from Alibaba.
    Good balance of quality and speed, ~8GB VRAM for 1.3B model.
    
    Hugging Face: Wan-AI/Wan2.1-T2V-1.3B
    """
    
    MODEL_ID = "Wan-AI/Wan2.1-T2V-1.3B-Diffusers"
    
    def __init__(self):
        super().__init__()
        self._pipe = None
    
    def get_capabilities(self) -> GeneratorCapabilities:
        return GeneratorCapabilities(
            name="wan",
            display_name="Wan 2.1 (Alibaba)",
            type=GeneratorType.LOCAL,
            text_to_video=True,
            image_to_video=False,  # 1.3B is text only
            min_duration=2.0,
            max_duration=6.0,
            min_resolution=(320, 320),
            max_resolution=(832, 480),  # 480p max
            supported_aspect_ratios=["16:9", "9:16", "1:1"],
            min_steps=20,
            max_steps=60,
            default_steps=30,
            min_guidance=3.0,
            max_guidance=12.0,
            default_guidance=7.0,
            vram_required_gb=8.0,
            estimated_time_per_second=45.0,
            supports_negative_prompt=True,
            supports_seed=True,
        )
    
    async def load(self) -> bool:
        """Load the Wan model"""
        if self._loaded:
            return True
        
        try:
            logger.info(f"Loading Wan 2.1 from {self.MODEL_ID}...")
            
            from diffusers import AutoencoderKLWan, WanPipeline
            from transformers import CLIPTextModel, CLIPTokenizer
            
            # Load VAE
            vae = AutoencoderKLWan.from_pretrained(
                self.MODEL_ID,
                subfolder="vae",
                torch_dtype=torch.float32,  # VAE needs float32
            )
            
            # Load pipeline
            self._pipe = WanPipeline.from_pretrained(
                self.MODEL_ID,
                vae=vae,
                torch_dtype=torch.bfloat16,
            )
            self._pipe.to(settings.device)
            
            # Memory optimization
            self._pipe.enable_model_cpu_offload()
            
            self._loaded = True
            logger.info("Wan 2.1 loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load Wan 2.1: {e}")
            return False
    
    async def unload(self) -> None:
        """Unload the model from GPU"""
        if self._pipe:
            del self._pipe
            self._pipe = None
        
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        
        self._loaded = False
        logger.info("Wan 2.1 unloaded")
    
    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        duration: float = 5.0,
        resolution: tuple = (832, 480),
        steps: int = 30,
        guidance: float = 7.0,
        seed: int = -1,
        image_path: Optional[Path] = None,
        callback: Optional[Callable[[int, int, Dict], None]] = None,
        **kwargs
    ) -> VideoResult:
        """Generate video with Wan 2.1"""
        
        if not self._loaded:
            await self.load()
        
        start_time = time.time()
        
        # Handle seed
        if seed == -1:
            seed = random.randint(0, 2**32 - 1)
        
        generator = torch.Generator(device=settings.device).manual_seed(seed)
        
        # Wan uses ~16 fps, calculate frames
        fps = 16
        num_frames = int(duration * fps)
        # Round to model requirements (typically multiples of 4 or 8)
        num_frames = max(24, (num_frames // 4) * 4)
        
        try:
            loop = asyncio.get_event_loop()
            
            def _generate():
                # Wrapper to adapt diffusers callback to our interface
                def step_callback(pipe, step, timestep, callback_kwargs):
                    if callback:
                        # Wan pipeline might report step differently, but standard diffusers is sufficient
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
            
            video_id = f"wan_{int(time.time())}_{seed}"
            video_path = output_dir / f"{video_id}.mp4"
            
            from diffusers.utils import export_to_video
            export_to_video(frames, str(video_path), fps=fps)
            
            # Create thumbnail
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
            logger.info(f"Wan generation complete in {generation_time:.1f}s")
            
            return VideoResult(
                success=True,
                video_path=video_path,
                thumbnail_path=thumb_path,
                generator="wan",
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
            logger.error(f"Wan generation failed: {e}")
            return VideoResult(
                success=False,
                error=str(e),
                generator="wan",
                prompt=prompt,
                negative_prompt=negative_prompt,
                seed=seed,
                steps=steps,
                guidance=guidance,
                duration=duration,
                resolution=resolution,
                generation_time=time.time() - start_time,
            )
