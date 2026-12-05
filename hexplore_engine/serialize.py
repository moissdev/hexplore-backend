"""Conversion of engine results into dicts that follow the API contract (§6).

Grids use ``{"width", "height", "encoding": "base64-uint8-rowmajor", "data"}``:
row 0 is north and the index is ``row * width + column``.
"""

import base64

import numpy as np

from hexplore_engine import config as c
from hexplore_engine.config import (
    ENGINE_VERSION,
    EVAL_CELL_M,
    FINE_CELL_M,
    HEATMAP_SCALE_MAX,
    ZONES,
)
from hexplore_engine.ga import GAResult, Individual
from hexplore_engine.layers import EvalLayers
from hexplore_engine.mapgen import MapResult
from hexplore_engine.model import ApiaryDetail, evaluate_detailed

GRID_ENCODING = "base64-uint8-rowmajor"


def encode_grid(values: np.ndarray) -> dict:
    """Encode a 2-D uint8 array as a contract grid (without ``cell_m``)."""
    array = np.asarray(values)
    if array.ndim != 2 or array.dtype != np.uint8:
        raise ValueError(f"expected a 2-D uint8 array, got {array.dtype} {array.shape}")
    height, width = array.shape
    data = base64.b64encode(np.ascontiguousarray(array).tobytes()).decode("ascii")
    return {"width": width, "height": height, "encoding": GRID_ENCODING, "data": data}


def decode_grid(payload: dict) -> np.ndarray:
    """Inverse of :func:`encode_grid` (used by tests and tools)."""
    if payload["encoding"] != GRID_ENCODING:
        raise ValueError(f"unsupported encoding {payload['encoding']!r}")
    raw = np.frombuffer(base64.b64decode(payload["data"]), dtype=np.uint8)
    return raw.reshape(payload["height"], payload["width"])


def map_to_dict(result: MapResult) -> dict:
    """Body of ``GET /api/map`` (§6.3)."""
    grid = encode_grid(result.grid)
    return {
        "seed": result.seed,
        "engine_version": ENGINE_VERSION,
        "grid": {
            "width": grid["width"],
            "height": grid["height"],
            "cell_m": FINE_CELL_M,
            "encoding": grid["encoding"],
            "data": grid["data"],
        },
        "zones": [{"code": code, "key": ZONES[code][0]} for code in sorted(ZONES)],
        "towns": [{"x_m": town.x_m, "y_m": town.y_m} for town in result.towns],
        "stats": {"proportions": dict(result.proportions), "attempts": result.attempts},
    }


# --- Precision (D23) ------------------------------------------------------------------


def r4(value: float) -> float:
    """Fitness, violation, fractions and history: 4 decimals."""
    return round(float(value), 4)


def r1(value: float) -> float:
    """Metres, kilograms and pesos: 1 decimal."""
    return round(float(value), 1)


# --- GET /api/parameters (§6.2) --------------------------------------------------------


def parameters_to_dict() -> dict:
    hectares_per_eval_cell = EVAL_CELL_M * EVAL_CELL_M / 10_000
    return {
        "engine_version": ENGINE_VERSION,
        "visible": {
            "price_mxn_kg": c.PRICE_MXN_KG,
            "cost_hive_mxn": c.COST_HIVE_MXN,
            "cost_apiary_mxn": c.COST_APIARY_MXN,
            "q_kg": c.Q_KG,
            "k_max_kg_ha": round(c.K_MAX_KG_PER_EVAL_CELL / hectares_per_eval_cell, 6),
            "lambda_km": c.LAMBDA_M / 1_000,
            "r_km": c.R_M / 1_000,
        },
        "internal": {
            "map_size_m": c.MAP_SIZE_M,
            "fine_cell_m": c.FINE_CELL_M,
            "eval_cell_m": c.EVAL_CELL_M,
            "s_max": c.S_MAX,
            "urban_safety_m": c.URBAN_SAFETY_M,
            "risk_buffer_m": c.RISK_BUFFER_M,
            "weights": {
                "profit": c.W_PROFIT,
                "exposure": c.W_EXPOSURE,
                "access": c.W_ACCESS,
                "competition": c.W_COMPETITION,
            },
            "n_max": c.N_MAX,
            "c_max": c.C_MAX,
            "pop_size": c.POP_SIZE,
            "max_generations": c.MAX_GENERATIONS,
            "patience": c.PATIENCE,
        },
    }


# --- GET /api/run (§6.4) ---------------------------------------------------------------


def quantize_heatmap(intensity: np.ndarray) -> np.ndarray:
    """T/K mapped to 0-255 over [0, HEATMAP_SCALE_MAX]; larger values saturate (D23)."""
    scaled = np.clip(intensity, 0.0, HEATMAP_SCALE_MAX) / HEATMAP_SCALE_MAX * 255.0
    return np.floor(scaled + 0.5).astype(np.uint8)


def _ordered_details(details: tuple[ApiaryDetail, ...]) -> list[ApiaryDetail]:
    """IDs order: hives desc, then honey desc, then position (D23)."""
    return sorted(details, key=lambda d: (-d.apiary.hives, -d.honey_kg, d.apiary.x_m, d.apiary.y_m))


def _solution(rank: int, individual: Individual, layers: EvalLayers) -> dict:
    detailed = evaluate_detailed(list(individual.apiaries), layers)
    e = detailed.evaluation
    score = individual.score
    heatmap = encode_grid(quantize_heatmap(detailed.intensity))
    heatmap["scale_max"] = HEATMAP_SCALE_MAX
    return {
        "rank": rank,
        "feasible": score.feasible,
        "fitness": r4(score.fitness),
        "violation": r4(score.violation),
        "metrics": {
            "net_profit_mxn": r1(e.net_profit_mxn),
            "honey_kg": r1(e.honey_kg),
            "active_apiaries": e.active_apiaries,
            "total_hives": e.total_hives,
            "exposure": r4(e.exposure),
            "access_distance_m": r1(e.access_distance_m),
            "competition": r4(e.competition),
            "overload": r4(e.overload),
        },
        "apiaries": [
            {
                "id": f"A{index}",
                "x_m": r1(d.apiary.x_m),
                "y_m": r1(d.apiary.y_m),
                "eval_cell": {"row": d.apiary.row, "col": d.apiary.col},
                "hives": d.apiary.hives,
                "honey_kg": r1(d.honey_kg),
                "exposure": r4(d.exposure),
                "road_distance_m": r1(d.road_distance_m),
                "shared_ratio": r4(d.shared_ratio),
            }
            for index, d in enumerate(_ordered_details(detailed.apiaries), start=1)
        ],
        "heatmap": heatmap,
    }


def run_to_dict(result: GAResult, layers: EvalLayers, elapsed_ms: int) -> dict:
    """Body of ``GET /api/run``; ``elapsed_ms`` covers the whole engine work (D23)."""
    h = result.history
    return {
        "seed": result.seed,
        "engine_version": ENGINE_VERSION,
        "summary": {
            "generations_run": result.generations_run,
            "stop_reason": result.stop_reason,
            "elapsed_ms": int(elapsed_ms),
            "evaluations": result.evaluations,
        },
        "history": {
            "generation": list(h.generation),
            "best": [r4(v) for v in h.best],
            "mean": [r4(v) for v in h.mean],
            "worst": [r4(v) for v in h.worst],
            "feasible_ratio": [r4(v) for v in h.feasible_ratio],
            "best_changes": [
                {
                    "generation": generation,
                    "apiaries": [
                        {"x_m": r1(a.x_m), "y_m": r1(a.y_m), "hives": a.hives} for a in apiaries
                    ],
                }
                for generation, apiaries in h.best_changes
            ],
        },
        "top": [
            _solution(rank, individual, layers)
            for rank, individual in enumerate(result.top, start=1)
        ],
    }
