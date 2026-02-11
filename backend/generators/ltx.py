"""LTXVideo Generator - Fast local video generation"""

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


class LTXGenerator(BaseGenerator):
    """
    LTXVideo generator from Lightricks.
    Known for fast, near real-time video generation.
    
    Hugging Face: Lightricks/LTX-Video
    """
    
    MODEL_ID = "Lightricks/LTX-Video"
    
    def __init__(self):
        super().__init__()
        self._pipe = None
    
    def get_capabilities(self) -> GeneratorCapabilities:
        return GeneratorCapabilities(
            name="ltx",
            display_name="LTXVideo (Lightricks)",
            type=GeneratorType.LOCAL,
            text_to_video=True,
            image_to_video=True,
            min_duration=2.0,
            max_duration=8.0,
            min_resolution=(256, 256),
            max_resolution=(768, 768),
            supported_aspect_ratios=["1:1", "16:9", "9:16"],
            min_steps=20,
            max_steps=100,
            default_steps=50,
            min_guidance=1.0,
            max_guidance=10.0,
            default_guidance=3.0,
            vram_required_gb=12.0,
            estimated_time_per_second=15.0,  # Fast!
            supports_negative_prompt=True,
            supports_seed=True,
        )
    
    async def load(self) -> bool:
        """Load the LTX model"""
        if self._loaded:
            return True
        
        try:
            logger.info(f"Loading LTXVideo from {self.MODEL_ID}...")
            
            # Import in load to avoid startup delays
            from diffusers import LTXPipeline
            from transformers import T5EncoderModel, T5Tokenizer
            
            # Explicitly load the text encoder and tokenizer first
            text_encoder = T5EncoderModel.from_pretrained(
                self.MODEL_ID,
                subfolder="text_encoder",
                torch_dtype=torch.float16 if settings.torch_dtype == "float16" else torch.bfloat16,
            )
            
            tokenizer = T5Tokenizer.from_pretrained(
                self.MODEL_ID,
                subfolder="tokenizer",
            )
            
            # Load pipeline with pre-loaded components
            self._pipe = LTXPipeline.from_pretrained(
                self.MODEL_ID,
                text_encoder=text_encoder,
                tokenizer=tokenizer,
                torch_dtype=torch.float16 if settings.torch_dtype == "float16" else torch.bfloat16,
            )
            self._pipe.to(settings.device)
            
            # Enable memory optimizations
            self._pipe.enable_model_cpu_offload()
            
            self._loaded = True
            logger.info("LTXVideo loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load LTXVideo: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    async def unload(self) -> None:
        """Unload the model from GPU"""
        if self._pipe:
            del self._pipe
            self._pipe = None
        
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
        
        self._loaded = False
        logger.info("LTXVideo unloaded")
    
    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        duration: float = 5.0,
        resolution: tuple = (512, 512),
        steps: int = 50,
        guidance: float = 3.0,
        seed: int = -1,
        image_path: Optional[Path] = None,
        callback: Optional[Callable[[int, int, Dict], None]] = None,
        **kwargs
    ) -> VideoResult:
        """Generate video with LTXVideo"""
        
        if not self._loaded:
            await self.load()
        
        start_time = time.time()
        
        # Handle seed
        if seed == -1:
            seed = random.randint(0, 2**32 - 1)
        
        generator = torch.Generator(device=settings.device).manual_seed(seed)
        
        # Calculate frames (LTX uses about 8 fps by default)
        fps = 8
        num_frames = int(duration * fps)
        # Must be a specific count for the model
        num_frames = max(16, (num_frames // 8) * 8)  # Multiple of 8
        
        try:
            # Run generation in thread pool to avoid blocking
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
            
            video_id = f"ltx_{int(time.time())}_{seed}"
            video_path = output_dir / f"{video_id}.mp4"
            
            # Export frames to video
            from diffusers.utils import export_to_video
            export_to_video(frames, str(video_path), fps=fps)
            
            # Create thumbnail from first frame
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
            logger.info(f"LTX generation complete in {generation_time:.1f}s")
            
            return VideoResult(
                success=True,
                video_path=video_path,
                thumbnail_path=thumb_path,
                generator="ltx",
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
            logger.error(f"LTX generation failed: {e}")
            return VideoResult(
                success=False,
                error=str(e),
                generator="ltx",
                prompt=prompt,
                negative_prompt=negative_prompt,
                seed=seed,
                steps=steps,
                guidance=guidance,
                duration=duration,
                resolution=resolution,
                generation_time=time.time() - start_time,
            )
