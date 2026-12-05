"""API endpoints. Every route is mounted under the /api prefix."""

from typing import Annotated

from fastapi import APIRouter, Query, Response

from hexplore_api.schemas import ErrorResponse, HealthResponse, MapResponse
from hexplore_engine import ENGINE_VERSION
from hexplore_engine.config import SEED_MAX, SEED_MIN
from hexplore_engine.mapgen import generate_map
from hexplore_engine.serialize import map_to_dict

router = APIRouter(prefix="/api")

# Responses depend only on (seed, ENGINE_VERSION), so CDNs may cache them forever (§2, §6.5).
IMMUTABLE_CACHE = "public, s-maxage=31536000, immutable"

SeedParam = Annotated[
    int, Query(ge=SEED_MIN, le=SEED_MAX, description="Map seed; same seed, same map.")
]
VersionParam = Annotated[
    str | None,
    Query(description="Engine version used only to change the URL (cache busting); not validated."),
]


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness check that also reports the engine version."""
    return HealthResponse(status="ok", engine_version=ENGINE_VERSION)


@router.get(
    "/map",
    response_model=MapResponse,
    responses={500: {"model": ErrorResponse, "description": "MAP_GENERATION_FAILED"}},
)
def get_map(response: Response, seed: SeedParam, v: VersionParam = None) -> dict:
    """Fine map of the seed (contract §6.3)."""
    result = generate_map(seed)
    response.headers["Cache-Control"] = IMMUTABLE_CACHE
    return map_to_dict(result)
