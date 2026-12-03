"""A* over a cost grid (docs/02-tecnico.md §5.2 step 4; D15).

Own implementation adapted from *Astarito* (A* with W = 1). The grid uses 8-neighbour
moves: stepping into a cell costs ``cost[cell] * step_length`` with step length 1
(orthogonal) or sqrt(2) (diagonal). Cells with cost ``inf`` are impassable.

The heuristic is the octile distance times the smallest finite cost of the grid. Every
step costs at least that much per unit of length, so the heuristic is admissible and
consistent and the returned path has minimum cost.
"""

import heapq
import math

import numpy as np

Cell = tuple[int, int]

SQRT2 = math.sqrt(2.0)
# (row offset, column offset, step length): orthogonal first, then diagonal.
NEIGHBOR_STEPS: tuple[tuple[int, int, float], ...] = (
    (-1, 0, 1.0),
    (1, 0, 1.0),
    (0, -1, 1.0),
    (0, 1, 1.0),
    (-1, -1, SQRT2),
    (-1, 1, SQRT2),
    (1, -1, SQRT2),
    (1, 1, SQRT2),
)


def _validate_cost(cost: np.ndarray) -> np.ndarray:
    grid = np.asarray(cost, dtype=float)
    if grid.ndim != 2 or grid.size == 0:
        raise ValueError(f"cost must be a non-empty 2-D array, got shape {grid.shape}")
    if np.isnan(grid).any():
        raise ValueError("cost must not contain NaN")
    if (grid <= 0).any():
        raise ValueError("cost must be strictly positive (use inf for impassable cells)")
    return grid


def _validate_cell(cell: Cell, shape: tuple[int, int], name: str) -> Cell:
    row, col = (int(v) for v in cell)
    if not (0 <= row < shape[0] and 0 <= col < shape[1]):
        raise ValueError(f"{name} {cell} is outside the grid {shape}")
    return row, col


def octile_distance(a: Cell, b: Cell) -> float:
    """Length of the shortest 8-neighbour path between two cells on an empty grid."""
    dr = abs(a[0] - b[0])
    dc = abs(a[1] - b[1])
    return max(dr, dc) + (SQRT2 - 1.0) * min(dr, dc)


def path_cost(cost: np.ndarray, path: list[Cell]) -> float:
    """Cost of a path: sum of ``cost[next] * step_length`` over its steps."""
    grid = np.asarray(cost, dtype=float)
    total = 0.0
    for (r0, c0), (r1, c1) in zip(path, path[1:], strict=False):
        dr, dc = abs(r1 - r0), abs(c1 - c0)
        if max(dr, dc) != 1:
            raise ValueError(f"cells {(r0, c0)} and {(r1, c1)} are not neighbours")
        total += float(grid[r1, c1]) * (SQRT2 if dr and dc else 1.0)
    return total


def astar(cost: np.ndarray, start: Cell, goal: Cell) -> list[Cell] | None:
    """Minimum-cost 8-neighbour path from ``start`` to ``goal`` (both included).

    Returns ``None`` when the goal cannot be reached. Ties are broken deterministically,
    so the same input always yields the same path.
    """
    grid = _validate_cost(cost)
    rows, cols = grid.shape
    start = _validate_cell(start, (rows, cols), "start")
    goal = _validate_cell(goal, (rows, cols), "goal")
    if start == goal:
        return [start]
    if not math.isfinite(grid[goal]):
        return None

    finite = grid[np.isfinite(grid)]
    min_cost = float(finite.min())

    # Flat Python lists are much faster than NumPy element access inside the loop.
    cost_flat: list[float] = grid.ravel().tolist()
    n_cells = rows * cols
    g_score = [math.inf] * n_cells
    parent = [-1] * n_cells
    closed = bytearray(n_cells)

    goal_row, goal_col = goal
    goal_idx = goal_row * cols + goal_col
    start_idx = start[0] * cols + start[1]
    diag_bonus = SQRT2 - 1.0

    def heuristic(row: int, col: int) -> float:
        dr = abs(row - goal_row)
        dc = abs(col - goal_col)
        if dr > dc:
            return (dr + diag_bonus * dc) * min_cost
        return (dc + diag_bonus * dr) * min_cost

    # Neighbour steps as flat-index offsets; bounds are checked per row/column below.
    steps = [(dr, dc, dr * cols + dc, length) for dr, dc, length in NEIGHBOR_STEPS]
    inf = math.inf
    push = heapq.heappush
    pop = heapq.heappop

    g_score[start_idx] = 0.0
    h0 = heuristic(*start)
    # Entries: (f, h, insertion counter, cell index). Lower h first favours cells closer
    # to the goal on equal f; the counter makes the order fully deterministic.
    open_heap: list[tuple[float, float, int, int]] = [(h0, h0, 0, start_idx)]
    counter = 1

    while open_heap:
        idx = pop(open_heap)[3]
        if closed[idx]:
            continue
        if idx == goal_idx:
            break
        closed[idx] = 1
        row, col = divmod(idx, cols)
        g_here = g_score[idx]
        for dr, dc, offset, length in steps:
            nr = row + dr
            nc = col + dc
            if nr < 0 or nr >= rows or nc < 0 or nc >= cols:
                continue
            n_idx = idx + offset
            if closed[n_idx]:
                continue
            step_cost = cost_flat[n_idx]
            if step_cost == inf:
                continue
            tentative = g_here + step_cost * length
            if tentative < g_score[n_idx]:
                g_score[n_idx] = tentative
                parent[n_idx] = idx
                # Octile heuristic, inlined for speed (same as heuristic()).
                hr = nr - goal_row if nr > goal_row else goal_row - nr
                hc = nc - goal_col if nc > goal_col else goal_col - nc
                if hr > hc:
                    h = (hr + diag_bonus * hc) * min_cost
                else:
                    h = (hc + diag_bonus * hr) * min_cost
                push(open_heap, (tentative + h, h, counter, n_idx))
                counter += 1
    else:
        return None

    path: list[Cell] = []
    idx = goal_idx
    while idx != -1:
        path.append(divmod(idx, cols))
        idx = parent[idx]
    path.reverse()
    return path
