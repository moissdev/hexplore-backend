"""Pydantic models that mirror the API contract (docs/02-tecnico.md §6)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class ContractModel(BaseModel):
    """Base for every response model: unknown fields are a contract violation."""

    model_config = ConfigDict(extra="forbid")


# --- §6.1 -------------------------------------------------------------------------


class HealthResponse(ContractModel):
    """Response of GET /api/health (contract §6.1)."""

    status: Literal["ok"]
    engine_version: str


# --- §6.3 -------------------------------------------------------------------------


class FineGrid(ContractModel):
    width: int
    height: int
    cell_m: int
    encoding: Literal["base64-uint8-rowmajor"]
    data: str


class Zone(ContractModel):
    code: int
    key: str


class TownPosition(ContractModel):
    x_m: float
    y_m: float


class ZoneProportions(ContractModel):
    selva: float
    matorral: float
    cultivo_bajo: float
    intensiva: float
    pastizal: float
    urbana: float
    agua: float
    camino: float


class MapStats(ContractModel):
    proportions: ZoneProportions
    attempts: int


class MapResponse(ContractModel):
    """Response of GET /api/map (contract §6.3)."""

    seed: int
    engine_version: str
    grid: FineGrid
    zones: list[Zone]
    towns: list[TownPosition]
    stats: MapStats


# --- §6.5 -------------------------------------------------------------------------


class ErrorDetail(ContractModel):
    code: Literal["MAP_GENERATION_FAILED", "INTERNAL_ERROR"]
    message: str


class ErrorResponse(ContractModel):
    """Body of 500 responses (contract §6.5)."""

    error: ErrorDetail
