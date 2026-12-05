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


# --- §6.2 -------------------------------------------------------------------------


class VisibleParameters(ContractModel):
    price_mxn_kg: float
    cost_hive_mxn: float
    cost_apiary_mxn: float
    q_kg: float
    k_max_kg_ha: float
    lambda_km: float
    r_km: float


class Weights(ContractModel):
    profit: float
    exposure: float
    access: float
    competition: float


class InternalParameters(ContractModel):
    map_size_m: int
    fine_cell_m: int
    eval_cell_m: int
    s_max: float
    urban_safety_m: int
    risk_buffer_m: int
    weights: Weights
    n_max: int
    c_max: int
    pop_size: int
    max_generations: int
    patience: int


class ParametersResponse(ContractModel):
    """Response of GET /api/parameters (contract §6.2)."""

    engine_version: str
    visible: VisibleParameters
    internal: InternalParameters


# --- §6.4 -------------------------------------------------------------------------


class RunSummary(ContractModel):
    generations_run: int
    stop_reason: Literal["patience", "max_generations", "timeout"]
    elapsed_ms: int
    evaluations: int


class ApiaryPosition(ContractModel):
    x_m: float
    y_m: float
    hives: int


class BestChange(ContractModel):
    generation: int
    apiaries: list[ApiaryPosition]


class RunHistory(ContractModel):
    generation: list[int]
    best: list[float]
    mean: list[float]
    worst: list[float]
    feasible_ratio: list[float]
    best_changes: list[BestChange]


class SolutionMetrics(ContractModel):
    net_profit_mxn: float
    honey_kg: float
    active_apiaries: int
    total_hives: int
    exposure: float
    access_distance_m: float
    competition: float
    overload: float


class EvalCell(ContractModel):
    row: int
    col: int


class ApiarySheet(ContractModel):
    id: str
    x_m: float
    y_m: float
    eval_cell: EvalCell
    hives: int
    honey_kg: float
    exposure: float
    road_distance_m: float
    shared_ratio: float


class Heatmap(ContractModel):
    width: int
    height: int
    encoding: Literal["base64-uint8-rowmajor"]
    data: str
    scale_max: float


class Solution(ContractModel):
    rank: int
    feasible: bool
    fitness: float
    violation: float
    metrics: SolutionMetrics
    apiaries: list[ApiarySheet]
    heatmap: Heatmap


class RunResponse(ContractModel):
    """Response of GET /api/run (contract §6.4)."""

    seed: int
    engine_version: str
    summary: RunSummary
    history: RunHistory
    top: list[Solution]


# --- §6.5 -------------------------------------------------------------------------


class ErrorDetail(ContractModel):
    code: Literal["MAP_GENERATION_FAILED", "INTERNAL_ERROR"]
    message: str


class ErrorResponse(ContractModel):
    """Body of 500 responses (contract §6.5)."""

    error: ErrorDetail
