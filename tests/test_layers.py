"""Evaluation layers (docs/02-tecnico.md §5.3, §8.1; D17)."""

import math

import numpy as np
import pytest

from hexplore_engine.config import (
    COST_HIVE_MXN,
    EVAL_CELL_M,
    EVAL_N,
    FINE_CELL_M,
    FINE_N,
    K_MAX_KG_PER_EVAL_CELL,
    LAMBDA_M,
    PRICE_MXN_KG,
    Q_KG,
    R_M,
)
from hexplore_engine.layers import (
    block_any,
    block_mean,
    build_layers,
    fine_prohibited,
    fine_risk,
    foraging_kernel,
    road_distance_m,
)
from hexplore_engine.mapgen import (
    AGUA,
    CAMINO,
    INTENSIVA,
    MATORRAL,
    PASTIZAL,
    SELVA,
    URBANA,
    generate_map,
)


def selva_grid() -> np.ndarray:
    return np.full((FINE_N, FINE_N), SELVA, dtype=np.uint8)


@pytest.fixture(scope="module")
def real_map() -> np.ndarray:
    return generate_map(4821).grid


# --- Kernel -----------------------------------------------------------------------


def test_kernel_shape_and_centre() -> None:
    kernel = foraging_kernel()
    radius = int(R_M // EVAL_CELL_M)
    assert kernel.shape == (2 * radius + 1, 2 * radius + 1) == (61, 61)
    assert kernel[radius, radius] == 1.0  # w(0) = 1


def test_kernel_values_and_cutoff() -> None:
    kernel = foraging_kernel()
    c = 30
    assert kernel[c, c + 10] == pytest.approx(math.exp(-10 * EVAL_CELL_M / LAMBDA_M))
    assert kernel[c, c + 30] == pytest.approx(math.exp(-R_M / LAMBDA_M))  # d = R: included
    assert kernel[c + 1, c + 30] == 0.0  # just beyond R
    assert kernel[0, 0] == 0.0  # corner, d ~ 8.5 km
    np.testing.assert_array_equal(kernel, kernel.T)
    np.testing.assert_array_equal(kernel, kernel[::-1, ::-1])


def test_kernel_is_shared_and_read_only() -> None:
    assert foraging_kernel() is foraging_kernel()
    with pytest.raises(ValueError):
        foraging_kernel()[0, 0] = 1.0


# --- 2 x 2 aggregation ------------------------------------------------------------


def test_block_mean_and_any() -> None:
    fine = np.zeros((FINE_N, FINE_N))
    fine[0, 0], fine[0, 1], fine[1, 0], fine[1, 1] = 1.0, 0.2, 0.0, 0.6
    assert block_mean(fine)[0, 0] == pytest.approx(0.45)
    assert block_mean(fine).shape == (EVAL_N, EVAL_N)
    mask = np.zeros((FINE_N, FINE_N), dtype=bool)
    mask[3, 2] = True
    assert block_any(mask)[1, 1]
    assert block_any(mask).sum() == 1


def test_potential_averages_zone_potentials() -> None:
    grid = selva_grid()
    grid[0, 1], grid[1, 0], grid[1, 1] = PASTIZAL, AGUA, MATORRAL
    layers = build_layers(grid)
    assert layers.potential[0, 0] == pytest.approx((1.0 + 0.2 + 0.0 + 0.6) / 4)
    assert layers.potential[0, 1] == pytest.approx(1.0)


# --- Risk -------------------------------------------------------------------------


def test_fine_risk_values() -> None:
    grid = selva_grid()
    grid[100, 100] = INTENSIVA
    risk = fine_risk(grid)
    assert risk[100, 100] == 1.0
    assert risk[100, 110] == 0.5  # exactly 1 000 m: inside the buffer
    assert risk[100, 111] == 0.0  # 1 100 m
    assert risk[0, 0] == 0.0


def test_risk_layer_is_the_block_mean() -> None:
    grid = selva_grid()
    grid[100, 100] = INTENSIVA
    layers = build_layers(grid)
    assert layers.risk[50, 50] == pytest.approx((1.0 + 3 * 0.5) / 4)
    assert layers.risk[0, 0] == 0.0


def test_no_intensive_means_no_risk() -> None:
    assert build_layers(selva_grid()).risk.max() == 0.0


# --- Prohibited -------------------------------------------------------------------


def test_fine_prohibited_zones_and_urban_safety_distance() -> None:
    grid = selva_grid()
    grid[100, 100] = URBANA
    grid[0, 0] = AGUA
    grid[199, 199] = CAMINO
    prohibited = fine_prohibited(grid)
    assert prohibited[0, 0] and prohibited[199, 199] and prohibited[100, 100]
    assert prohibited[100, 104]  # 400 m from urban
    assert not prohibited[100, 105]  # exactly 500 m: allowed (< 500 m is prohibited)
    assert not prohibited[50, 50]


def test_prohibited_layer_marks_cell_if_any_fine_cell_is_prohibited() -> None:
    grid = selva_grid()
    grid[100, 100] = URBANA
    layers = build_layers(grid)
    assert layers.prohibited[50, 52]  # fine cols 104-105: col 104 is 400 m away
    assert not layers.prohibited[50, 53]  # fine cols 106-107: >= 600 m
    assert layers.prohibited.dtype == bool


# --- Roads ------------------------------------------------------------------------


def test_road_distance_is_exact_between_centres() -> None:
    road = np.zeros((FINE_N, FINE_N), dtype=bool)
    road[0, 0] = True
    distance = road_distance_m(road)
    # Eval cell (0, 0) centre is (100, 100) m; fine cell (0, 0) centre is (50, 50) m.
    assert distance[0, 0] == pytest.approx(math.hypot(50, 50))
    assert distance[0, 5] == pytest.approx(math.hypot(50, 5 * EVAL_CELL_M + 100 - 50))


def test_road_distance_without_roads_is_infinite() -> None:
    assert np.isinf(road_distance_m(np.zeros((FINE_N, FINE_N), dtype=bool))).all()


def test_road_distance_on_real_map(real_map: np.ndarray) -> None:
    layers = build_layers(real_map)
    road_rows, road_cols = np.nonzero(real_map == CAMINO)
    r, c = 37, 61
    centre = ((r + 0.5) * EVAL_CELL_M, (c + 0.5) * EVAL_CELL_M)
    brute = np.min(
        np.hypot(
            (road_rows + 0.5) * FINE_CELL_M - centre[0], (road_cols + 0.5) * FINE_CELL_M - centre[1]
        )
    )
    assert layers.road_dist_m[r, c] == pytest.approx(brute)


# --- Capacity, denominator and B_ref ------------------------------------------------


def test_capacity_and_b_ref(real_map: np.ndarray) -> None:
    layers = build_layers(real_map)
    np.testing.assert_allclose(layers.capacity, layers.potential * K_MAX_KG_PER_EVAL_CELL)
    expected = layers.capacity.sum() * (PRICE_MXN_KG - COST_HIVE_MXN / Q_KG)
    assert layers.b_ref == pytest.approx(expected)
    # All-selva map: 10 000 cells * 0.6 kg * (50 - 850/30) MXN/kg.
    assert build_layers(selva_grid()).b_ref == pytest.approx(10_000 * 0.6 * (50 - 850 / 30))


@pytest.mark.parametrize("cell", [(0, 0), (0, 99), (50, 50), (12, 87), (99, 30)])
def test_denominator_matches_direct_sum(real_map: np.ndarray, cell: tuple[int, int]) -> None:
    layers = build_layers(real_map)
    kernel = foraging_kernel()
    radius = kernel.shape[0] // 2
    padded = np.pad(layers.potential, radius)  # zero padding: no foraging off the map
    r, c = cell
    window = padded[r : r + 2 * radius + 1, c : c + 2 * radius + 1]
    assert layers.denominator[r, c] == pytest.approx(float((window * kernel).sum()), rel=1e-9)


def test_denominator_is_never_negative(real_map: np.ndarray) -> None:
    assert build_layers(real_map).denominator.min() >= 0.0


# --- Whole object -------------------------------------------------------------------


def test_layer_shapes_and_determinism(real_map: np.ndarray) -> None:
    a = build_layers(real_map)
    b = build_layers(real_map.copy())
    for name in ("potential", "risk", "prohibited", "capacity", "road_dist_m", "denominator"):
        layer = getattr(a, name)
        assert layer.shape == (EVAL_N, EVAL_N), name
        np.testing.assert_array_equal(layer, getattr(b, name))
    assert a.kernel is foraging_kernel()
    assert 0.0 <= a.potential.min() and a.potential.max() <= 1.0
    assert 0.0 <= a.risk.min() and a.risk.max() <= 1.0


def test_rejects_wrong_shape() -> None:
    with pytest.raises(ValueError):
        build_layers(np.zeros((100, 100), dtype=np.uint8))
