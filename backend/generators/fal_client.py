"""fal.ai Cloud Generator - Access to cloud video models"""

import asyncio
import logging
import time
from pathlib import Path
from typing import Optional, List
import os
import httpx

from .base import BaseGenerator, VideoResult, GeneratorCapabilities, GeneratorType
from config import settings

logger = logging.getLogger(__name__)


# Available fal.ai video models with pricing (cost per second of generated video)
FAL_MODELS = {
    # Text-to-Video
    "kling-t2v-turbo": {
        "endpoint": "fal-ai/kling-video/v2.5-turbo/pro/text-to-video",
        "name": "Kling 2.5 Turbo (T2V)",
        "t2v": True,
        "i2v": False,
        "max_duration": 10,
        "cost_per_second": 0.20,  # ~$2.00 for 10s
    },
    "kling-t2v": {
        "endpoint": "fal-ai/kling-video/v2/standard/text-to-video",
        "name": "Kling 2.0 (T2V)",
        "t2v": True,
        "i2v": False,
        "max_duration": 10,
        "cost_per_second": 0.15,  # ~$1.50 for 10s
    },
    "veo3": {
        "endpoint": "fal-ai/veo3",
        "name": "Google Veo 3",
        "t2v": True,
        "i2v": False,
        "max_duration": 8,
        "supports_audio": True,
        "cost_per_second": 0.25,  # Premium model
    },
    "hunyuan-cloud": {
        "endpoint": "fal-ai/hunyuan-video",
        "name": "HunyuanVideo (Cloud)",
        "t2v": True,
        "i2v": False,
        "max_duration": 6,
        "cost_per_second": 0.10,  # ~$0.60 for 6s
    },
    "mochi-cloud": {
        "endpoint": "fal-ai/mochi-v1",
        "name": "Mochi 1 (Cloud)",
        "t2v": True,
        "i2v": False,
        "max_duration": 5,
        "cost_per_second": 0.08,  # ~$0.40 for 5s
    },
    "kandinsky": {
        "endpoint": "fal-ai/kandinsky-video",
        "name": "Kandinsky 5.0 Pro",
        "t2v": True,
        "i2v": False,
        "max_duration": 4,
        "cost_per_second": 0.12,
    },
    # Image-to-Video
    "kling-i2v": {
        "endpoint": "fal-ai/kling-video/v2.6/pro/image-to-video",
        "name": "Kling 2.6 Pro (I2V)",
        "t2v": False,
        "i2v": True,
        "max_duration": 10,
        "cost_per_second": 0.25,  # ~$2.50 for 10s
    },
    "veo2-i2v": {
        "endpoint": "fal-ai/veo2/image-to-video",
        "name": "Google Veo 2 (I2V)",
        "t2v": False,
        "i2v": True,
        "max_duration": 8,
        "cost_per_second": 0.22,
    },
    "minimax": {
        "endpoint": "fal-ai/minimax-video",
        "name": "MiniMax (Hailuo)",
        "t2v": True,
        "i2v": True,
        "max_duration": 6,
        "cost_per_second": 0.18,
    },
    "luma": {
        "endpoint": "fal-ai/luma-dream-machine",
        "name": "Luma Dream Machine 1.5",
        "t2v": True,
        "i2v": True,
        "max_duration": 5,
        "cost_per_second": 0.20,
    },
    "wan-cloud": {
        "endpoint": "fal-ai/wan/v2.2-a14b/image-to-video",
        "name": "Wan 2.2 (I2V Cloud)",
        "t2v": False,
        "i2v": True,
        "max_duration": 5,
        "cost_per_second": 0.12,
    },
    "pixverse": {
        "endpoint": "fal-ai/pixverse/v5/image-to-video",
        "name": "PixVerse v5 (I2V)",
        "t2v": False,
        "i2v": True,
        "max_duration": 5,
        "cost_per_second": 0.10,
    },
}


class FalGenerator(BaseGenerator):
    """
    fal.ai cloud video generator.
    Provides access to multiple cloud video models through a unified interface.
    """
    
    def __init__(self):
        super().__init__()
        self._client = None
        self._current_model = "kling-t2v-turbo"
    
    def get_capabilities(self) -> GeneratorCapabilities:
        """Return capabilities (these are general, actual caps depend on selected model)"""
        return GeneratorCapabilities(
            name="fal",
            display_name="fal.ai Cloud",
            type=GeneratorType.CLOUD,
            text_to_video=True,
            image_to_video=True,
            min_duration=2.0,
            max_duration=10.0,
            min_resolution=(512, 512),
            max_resolution=(1920, 1080),
            supported_aspect_ratios=["16:9", "9:16", "1:1", "4:3", "3:4"],
            min_steps=1,
            max_steps=100,
            default_steps=30,
            min_guidance=1.0,
            max_guidance=20.0,
            default_guidance=7.5,
            vram_required_gb=0.0,  # Cloud!
            estimated_time_per_second=10.0,
            supports_negative_prompt=True,
            supports_seed=True,
            supports_audio=True,  # Some models
        )
    
    def list_models(self) -> List[dict]:
        """List available fal.ai models"""
        return [
            {
                "id": model_id,
                "name": info["name"],
                "text_to_video": info["t2v"],
                "image_to_video": info["i2v"],
                "max_duration": info["max_duration"],
                "cost_per_second": info.get("cost_per_second", 0.10),
                "supports_audio": info.get("supports_audio", False),
            }
            for model_id, info in FAL_MODELS.items()
        ]
    
    def set_model(self, model_id: str):
        """Set the current model to use"""
        if model_id in FAL_MODELS:
            self._current_model = model_id
        else:
            raise ValueError(f"Unknown fal.ai model: {model_id}")
    
    async def load(self) -> bool:
        """Initialize fal client"""
        if self._loaded:
            return True
        
        try:
            import fal_client
            
            api_key = settings.fal.api_key
            if not api_key:
                logger.warning("fal.ai API key not configured")
                return False
            
            # Set API key in environment
            os.environ["FAL_KEY"] = api_key
            
            self._client = fal_client
            self._loaded = True
            logger.info("fal.ai client initialized")
            return True
            
        except ImportError:
            logger.error("fal-client package not installed")
            return False
        except Exception as e:
            logger.error(f"Failed to initialize fal.ai client: {e}")
            return False
    
    async def unload(self) -> None:
        """Unload fal client (no-op for cloud)"""
        self._client = None
        self._loaded = False
    
    async def generate(
        self,
        prompt: str,
        negative_prompt: str = "",
        duration: float = 5.0,
        resolution: tuple = (1280, 720),
        steps: int = 30,
        guidance: float = 7.5,
        seed: int = -1,
        image_path: Optional[Path] = None,
        model_id: Optional[str] = None,
        **kwargs
    ) -> VideoResult:
        """Generate video using fal.ai"""
        
        if not self._loaded:
            success = await self.load()
            if not success:
                return VideoResult(
                    success=False,
                    error="fal.ai client not initialized. Check API key.",
                    generator="fal",
                    prompt=prompt,
                )
        
        start_time = time.time()
        
        # Use specified model or current default
        use_model = model_id or self._current_model
        if use_model not in FAL_MODELS:
            return VideoResult(
                success=False,
                error=f"Unknown model: {use_model}",
                generator="fal",
                prompt=prompt,
            )
        
        model_info = FAL_MODELS[use_model]
        endpoint = model_info["endpoint"]
        
        # Build request
        request = {
            "prompt": prompt,
        }
        
        # Add negative prompt if supported
        if negative_prompt:
            request["negative_prompt"] = negative_prompt
        
        # Add duration (model-specific param names)
        if "kling" in use_model:
            request["duration"] = str(min(int(duration), model_info["max_duration"]))
        elif "veo" in use_model or "luma" in use_model:
            request["duration"] = min(duration, model_info["max_duration"])
        
        # Resolution / aspect ratio
        width, height = resolution
        if width > height:
            request["aspect_ratio"] = "16:9"
        elif height > width:
            request["aspect_ratio"] = "9:16"
        else:
            request["aspect_ratio"] = "1:1"
        
        # Seed
        if seed != -1:
            request["seed"] = seed
        
        # Image for I2V
        if image_path and model_info["i2v"]:
            # Would need to upload image to fal first
            # For now, read and encode as base64 or URL
            import base64
            with open(image_path, "rb") as f:
                image_data = base64.b64encode(f.read()).decode()
            request["image_url"] = f"data:image/png;base64,{image_data}"
        
        try:
            loop = asyncio.get_event_loop()
            
            def _run():
                return self._client.subscribe(
                    endpoint,
                    arguments=request,
                    with_logs=True,
                )
            
            result = await loop.run_in_executor(None, _run)
            
            # Download the video
            video_url = result.get("video", {}).get("url") or result.get("video_url")
            if not video_url:
                return VideoResult(
                    success=False,
                    error="No video URL in response",
                    generator="fal",
                    prompt=prompt,
                )
            
            # Download video
            output_dir = settings.artifacts_dir / "videos"
            output_dir.mkdir(parents=True, exist_ok=True)
            
            video_id = f"fal_{use_model}_{int(time.time())}"
            video_path = output_dir / f"{video_id}.mp4"
            
            async with httpx.AsyncClient() as client:
                response = await client.get(video_url)
                with open(video_path, "wb") as f:
                    f.write(response.content)
            
            # Create thumbnail from first frame
            thumb_dir = settings.artifacts_dir / "thumbnails"
            thumb_dir.mkdir(parents=True, exist_ok=True)
            thumb_path = thumb_dir / f"{video_id}.jpg"
            
            try:
                import cv2
                cap = cv2.VideoCapture(str(video_path))
                ret, frame = cap.read()
                if ret:
                    cv2.imwrite(str(thumb_path), frame)
                cap.release()
            except Exception as e:
                logger.warning(f"Failed to create thumbnail: {e}")
                thumb_path = None
            
            generation_time = time.time() - start_time
            logger.info(f"fal.ai generation complete in {generation_time:.1f}s")
            
            return VideoResult(
                success=True,
                video_path=video_path,
                thumbnail_path=thumb_path,
                generator=f"fal:{use_model}",
                prompt=prompt,
                negative_prompt=negative_prompt,
                seed=seed,
                steps=steps,
                guidance=guidance,
                duration=duration,
                resolution=resolution,
                generation_time=generation_time,
            )
            
        except Exception as e:
            logger.error(f"fal.ai generation failed: {e}")
            return VideoResult(
                success=False,
                error=str(e),
                generator=f"fal:{use_model}",
                prompt=prompt,
                negative_prompt=negative_prompt,
                seed=seed,
                duration=duration,
                resolution=resolution,
                generation_time=time.time() - start_time,
            )
