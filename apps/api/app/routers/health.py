from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import settings
from app.core.observability import metrics_snapshot

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: str
    version: str
    commit: str
    ai_enabled: bool


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        version=settings.version,
        commit=settings.transmuter_build_commit,
        ai_enabled=settings.ai_enabled,
    )


@router.get("/metrics")
async def metrics() -> dict:
    return metrics_snapshot()
