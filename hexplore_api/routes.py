"""API endpoints. Every route is mounted under the /api prefix."""

from fastapi import APIRouter

from hexplore_api.schemas import HealthResponse
from hexplore_engine import ENGINE_VERSION

router = APIRouter(prefix="/api")


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness check that also reports the engine version."""
    return HealthResponse(status="ok", engine_version=ENGINE_VERSION)
