"""Evaluation grid and derived layers (docs/02-tecnico.md §5.3; D17).

Computed once per map on the 100 x 100 evaluation grid (200 m cells). Each evaluation
cell groups 2 x 2 fine cells. Nothing here is recomputed per fitness evaluation.
"""

from dataclasses import dataclass
from functools import cache, cached_property

import numpy as np
from scipy import ndimage, signal
from scipy.spatial import cKDTree

from hexplore_engine.config import (
    COST_HIVE_MXN,
    EVAL_CELL_M,
    EVAL_FACTOR,
    EVAL_N,
    FINE_CELL_M,
    FINE_N,
    K_MAX_KG_PER_EVAL_CELL,
    LAMBDA_M,
    PRICE_MXN_KG,
    Q_KG,
    R_M,
    RISK_BUFFER_M,
    RISK_BUFFER_VALUE,
    URBAN_SAFETY_M,
    ZONES,
)

_CODES = sorted(ZONES)
ZONE_POTENTIAL = np.array([ZONES[c][1] for c in _CODES])
ZONE_RISK = np.array([ZONES[c][2] for c in _CODES])
ZONE_PROHIBITED = np.array([ZONES[c][3] for c in _CODES])
_CODE = {key: code for code, (key, *_rest) in ZONES.items()}
INTENSIVA = _CODE["intensiva"]
URBANA = _CODE["urbana"]
CAMINO = _CODE["camino"]


@dataclass(frozen=True)
class EvalLayers:
    """Per-map layers on the evaluation grid (shape ``(EVAL_N, EVAL_N)``)."""

    potential: np.ndarray  # mean melliferous potential of the 2 x 2 fine cells
    risk: np.ndarray  # mean fine risk (1 intensive, 0.5 buffer, 0 otherwise)
    prohibited: np.ndarray  # bool: any fine cell prohibited or < 500 m from urban
    capacity: np.ndarray  # kg per season: potential * K_MAX
    road_dist_m: np.ndarray  # exact distance from the cell centre to the nearest road cell
    denominator: np.ndarray  # sum of w * p for an apiary in each cell
    b_ref: float  # potential profit of all the flowering (MXN); fallback of b_alc

    @property
    def kernel(self) -> np.ndarray:
        return foraging_kernel()

    @cached_property
    def b_alc(self) -> float:
        """Achievable profit of the map (MXN), the fitness normaliser (D22).

        Computed on first use (~0.3-0.6 s) and cached on this object. The import is local
        because the estimate needs the production model, which depends on this module.
        """
        from hexplore_engine.fitness import achievable_profit

        return achievable_profit(self)


@cache
def foraging_kernel() -> np.ndarray:
    """Square kernel ``w(d) = exp(-d / lambda)`` for ``d <= R`` (else 0), d between centres.

    The array is read-only because it is shared by every map.
    """
    radius = int(R_M // EVAL_CELL_M)  # 30 cells -> 61 x 61
    offsets = np.arange(-radius, radius + 1)
    distance_m = np.hypot(offsets[:, None], offsets[None, :]) * EVAL_CELL_M
    kernel = np.where(distance_m <= R_M, np.exp(-distance_m / LAMBDA_M), 0.0)
    kernel.setflags(write=False)
    return kernel


def build_layers(grid: np.ndarray) -> EvalLayers:
    """Compute every evaluation layer of §5.3 from the fine zone grid."""
    grid = np.asarray(grid)
    if grid.shape != (FINE_N, FINE_N):
        raise ValueError(f"grid must have shape {(FINE_N, FINE_N)}, got {grid.shape}")

    potential = block_mean(ZONE_POTENTIAL[grid])
    risk = block_mean(fine_risk(grid))
    prohibited = block_any(fine_prohibited(grid))
    capacity = potential * K_MAX_KG_PER_EVAL_CELL
    road_dist_m = road_distance_m(grid == CAMINO)
    denominator = np.clip(signal.fftconvolve(potential, foraging_kernel(), mode="same"), 0, None)
    b_ref = float(capacity.sum() * (PRICE_MXN_KG - COST_HIVE_MXN / Q_KG))
    return EvalLayers(
        potential=potential,
        risk=risk,
        prohibited=prohibited,
        capacity=capacity,
        road_dist_m=road_dist_m,
        denominator=denominator,
        b_ref=b_ref,
    )


# --- Building blocks (public for tests and later modules) -------------------------


def block_mean(fine: np.ndarray) -> np.ndarray:
    """Average of each 2 x 2 block of fine cells."""
    f = EVAL_FACTOR
    return fine.reshape(EVAL_N, f, EVAL_N, f).mean(axis=(1, 3))


def block_any(fine: np.ndarray) -> np.ndarray:
    """True where any fine cell of the 2 x 2 block is True."""
    f = EVAL_FACTOR
    return fine.reshape(EVAL_N, f, EVAL_N, f).any(axis=(1, 3))


def fine_risk(grid: np.ndarray) -> np.ndarray:
    """Fine-cell risk: zone risk (1 intensive), 0.5 within 1 km of intensive, else 0."""
    risk = ZONE_RISK[grid].astype(float)
    intensive = grid == INTENSIVA
    if intensive.any():
        buffer = distance_to_m(intensive) <= RISK_BUFFER_M
        risk = np.maximum(risk, np.where(buffer, RISK_BUFFER_VALUE, 0.0))
    return risk


def fine_prohibited(grid: np.ndarray) -> np.ndarray:
    """Fine cells where an apiary may not stand: prohibited zone or < 500 m from urban."""
    prohibited = ZONE_PROHIBITED[grid].copy()
    urban = grid == URBANA
    if urban.any():
        prohibited |= distance_to_m(urban) < URBAN_SAFETY_M
    return prohibited


def distance_to_m(mask: np.ndarray) -> np.ndarray:
    """Distance (m) from each fine cell centre to the nearest ``True`` fine cell centre."""
    return ndimage.distance_transform_edt(~mask) * FINE_CELL_M


def road_distance_m(road: np.ndarray) -> np.ndarray:
    """Exact distance from each evaluation cell centre to the nearest fine road centre (D17)."""
    centres = (np.arange(EVAL_N) + 0.5) * EVAL_CELL_M
    eval_y, eval_x = np.meshgrid(centres, centres, indexing="ij")
    if not road.any():
        return np.full((EVAL_N, EVAL_N), np.inf)
    road_rows, road_cols = np.nonzero(road)
    road_points = np.column_stack(
        [(road_rows + 0.5) * FINE_CELL_M, (road_cols + 0.5) * FINE_CELL_M]
    )
    distance, _ = cKDTree(road_points).query(np.column_stack([eval_y.ravel(), eval_x.ravel()]))
    return distance.reshape(EVAL_N, EVAL_N)
