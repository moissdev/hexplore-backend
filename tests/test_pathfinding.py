"""A* with 8 neighbours (docs/02-tecnico.md §5.2 step 4, §8.1; D15)."""

import heapq
import math

import numpy as np
import pytest

from hexplore_engine.pathfinding import (
    NEIGHBOR_STEPS,
    astar,
    octile_distance,
    path_cost,
)

WATER_COST = 20.0  # documented water cost (§5.2 step 4)


def dijkstra_cost(cost: np.ndarray, start: tuple[int, int], goal: tuple[int, int]) -> float:
    """Independent reference: plain Dijkstra with the same step rules."""
    rows, cols = cost.shape
    best = {start: 0.0}
    heap = [(0.0, start)]
    done = set()
    while heap:
        d, (r, c) = heapq.heappop(heap)
        if (r, c) in done:
            continue
        if (r, c) == goal:
            return d
        done.add((r, c))
        for dr, dc, step in NEIGHBOR_STEPS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and math.isfinite(cost[nr, nc]):
                nd = d + cost[nr, nc] * step
                if nd < best.get((nr, nc), math.inf):
                    best[(nr, nc)] = nd
                    heapq.heappush(heap, (nd, (nr, nc)))
    return math.inf


def assert_valid_path(path: list, start: tuple[int, int], goal: tuple[int, int]) -> None:
    assert path[0] == start
    assert path[-1] == goal
    for (r0, c0), (r1, c1) in zip(path, path[1:], strict=False):
        assert max(abs(r1 - r0), abs(c1 - c0)) == 1
    assert len(set(path)) == len(path)


def test_straight_line_on_uniform_grid() -> None:
    cost = np.ones((10, 10))
    path = astar(cost, (0, 0), (0, 9))
    assert path == [(0, c) for c in range(10)]
    assert path_cost(cost, path) == pytest.approx(9.0)


def test_diagonal_on_uniform_grid() -> None:
    cost = np.ones((10, 10))
    path = astar(cost, (0, 0), (5, 5))
    assert path == [(i, i) for i in range(6)]
    assert path_cost(cost, path) == pytest.approx(5 * math.sqrt(2))


def test_start_equals_goal() -> None:
    assert astar(np.ones((3, 3)), (1, 1), (1, 1)) == [(1, 1)]


def test_avoids_water_when_there_is_an_alternative() -> None:
    cost = np.ones((7, 15))
    cost[0:6, 7] = WATER_COST  # water column with a gap in the last row
    path = astar(cost, (0, 0), (0, 14))
    assert path is not None
    assert_valid_path(path, (0, 0), (0, 14))
    assert all(cost[cell] == 1.0 for cell in path)


def test_crosses_water_when_there_is_no_alternative() -> None:
    cost = np.ones((7, 15))
    cost[:, 7] = WATER_COST
    path = astar(cost, (3, 0), (3, 14))
    assert path is not None
    assert sum(1 for cell in path if cost[cell] == WATER_COST) == 1


def test_prefers_cheap_road_cells() -> None:
    cost = np.ones((9, 20))
    cost[8, :] = 0.3  # existing road along the bottom edge
    path = astar(cost, (8, 0), (8, 19))
    assert path == [(8, c) for c in range(20)]


def test_unreachable_goal_returns_none() -> None:
    cost = np.ones((5, 5))
    cost[:, 2] = np.inf
    assert astar(cost, (0, 0), (4, 4)) is None


def test_impassable_goal_returns_none() -> None:
    cost = np.ones((5, 5))
    cost[4, 4] = np.inf
    assert astar(cost, (0, 0), (4, 4)) is None


@pytest.mark.parametrize("seed", range(25))
def test_matches_dijkstra_on_random_grids(seed: int) -> None:
    rng = np.random.default_rng(seed)
    cost = rng.uniform(0.3, 20.0, size=(15, 18))
    cost[rng.random(cost.shape) < 0.1] = np.inf
    start = (0, 0)
    goal = (14, 17)
    cost[start] = cost[goal] = 1.0
    path = astar(cost, start, goal)
    expected = dijkstra_cost(cost, start, goal)
    if math.isinf(expected):
        assert path is None
    else:
        assert path is not None
        assert_valid_path(path, start, goal)
        assert path_cost(cost, path) == pytest.approx(expected)


def test_is_deterministic() -> None:
    cost = np.random.default_rng(3).uniform(1.0, 2.0, size=(40, 40))
    assert astar(cost, (0, 0), (39, 39)) == astar(cost, (0, 0), (39, 39))


def test_octile_distance() -> None:
    assert octile_distance((0, 0), (0, 4)) == pytest.approx(4.0)
    assert octile_distance((0, 0), (3, 3)) == pytest.approx(3 * math.sqrt(2))
    assert octile_distance((2, 1), (5, 8)) == pytest.approx(4 + 3 * math.sqrt(2))


def test_path_cost_rejects_non_neighbour_steps() -> None:
    with pytest.raises(ValueError):
        path_cost(np.ones((3, 3)), [(0, 0), (2, 2)])


@pytest.mark.parametrize(
    ("cost", "start", "goal"),
    [
        (np.ones(5), (0, 0), (0, 1)),
        (np.ones((3, 3)), (0, 0), (3, 0)),
        (np.ones((3, 3)), (-1, 0), (0, 0)),
        (np.array([[1.0, 0.0], [1.0, 1.0]]), (0, 0), (1, 1)),
        (np.array([[1.0, -2.0], [1.0, 1.0]]), (0, 0), (1, 1)),
        (np.array([[1.0, np.nan], [1.0, 1.0]]), (0, 0), (1, 1)),
    ],
)
def test_rejects_invalid_input(cost: np.ndarray, start: tuple, goal: tuple) -> None:
    with pytest.raises(ValueError):
        astar(cost, start, goal)
