"""VideoMaster - AI Video Generation & Storyboarding Platform"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse

from config import settings

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle management"""
    logger.info("Starting VideoMaster...")
    logger.info(f"Data directory: {settings.data_dir}")
    logger.info(f"Device: {settings.device}")
    
    # Import here to avoid circular imports
    from generators.manager import generator_manager
    from job_queue.manager import queue_manager
    
    # Initialize managers
    await generator_manager.initialize()
    await queue_manager.initialize()
    
    yield
    
    # Cleanup
    logger.info("Shutting down VideoMaster...")
    await queue_manager.cleanup()
    await generator_manager.cleanup()


app = FastAPI(
    title="VideoMaster",
    description="AI Video Generation & Storyboarding Platform",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# === API Routes ===

# Import and include routers
from generators.routes import router as generators_router
from storyboard.routes import router as storyboard_router
from storyteller.routes import router as storyteller_router
from artifacts.routes import router as artifacts_router

app.include_router(generators_router, prefix="/api/generators", tags=["generators"])
app.include_router(storyboard_router, prefix="/api/storyboard", tags=["storyboard"])
app.include_router(storyteller_router, prefix="/api/storyteller", tags=["storyteller"])
app.include_router(artifacts_router, prefix="/api/artifacts", tags=["artifacts"])


# === Settings API ===

@app.get("/api/settings")
async def get_settings():
    """Get current application settings"""
    return {
        "ollama": {
            "host": settings.ollama.host,
            "default_model": settings.ollama.default_model,
            "enhancement_enabled": settings.ollama.enhancement_enabled
        },
        "fal": {
            "has_key": settings.fal.api_key is not None,
            "default_model": settings.fal.default_model
        },
        "generators": {
            name: {"enabled": cfg.enabled, "default_steps": cfg.default_steps}
            for name, cfg in settings.generators.items()
        }
    }


@app.post("/api/settings")
async def update_settings(data: dict):
    """Update application settings"""
    config_update = {}
    
    if "fal_api_key" in data:
        settings.fal.api_key = data["fal_api_key"]
        config_update["fal_api_key"] = data["fal_api_key"]
    
    if "ollama" in data:
        if "default_model" in data["ollama"]:
            settings.ollama.default_model = data["ollama"]["default_model"]
        if "host" in data["ollama"]:
            settings.ollama.host = data["ollama"]["host"]
        config_update["ollama"] = data["ollama"]
    
    if config_update:
        settings.save_user_config(config_update)
    
    return {"status": "ok"}


@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    import torch
    return {
        "status": "healthy",
        "cuda_available": torch.cuda.is_available(),
        "cuda_device": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None,
        "cuda_memory_gb": round(torch.cuda.get_device_properties(0).total_memory / 1e9, 1) if torch.cuda.is_available() else 0
    }


# === Static Files ===

# Mount frontend static files
frontend_dir = Path(__file__).parent.parent / "frontend"
app.mount("/css", StaticFiles(directory=frontend_dir / "css"), name="css")
app.mount("/js", StaticFiles(directory=frontend_dir / "js"), name="js")

# Serve generated artifacts
app.mount("/artifacts", StaticFiles(directory=settings.artifacts_dir), name="artifacts")


@app.get("/")
async def serve_index():
    """Serve the main application"""
    return FileResponse(frontend_dir / "index.html")


@app.get("/{path:path}")
async def serve_frontend(path: str):
    """Catch-all for frontend routes"""
    file_path = frontend_dir / path
    if file_path.exists() and file_path.is_file():
        return FileResponse(file_path)
    return FileResponse(frontend_dir / "index.html")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug
    )
