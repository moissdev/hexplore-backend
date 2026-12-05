"""Production model and metrics (docs/02-tecnico.md §5.4; 01-propuesta.md §6-7; D19).

For each active apiary ``i`` in evaluation cell ``(ci, cj)`` with ``n_i`` hives:

1. Kernel window clipped to the map edges.
2. ``D_i = n_i * Q * kernel_window * potential_window / denominator[ci, cj]``
   (no production when the denominator is 0).
3. ``T += D_i`` and ``k_c += (D_i > 0)``.
4. ``f = min(1, capacity / T)`` (``f = 1`` where ``T = 0``).
5. ``P_i = D_i * f``; honey of the apiary = ``P_i.sum()``.

Production uses the centre of the evaluation cell; the continuous position is only
reported. Layers and kernel come precomputed from ``layers.build_layers``.
"""

import math
from dataclasses import dataclass

import numpy as np

from hexplore_engine.config import (
    COST_APIARY_MXN,
    COST_HIVE_MXN,
    EVAL_CELL_M,
    EVAL_N,
    PRICE_MXN_KG,
    Q_KG,
)
from hexplore_engine.layers import EvalLayers, foraging_kernel


def round_hives(hives: float) -> int:
    """Round half up: ``floor(h + 0.5)`` (D19)."""
    return math.floor(hives + 0.5)


def eval_index(coord_m: float) -> int:
    """Evaluation-grid index of a coordinate in metres: ``floor(coord / 200)``, clipped."""
    return min(EVAL_N - 1, max(0, math.floor(coord_m / EVAL_CELL_M)))


@dataclass(frozen=True)
class Apiary:
    """Active apiary: continuous position (m) and a whole number of hives (>= 1)."""

    x_m: float
    y_m: float
    hives: int

    @property
    def row(self) -> int:
        return eval_index(self.y_m)

    @property
    def col(self) -> int:
        return eval_index(self.x_m)


@dataclass(frozen=True)
class Evaluation:
    """Global metrics of a configuration (01-propuesta.md §7)."""

    honey_kg: float
    net_profit_mxn: float
    active_apiaries: int
    total_hives: int
    exposure: float  # sum(P * r) / M, 0 when M = 0
    access_distance_m: float  # mean road distance of the apiaries' cells, 0 when empty
    competition: float  # excess in cells shared by >= 2 apiaries / sum(T)
    overload: float  # total excess / sum(T)
    prohibited_apiaries: int  # apiaries standing in prohibited cells


@dataclass(frozen=True)
class ApiaryDetail:
    """Per-apiary figures for the results sheet (contract §6.4)."""

    apiary: Apiary
    honey_kg: float
    exposure: float
    road_distance_m: float
    shared_ratio: float  # share of the apiary's honey from cells with k_c >= 2


@dataclass(frozen=True)
class DetailedEvaluation:
    evaluation: Evaluation
    apiaries: tuple[ApiaryDetail, ...]
    intensity: np.ndarray  # T / K per evaluation cell (0 where K = 0), for the heat map


EMPTY_EVALUATION = Evaluation(
    honey_kg=0.0,
    net_profit_mxn=0.0,
    active_apiaries=0,
    total_hives=0,
    exposure=0.0,
    access_distance_m=0.0,
    competition=0.0,
    overload=0.0,
    prohibited_apiaries=0,
)


def evaluate(apiaries: list[Apiary] | tuple[Apiary, ...], layers: EvalLayers) -> Evaluation:
    """Global metrics of a configuration. Cheap enough to run inside the GA loop."""
    return _run(apiaries, layers, detailed=False).evaluation


def evaluate_detailed(
    apiaries: list[Apiary] | tuple[Apiary, ...], layers: EvalLayers
) -> DetailedEvaluation:
    """Global metrics plus per-apiary figures and the T/K intensity map."""
    return _run(apiaries, layers, detailed=True)


def _run(apiaries, layers: EvalLayers, detailed: bool) -> DetailedEvaluation:
    kernel = foraging_kernel()
    radius = kernel.shape[0] // 2
    n = EVAL_N

    # Window of every producing apiary, in map coordinates.
    cells = [(a.row, a.col) for a in apiaries]
    windows: list[tuple[int, int, int, int] | None] = []
    for apiary, (r, c) in zip(apiaries, cells, strict=True):
        if layers.denominator[r, c] <= 0 or apiary.hives <= 0:
            windows.append(None)
        else:
            windows.append(
                (
                    max(0, r - radius),
                    min(n, r + radius + 1),
                    max(0, c - radius),
                    min(n, c + radius + 1),
                )
            )

    # Work only inside the bounding box of all windows: T = 0 everywhere else.
    producing = [w for w in windows if w is not None]
    if producing:
        top = min(w[0] for w in producing)
        bottom = max(w[1] for w in producing)
        left = min(w[2] for w in producing)
        right = max(w[3] for w in producing)
    else:
        top = bottom = left = right = 0
    box = (slice(top, bottom), slice(left, right))
    capacity = layers.capacity[box]
    total_demand = np.zeros(capacity.shape)
    sharing = np.zeros(capacity.shape, dtype=np.int16)

    demands: list[np.ndarray | None] = []
    for apiary, (r, c), window in zip(apiaries, cells, windows, strict=True):
        if window is None:
            demands.append(None)
            continue
        r0, r1, c0, c1 = window
        scale = apiary.hives * Q_KG / layers.denominator[r, c]
        demand = (
            kernel[r0 - r + radius : r1 - r + radius, c0 - c + radius : c1 - c + radius] * scale
        )
        demand *= layers.potential[r0:r1, c0:c1]
        local = (slice(r0 - top, r1 - top), slice(c0 - left, c1 - left))
        total_demand[local] += demand
        sharing[local] += demand > 0
        demands.append(demand)

    # f = min(1, K / T), with f = 1 where T = 0.
    delivered = np.ones(capacity.shape)
    np.divide(capacity, total_demand, out=delivered, where=total_demand > 0)
    np.minimum(delivered, 1.0, out=delivered)
    delivered_risk = delivered * layers.risk[box]
    shared = sharing >= 2

    honey_by_apiary: list[float] = []
    risky_honey = 0.0
    details = []
    for apiary, window, demand in zip(apiaries, windows, demands, strict=True):
        if window is None:
            honey_by_apiary.append(0.0)
            if detailed:
                details.append(_detail(apiary, layers, 0.0, 0.0, 0.0))
            continue
        r0, r1, c0, c1 = window
        local = (slice(r0 - top, r1 - top), slice(c0 - left, c1 - left))
        # P_i = D_i * f, so honey_i = sum(D_i * f) and risky_i = sum(D_i * f * r).
        honey = float(np.vdot(demand, delivered[local]))
        apiary_risky = float(np.vdot(demand, delivered_risk[local]))
        honey_by_apiary.append(honey)
        risky_honey += apiary_risky
        if detailed:
            produced = demand * delivered[local]
            shared_honey = float(produced[shared[local]].sum())
            details.append(_detail(apiary, layers, honey, apiary_risky, shared_honey))

    honey_total = float(sum(honey_by_apiary))
    demand_total = float(total_demand.sum())
    excess = np.maximum(0.0, total_demand - capacity)
    active = len(apiaries)
    hives_total = int(sum(a.hives for a in apiaries))
    road = layers.road_dist_m
    prohibited = layers.prohibited

    evaluation = Evaluation(
        honey_kg=honey_total,
        net_profit_mxn=PRICE_MXN_KG * honey_total
        - COST_APIARY_MXN * active
        - COST_HIVE_MXN * hives_total,
        active_apiaries=active,
        total_hives=hives_total,
        exposure=risky_honey / honey_total if honey_total > 0 else 0.0,
        access_distance_m=(sum(float(road[r, c]) for r, c in cells) / active if active else 0.0),
        competition=(
            float(np.sum(excess, where=shared)) / demand_total if demand_total > 0 else 0.0
        ),
        overload=float(excess.sum()) / demand_total if demand_total > 0 else 0.0,
        prohibited_apiaries=sum(1 for r, c in cells if prohibited[r, c]),
    )

    intensity = np.zeros((n, n))
    if detailed:
        np.divide(total_demand, capacity, out=intensity[box], where=capacity > 0)
    return DetailedEvaluation(evaluation=evaluation, apiaries=tuple(details), intensity=intensity)


def _detail(
    apiary: Apiary, layers: EvalLayers, honey: float, risky: float, shared: float
) -> ApiaryDetail:
    return ApiaryDetail(
        apiary=apiary,
        honey_kg=honey,
        exposure=risky / honey if honey > 0 else 0.0,
        road_distance_m=float(layers.road_dist_m[apiary.row, apiary.col]),
        shared_ratio=shared / honey if honey > 0 else 0.0,
    )
