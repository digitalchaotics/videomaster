"""LTX-2 Generator - Next-gen 4K video generation"""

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


class LTX2Generator(BaseGenerator):
    """
    LTX-2 generator from Lightricks.
    Next-gen model with 4K fidelity, up to 10 second videos.
    Up to 50% lower compute cost than competitors.
    
    Hugging Face: Lightricks/LTX-2
    """
    
    MODEL_ID = "Lightricks/LTX-2"
    
    def __init__(self):
        super().__init__()
        self._pipe = None
    
    def get_capabilities(self) -> GeneratorCapabilities:
        return GeneratorCapabilities(
            name="ltx2",
            display_name="LTX-2 (Lightricks)",
            type=GeneratorType.LOCAL,
            text_to_video=True,
            image_to_video=True,
            min_duration=2.0,
            max_duration=10.0,  # Supports up to 10 seconds
            min_resolution=(256, 256),
            max_resolution=(1920, 1080),  # 4K support
            supported_aspect_ratios=["1:1", "16:9", "9:16", "4:3"],
            min_steps=20,
            max_steps=100,
            default_steps=40,
            min_guidance=1.0,
            max_guidance=10.0,
            default_guidance=3.5,
            vram_required_gb=16.0,
            estimated_time_per_second=12.0,  # Even faster than LTX-Video!
            supports_negative_prompt=True,
            supports_seed=True,
        )
    
    async def load(self) -> bool:
        """Load the LTX-2 model"""
        if self._loaded:
            return True
        
        try:
            logger.info(f"Loading LTX-2 from {self.MODEL_ID}...")
            
            # Import in load to avoid startup delays
            from diffusers import DiffusionPipeline
            
            # LTX-2 requires custom pipeline code, so use DiffusionPipeline with trust_remote_code
            # Try local cache first to avoid re-downloading
            try:
                self._pipe = DiffusionPipeline.from_pretrained(
                    self.MODEL_ID,
                    torch_dtype=torch.float16 if settings.torch_dtype == "float16" else torch.bfloat16,
                    trust_remote_code=True,
                    local_files_only=True,  # Use only cached files
                )
            except Exception as e:
                logger.warning(f"Local cache load failed, downloading: {e}")
                self._pipe = DiffusionPipeline.from_pretrained(
                    self.MODEL_ID,
                    torch_dtype=torch.float16 if settings.torch_dtype == "float16" else torch.bfloat16,
                    trust_remote_code=True,
                )
            
            self._pipe.to(settings.device)
            
            # Enable memory optimizations
            self._pipe.enable_model_cpu_offload()
            
            self._loaded = True
            logger.info("LTX-2 loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load LTX-2: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    async def unload(self):
        """Unload the model to free VRAM"""
        if self._pipe:
            del self._pipe
            self._pipe = None
            torch.cuda.empty_cache()
            self._loaded = False
            logger.info("LTX-2 unloaded")
    
    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        duration: float = 5.0,
        resolution: tuple = (512, 512),
        steps: int = 40,
        guidance: float = 3.5,
        seed: int = -1,
        image_path: Optional[Path] = None,
        callback: Optional[Callable[[int, int, Dict], None]] = None,
        **kwargs
    ) -> VideoResult:
        """Generate video using LTX-2"""
        
        start_time = time.time()
        logger.info(f"LTX-2 generate called. Prompt: {prompt[:30]}...")
        result = VideoResult(
            prompt=prompt,
            negative_prompt=negative_prompt,
            duration=duration,
            resolution=resolution,
            steps=steps,
            guidance=guidance,
            seed=seed,
        )
        
        try:
            # Ensure model is loaded
            if not self._loaded:
                await self.load()
            
            # Calculate frames (must be divisible by 8 + 1)
            fps = 24  # LTX-2 standard
            total_frames = int(duration * fps)
            # Round to nearest (8*n + 1)
            num_frames = ((total_frames - 1) // 8) * 8 + 1
            num_frames = max(9, num_frames)  # Minimum 9 frames
            
            logger.info(f"Generating with LTX-2: {num_frames} frames at {resolution}")
            
            # Set seed
            if seed == -1:
                seed = random.randint(0, 2**32 - 1)
            generator = torch.Generator(device=settings.device).manual_seed(seed)
            result.seed = seed
            
            # Generate
            loop = asyncio.get_event_loop()
            
            def _generate():
                logger.info("Starting LTX-2 _generate inside thread")
                # Width/height must be divisible by 32
                width = (resolution[0] // 32) * 32
                height = (resolution[1] // 32) * 32
                
                # Wrapper to adapt diffusers callback to our interface
                def step_callback(pipe, step, timestep, callback_kwargs):
                    if callback:
                        try:
                            # logger.debug(f"LTX-2 callback step {step}")
                            callback(step, steps, {})
                        except Exception as e:
                            logger.error(f"Error in LTX-2 callback: {e}")
                    return callback_kwargs
                
                logger.info(f"Calling pipeline with steps={steps}, frames={num_frames}")
                output = self._pipe(
                    prompt=prompt,
                    negative_prompt=negative_prompt if negative_prompt else None,
                    num_inference_steps=steps,
                    guidance_scale=guidance,
                    num_frames=num_frames,
                    width=width,
                    height=height,
                    generator=generator,
                    callback_on_step_end=step_callback,
                )
                logger.info("Pipeline execution finished")
                return output.frames[0]
            
            frames = await loop.run_in_executor(None, _generate)
            
            # Save video
            output_dir = settings.artifacts_dir / "videos"
            output_dir.mkdir(parents=True, exist_ok=True)
            
            timestamp = int(time.time())
            video_path = output_dir / f"ltx2_{timestamp}.mp4"
            thumbnail_path = output_dir / f"ltx2_{timestamp}_thumb.jpg"
            
            # Convert frames to video
            import imageio
            fps_actual = len(frames) / duration
            imageio.mimsave(video_path, frames, fps=fps_actual, codec='libx264')
            
            # Save thumbnail (middle frame)
            mid_frame = frames[len(frames) // 2]
            imageio.imwrite(thumbnail_path, mid_frame)
            
            result.success = True
            result.video_path = str(video_path)
            result.thumbnail_path = str(thumbnail_path)
            result.generation_time = time.time() - start_time
            
            logger.info(f"LTX-2 generated video in {result.generation_time:.1f}s")
            
        except Exception as e:
            result.success = False
            result.error = str(e)
            logger.error(f"LTX-2 generation failed: {e}")
            import traceback
            traceback.print_exc()
        
        return result
