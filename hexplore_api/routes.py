"""API endpoints. Every route is mounted under the /api prefix."""

import time
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Query, Response

from hexplore_api.schemas import (
    ErrorResponse,
    HealthResponse,
    MapResponse,
    ParametersResponse,
    RunResponse,
)
from hexplore_engine import ENGINE_VERSION
from hexplore_engine.config import SEED_MAX, SEED_MIN
from hexplore_engine.ga import run_ga
from hexplore_engine.layers import EvalLayers, build_layers
from hexplore_engine.mapgen import MapResult, generate_map
from hexplore_engine.serialize import map_to_dict, parameters_to_dict, run_to_dict

router = APIRouter(prefix="/api")

# Responses depend only on (seed, ENGINE_VERSION), so CDNs may cache them forever (§2, §6.5).
IMMUTABLE_CACHE = "public, s-maxage=31536000, immutable"
# Operational parameter of the API, not of the model (D23): maps kept in memory per instance.
MAP_CACHE_SIZE = 16

SeedParam = Annotated[
    int, Query(ge=SEED_MIN, le=SEED_MAX, description="Map seed; same seed, same map.")
]
VersionParam = Annotated[
    str | None,
    Query(description="Engine version used only to change the URL (cache busting); not validated."),
]
ERRORS = {500: {"model": ErrorResponse, "description": "MAP_GENERATION_FAILED or INTERNAL_ERROR"}}


@lru_cache(maxsize=MAP_CACHE_SIZE)
def prepared_map(seed: int) -> tuple[MapResult, EvalLayers]:
    """Map and evaluation layers of a seed, reused across requests (D23).

    B_alc is a lazy property of the layers: /api/run computes it on first use and it stays
    cached on the same object, so /api/map does not pay for it.
    """
    result = generate_map(seed)
    return result, build_layers(result.grid)


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness check that also reports the engine version."""
    return HealthResponse(status="ok", engine_version=ENGINE_VERSION)


@router.get("/parameters", response_model=ParametersResponse)
def get_parameters() -> dict:
    """Read-only parameters shown by the interface (contract §6.2)."""
    return parameters_to_dict()


@router.get("/map", response_model=MapResponse, responses=ERRORS)
def get_map(response: Response, seed: SeedParam, v: VersionParam = None) -> dict:
    """Fine map of the seed (contract §6.3)."""
    result, _ = prepared_map(seed)
    response.headers["Cache-Control"] = IMMUTABLE_CACHE
    return map_to_dict(result)


@router.get("/run", response_model=RunResponse, responses=ERRORS)
def get_run(response: Response, seed: SeedParam, v: VersionParam = None) -> dict:
    """Generate (or reuse) the seed's map and run the GA (contract §6.4)."""
    start = time.perf_counter()
    _, layers = prepared_map(seed)
    result = run_ga(seed, layers)
    elapsed_ms = int((time.perf_counter() - start) * 1_000)
    response.headers["Cache-Control"] = IMMUTABLE_CACHE
    return run_to_dict(result, layers, elapsed_ms)
