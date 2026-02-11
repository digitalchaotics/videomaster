"""Artifacts API Routes"""

from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from dataclasses import asdict

from .storage import artifact_storage

router = APIRouter()


class UpdateArtifactRequest(BaseModel):
    tags: Optional[list[str]] = None
    notes: Optional[str] = None
    favorite: Optional[bool] = None


@router.get("")
async def list_artifacts(
    story_id: Optional[str] = None,
    scene_id: Optional[str] = None,
    shot_id: Optional[str] = None,
    generator: Optional[str] = None,
    status: Optional[str] = None,
    favorites_only: bool = False,
    limit: int = 100,
    offset: int = 0
):
    """List artifacts with optional filters"""
    artifacts = await artifact_storage.list(
        story_id=story_id,
        scene_id=scene_id,
        shot_id=shot_id,
        generator=generator,
        status=status,
        favorites_only=favorites_only,
        limit=limit,
        offset=offset
    )
    return [asdict(a) for a in artifacts]


@router.get("/stats")
async def get_stats():
    """Get artifact storage statistics"""
    return await artifact_storage.get_stats()


@router.get("/search")
async def search_artifacts(q: str, limit: int = 50):
    """Search artifacts by prompt or notes"""
    artifacts = await artifact_storage.search(q, limit)
    return [asdict(a) for a in artifacts]


@router.get("/{artifact_id}")
async def get_artifact(artifact_id: str):
    """Get artifact by ID"""
    artifact = await artifact_storage.get(artifact_id)
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found")
    return asdict(artifact)


@router.get("/{artifact_id}/recreate")
async def get_recreation_params(artifact_id: str):
    """Get parameters to recreate an artifact"""
    artifact = await artifact_storage.get(artifact_id)
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found")
    return artifact.get_recreation_command()


@router.patch("/{artifact_id}")
async def update_artifact(artifact_id: str, request: UpdateArtifactRequest):
    """Update artifact metadata"""
    updates = {}
    if request.tags is not None:
        updates['tags'] = request.tags
    if request.notes is not None:
        updates['notes'] = request.notes
    if request.favorite is not None:
        updates['favorite'] = request.favorite
    
    artifact = await artifact_storage.update(artifact_id, updates)
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found")
    
    return asdict(artifact)


@router.delete("/{artifact_id}")
async def delete_artifact(artifact_id: str):
    """Delete an artifact"""
    success = await artifact_storage.delete(artifact_id)
    if not success:
        raise HTTPException(status_code=404, detail="Artifact not found")
    return {"status": "deleted"}
