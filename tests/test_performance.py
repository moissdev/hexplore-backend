"""Performance checks (marked slow; run with `pytest -m slow`).

Budgets come from docs/02-tecnico.md §7. The map generator must finish in < 1 s
(limit 3 s) and runs about five A* searches per map, so a single search on a realistic
200 x 200 grid has to stay well below that.
"""

import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import app
from hexplore_engine.config import FINE_CELL_M, FINE_N, N_MAX
from hexplore_engine.fitness import decode, score_chromosome
from hexplore_engine.layers import build_layers
from hexplore_engine.mapgen import generate_map
from hexplore_engine.noise import fractal_noise
from hexplore_engine.pathfinding import astar

pytestmark = pytest.mark.slow

ASTAR_SEARCH_LIMIT_S = 0.5  # generous per-search ceiling; typical local value is ~0.1 s
NOISE_FIELD_LIMIT_S = 0.1  # typical local value is ~0.01 s
MAP_GENERATION_TARGET_S = 1.0  # §7: GET /api/map generation target (limit 3 s)
EVALUATION_LIMIT_S = 0.001  # per fitness evaluation, 8 apiaries; §5.4 reference ~0.16 ms


def realistic_cost_grid(seed: int) -> np.ndarray:
    """Slope-based cost with 3 % water, similar to what the map generator will build."""
    elevation = fractal_noise((FINE_N, FINE_N), FINE_CELL_M, 5_000.0, np.random.default_rng(seed))
    grad_y, grad_x = np.gradient(elevation)
    slope = np.hypot(grad_y, grad_x)
    cost = 1.0 + 4.0 * slope / slope.max()
    cost[elevation <= np.quantile(elevation, 0.03)] = 20.0
    return cost


def best_time(func, repeats: int = 3) -> float:
    times = []
    for _ in range(repeats):
        start = time.perf_counter()
        func()
        times.append(time.perf_counter() - start)
    return min(times)


def test_noise_field_is_fast() -> None:
    elapsed = best_time(
        lambda: fractal_noise((FINE_N, FINE_N), FINE_CELL_M, 5_000.0, np.random.default_rng(0))
    )
    assert elapsed < NOISE_FIELD_LIMIT_S


@pytest.mark.parametrize("seed", range(3))
def test_astar_search_is_fast_with_existing_roads(seed: int) -> None:
    cost = realistic_cost_grid(seed)
    first = astar(cost, (40, 30), (160, 170))
    assert first is not None
    for cell in first:
        cost[cell] = 0.3  # cheap existing road weakens the heuristic: worst realistic case
    elapsed = best_time(lambda: astar(cost, (30, 160), (170, 40)))
    assert elapsed < ASTAR_SEARCH_LIMIT_S


@pytest.mark.parametrize("seed", [4821, 1001, 1002])
def test_map_generation_meets_target(seed: int) -> None:
    elapsed = best_time(lambda: generate_map(seed), repeats=2)
    assert elapsed < MAP_GENERATION_TARGET_S


@pytest.mark.parametrize("seed", [4821, 1001])
def test_map_endpoint_meets_target(seed: int) -> None:
    client = TestClient(app)
    elapsed = best_time(lambda: client.get("/api/map", params={"seed": seed}), repeats=2)
    assert elapsed < MAP_GENERATION_TARGET_S


def test_map_plus_layers_meets_target() -> None:
    # /api/run needs the map, its layers and B_alc (D22); keep them within the map target.
    elapsed = best_time(lambda: build_layers(generate_map(4821).grid).b_alc, repeats=2)
    assert elapsed < MAP_GENERATION_TARGET_S


def test_fitness_evaluation_is_fast() -> None:
    layers = build_layers(generate_map(4821).grid)
    rng = np.random.default_rng(0)
    chromosomes = [
        np.column_stack(
            [
                rng.uniform(0, 20_000, N_MAX),
                rng.uniform(0, 20_000, N_MAX),
                np.r_[rng.uniform(10, 40, 8), rng.uniform(0, 0.49, N_MAX - 8)],
            ]
        ).ravel()
        for _ in range(300)
    ]
    assert all(len(decode(c)) == 8 for c in chromosomes)

    def run() -> None:
        for chromosome in chromosomes:
            score_chromosome(chromosome, layers)

    assert best_time(run) / len(chromosomes) < EVALUATION_LIMIT_S
