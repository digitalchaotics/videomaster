"""VideoMaster Configuration Management"""

import os
import json
from pathlib import Path
from typing import Optional, Dict, Any
from pydantic import BaseModel
from pydantic_settings import BaseSettings


class GeneratorConfig(BaseModel):
    """Configuration for a single generator"""
    enabled: bool = True
    default_steps: int = 25
    default_guidance: float = 7.5
    max_duration: int = 10  # seconds


class OllamaConfig(BaseModel):
    """Ollama LLM configuration"""
    host: str = "http://localhost:11434"
    default_model: str = "gemma3:27b"
    enhancement_enabled: bool = True


class FalConfig(BaseModel):
    """fal.ai API configuration"""
    api_key: Optional[str] = None
    default_model: str = "fal-ai/kling-video/v2.5-turbo/pro/text-to-video"
    

class Settings(BaseSettings):
    """Main application settings"""
    
    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False
    
    # Paths
    base_dir: Path = Path(__file__).parent.parent
    data_dir: Path = base_dir / "data"
    artifacts_dir: Path = data_dir / "artifacts"
    storyboards_dir: Path = data_dir / "storyboards"
    models_dir: Path = data_dir / "models"  # Not used for caching - models use shared HF cache
    config_file: Path = data_dir / "config.json"
    
    # GPU Settings
    device: str = "cuda"
    torch_dtype: str = "float16"  # or bfloat16 for newer models
    
    # Generator defaults
    generators: Dict[str, GeneratorConfig] = {
        "wan": GeneratorConfig(default_steps=30, default_guidance=7.0),
        "ltx": GeneratorConfig(default_steps=50, default_guidance=3.0),
        "ltx2": GeneratorConfig(default_steps=40, default_guidance=3.5),
        "hunyuan": GeneratorConfig(default_steps=50, default_guidance=6.0),
        "cogvideo": GeneratorConfig(default_steps=50, default_guidance=6.0),
        "mochi": GeneratorConfig(default_steps=64, default_guidance=4.5),
    }
    
    # Ollama
    ollama: OllamaConfig = OllamaConfig()
    
    # fal.ai
    fal: FalConfig = FalConfig()
    
    class Config:
        env_prefix = "VIDEOMASTER_"
        env_nested_delimiter = "__"
    
    def ensure_directories(self):
        """Create required directories if they don't exist"""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        self.storyboards_dir.mkdir(parents=True, exist_ok=True)
        self.models_dir.mkdir(parents=True, exist_ok=True)
    
    def load_user_config(self):
        """Load user configuration from file"""
        if self.config_file.exists():
            with open(self.config_file, 'r') as f:
                user_config = json.load(f)
                if 'fal_api_key' in user_config:
                    self.fal.api_key = user_config['fal_api_key']
                if 'ollama' in user_config:
                    if 'default_model' in user_config['ollama']:
                        self.ollama.default_model = user_config['ollama']['default_model']
                    if 'host' in user_config['ollama']:
                        self.ollama.host = user_config['ollama']['host']
    
    def save_user_config(self, config_data: Dict[str, Any]):
        """Save user configuration to file"""
        existing = {}
        if self.config_file.exists():
            with open(self.config_file, 'r') as f:
                existing = json.load(f)
        
        existing.update(config_data)
        
        with open(self.config_file, 'w') as f:
            json.dump(existing, f, indent=2)


# Global settings instance
settings = Settings()
settings.ensure_directories()
settings.load_user_config()
