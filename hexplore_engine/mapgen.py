"""Fine map generator (docs/02-tecnico.md §5.2; D3, D15, D16).

Builds a 200 x 200 grid of zone codes from a seed. Proportions are fixed by quantiles,
never by absolute thresholds. Every attempt uses its own random stream
(``map_rng(seed, attempt)``); an attempt that fails validation is retried with the next
one, up to ``MAX_MAP_ATTEMPTS``.

Row 0 is north; ``x`` grows to the east (columns) and ``y`` to the south (rows).
"""

from dataclasses import dataclass

import numpy as np
from scipy import ndimage

from hexplore_engine.config import (
    EDGE_ROADS_RANGE,
    FINE_CELL_M,
    FINE_N,
    INTENSIVE_GROUP_RADIUS_M,
    MAX_MAP_ATTEMPTS,
    N_TOWNS,
    NOISE_SCALE_RANGE_M,
    PARCEL_ROAD_DECAY_M,
    PARCEL_SIDE_RANGE,
    RIVER_SOURCE_QUANTILE,
    ROAD_EXISTING_COST,
    ROAD_SLOPE_WEIGHT,
    ROAD_WATER_COST,
    SELVA_FAR_FROM_ROAD_M,
    SELVA_NEAR_INTENSIVE_M,
    TARGETS,
    TOWN_ELEVATION_QUANTILES,
    TOWN_MIN_SEPARATION_M,
    TOWN_RADIUS_RANGE_M,
    URBAN_NOISE_AMPLITUDE,
    VALID_RANGES,
    VEG_SPLIT,
    ZONES,
)
from hexplore_engine.noise import fractal_noise
from hexplore_engine.pathfinding import astar
from hexplore_engine.rng import map_rng, validate_seed

CODE = {key: code for code, (key, *_rest) in ZONES.items()}
SELVA = CODE["selva"]
MATORRAL = CODE["matorral"]
CULTIVO_BAJO = CODE["cultivo_bajo"]
INTENSIVA = CODE["intensiva"]
PASTIZAL = CODE["pastizal"]
URBANA = CODE["urbana"]
AGUA = CODE["agua"]
CAMINO = CODE["camino"]
VEGETATION = (SELVA, MATORRAL, PASTIZAL)

FREE = -1  # unassigned cell while the map is being built
EIGHT_CONNECTED = np.ones((3, 3), dtype=bool)


class MapGenerationError(RuntimeError):
    """No attempt produced a valid map within ``MAX_MAP_ATTEMPTS``."""


@dataclass(frozen=True)
class Town:
    row: int
    col: int

    @property
    def x_m(self) -> float:
        return (self.col + 0.5) * FINE_CELL_M

    @property
    def y_m(self) -> float:
        return (self.row + 0.5) * FINE_CELL_M


@dataclass(frozen=True)
class MapResult:
    seed: int
    grid: np.ndarray  # uint8, (FINE_N, FINE_N), zone codes
    towns: tuple[Town, ...]
    proportions: dict[str, float]  # one key per zone (contract §6.3)
    attempts: int  # attempts used, >= 1


@dataclass
class _Parcel:
    center_row: float
    center_col: float
    cells: tuple[np.ndarray, np.ndarray]


# --- Public API ---------------------------------------------------------------


def generate_map(seed: int) -> MapResult:
    """Generate the map of ``seed``; raise ``MapGenerationError`` after the last attempt."""
    seed = validate_seed(seed)
    failures: list[str] = []
    for attempt in range(MAX_MAP_ATTEMPTS):
        built = _build_attempt(map_rng(seed, attempt))
        if built is None:
            failures.append(f"attempt {attempt}: could not place towns")
            continue
        grid, towns = built
        problems = validate_map(grid, towns)
        if not problems:
            return MapResult(
                seed=seed,
                grid=grid,
                towns=tuple(towns),
                proportions=zone_proportions(grid),
                attempts=attempt + 1,
            )
        failures.append(f"attempt {attempt}: {'; '.join(problems)}")
    raise MapGenerationError(
        f"seed {seed}: no valid map after {MAX_MAP_ATTEMPTS} attempts ({failures[-1]})"
    )


def zone_proportions(grid: np.ndarray) -> dict[str, float]:
    """Fraction of the map covered by each zone, keyed by zone key."""
    counts = np.bincount(grid.ravel(), minlength=len(ZONES))
    return {key: float(counts[code]) / grid.size for code, (key, *_rest) in ZONES.items()}


def validate_map(grid: np.ndarray, towns: list[Town] | tuple[Town, ...]) -> list[str]:
    """Return the list of failed checks of §5.2 step 8 (empty when the map is valid)."""
    problems: list[str] = []

    network = (grid == CAMINO) | (grid == URBANA)
    labels, _ = ndimage.label(network, structure=EIGHT_CONNECTED)
    town_labels = {int(labels[t.row, t.col]) for t in towns}
    if 0 in town_labels or len(town_labels) != 1:
        problems.append("towns are not connected by roads")

    proportions = zone_proportions(grid)
    crops = proportions["cultivo_bajo"] + proportions["intensiva"]
    measured = {
        "selva": proportions["selva"],
        "matorral": proportions["matorral"],
        "pastizal": proportions["pastizal"],
        "cultivos": crops,
        "agua": proportions["agua"],
        "urbana": proportions["urbana"],
        "intensiva_de_cultivos": proportions["intensiva"] / crops if crops > 0 else 0.0,
    }
    for name, (low, high) in VALID_RANGES.items():
        if not low <= measured[name] <= high:
            problems.append(f"{name}={measured[name]:.3f} outside [{low}, {high}]")

    selva = grid == SELVA
    intensive = grid == INTENSIVA
    if (
        not intensive.any()
        or not (selva & (_distance_m(intensive) <= SELVA_NEAR_INTENSIVE_M)).any()
    ):
        problems.append("no selva within 2 km of intensive agriculture")
    roads = grid == CAMINO
    if roads.any() and not (selva & (_distance_m(roads) >= SELVA_FAR_FROM_ROAD_M)).any():
        problems.append("no selva at least 3 km away from roads")
    return problems


# --- Attempt ------------------------------------------------------------------


def _build_attempt(rng: np.random.Generator) -> tuple[np.ndarray, list[Town]] | None:
    n = FINE_N
    shape = (n, n)

    # 1. Base fields.
    elevation = fractal_noise(shape, FINE_CELL_M, rng.uniform(*NOISE_SCALE_RANGE_M), rng)
    humidity = fractal_noise(shape, FINE_CELL_M, rng.uniform(*NOISE_SCALE_RANGE_M), rng)

    zones = np.full(shape, FREE, dtype=np.int8)

    # 2. Water: lowest cells (lakes) plus one river.
    lakes = _lowest(elevation, TARGETS["agua"])
    zones[lakes] = AGUA
    for cell in _river(elevation, lakes, rng):
        zones[cell] = AGUA

    # 3. Towns and urban areas.
    towns = _place_towns(elevation, zones == AGUA, rng)
    if towns is None:
        return None
    _paint_urban(zones, towns, rng)

    # 4. Roads.
    _paint_roads(zones, elevation, towns, rng)

    # 5. Crops, then intensive agriculture by groups.
    parcels = _place_parcels(zones, humidity, rng)
    _assign_intensive(zones, parcels, rng)

    # 6. Remaining vegetation by humidity quantiles.
    _paint_vegetation(zones, humidity)

    # 7. Smoothing of vegetation only.
    grid = _majority_smooth(zones.astype(np.uint8))
    return grid, towns


# --- Steps --------------------------------------------------------------------


def _lowest(field: np.ndarray, fraction: float, allowed: np.ndarray | None = None) -> np.ndarray:
    """Mask with exactly ``round(fraction * size)`` lowest cells (among ``allowed``)."""
    count = int(round(fraction * field.size))
    candidates = np.flatnonzero(allowed.ravel()) if allowed is not None else np.arange(field.size)
    order = candidates[np.argsort(field.ravel()[candidates], kind="stable")]
    mask = np.zeros(field.size, dtype=bool)
    mask[order[:count]] = True
    return mask.reshape(field.shape)


def _river(elevation: np.ndarray, lakes: np.ndarray, rng: np.random.Generator) -> list:
    """Cells of a river: from a high cell, always to the lowest unvisited neighbour."""
    rows, cols = elevation.shape
    high = np.flatnonzero(
        (elevation >= np.quantile(elevation, RIVER_SOURCE_QUANTILE)).ravel() & ~lakes.ravel()
    )
    row, col = divmod(int(high[rng.integers(high.size)]), cols)
    visited = {(row, col)}
    path = [(row, col)]
    while True:
        if row in (0, rows - 1) or col in (0, cols - 1):
            break
        neighbours = [
            (row + dr, col + dc)
            for dr in (-1, 0, 1)
            for dc in (-1, 0, 1)
            if (dr or dc) and 0 <= row + dr < rows and 0 <= col + dc < cols
        ]
        if any(lakes[cell] for cell in neighbours):
            break
        options = [cell for cell in neighbours if cell not in visited]
        if not options:
            break
        row, col = min(options, key=lambda cell: (elevation[cell], cell))
        visited.add((row, col))
        path.append((row, col))
    return path


def _place_towns(
    elevation: np.ndarray, water: np.ndarray, rng: np.random.Generator
) -> list[Town] | None:
    low_q, high_q = np.quantile(elevation, TOWN_ELEVATION_QUANTILES)
    candidates = (elevation >= low_q) & (elevation <= high_q) & ~water
    rows_idx, cols_idx = np.indices(elevation.shape)
    min_sep_cells = TOWN_MIN_SEPARATION_M / FINE_CELL_M
    towns: list[Town] = []
    for _ in range(N_TOWNS):
        allowed = candidates.copy()
        for t in towns:
            allowed &= np.hypot(rows_idx - t.row, cols_idx - t.col) >= min_sep_cells
        flat = np.flatnonzero(allowed.ravel())
        if flat.size == 0:
            return None
        row, col = divmod(int(flat[rng.integers(flat.size)]), elevation.shape[1])
        towns.append(Town(row, col))
    return towns


def _paint_urban(zones: np.ndarray, towns: list[Town], rng: np.random.Generator) -> None:
    shape = zones.shape
    radii_cells = rng.uniform(*TOWN_RADIUS_RANGE_M, size=len(towns)) / FINE_CELL_M
    modulation = fractal_noise(shape, FINE_CELL_M, rng.uniform(*NOISE_SCALE_RANGE_M), rng)
    rows_idx, cols_idx = np.indices(shape)
    relative = np.min(
        [
            np.hypot(rows_idx - t.row, cols_idx - t.col) / r
            for t, r in zip(towns, radii_cells, strict=True)
        ],
        axis=0,
    )
    score = relative * (1.0 + URBAN_NOISE_AMPLITUDE * (modulation - 0.5))
    urban = _lowest(score, TARGETS["urbana"], allowed=zones == FREE)
    zones[urban] = URBANA


def _road_cost(elevation: np.ndarray, zones: np.ndarray) -> np.ndarray:
    grad_y, grad_x = np.gradient(elevation)
    slope = np.hypot(grad_y, grad_x)
    peak = slope.max()
    slope = slope / peak if peak > 0 else slope
    cost = 1.0 + ROAD_SLOPE_WEIGHT * slope
    cost[zones == AGUA] = ROAD_WATER_COST
    return cost


def _town_links(towns: list[Town]) -> list[tuple[int, int]]:
    """Minimum spanning tree (Euclidean) plus the next shortest edge."""
    pairs = sorted(
        (
            (float(np.hypot(a.row - b.row, a.col - b.col)), i, j)
            for i, a in enumerate(towns)
            for j, b in enumerate(towns)
            if i < j
        )
    )
    component = list(range(len(towns)))

    def find(i: int) -> int:
        while component[i] != i:
            component[i] = component[component[i]]
            i = component[i]
        return i

    tree: list[tuple[int, int]] = []
    unused: list[tuple[int, int]] = []
    for _, i, j in pairs:
        root_i, root_j = find(i), find(j)
        if root_i != root_j:
            component[root_i] = root_j
            tree.append((i, j))
        else:
            unused.append((i, j))
    return tree + unused[:1]


def _edge_targets(town: Town, n: int) -> list[tuple[float, tuple[int, int]]]:
    """Edges of the map sorted by distance from ``town``, with the closest edge cell."""
    return sorted(
        [
            (town.row, (0, town.col)),
            (n - 1 - town.row, (n - 1, town.col)),
            (town.col, (town.row, 0)),
            (n - 1 - town.col, (town.row, n - 1)),
        ]
    )


def _paint_roads(
    zones: np.ndarray, elevation: np.ndarray, towns: list[Town], rng: np.random.Generator
) -> None:
    n = zones.shape[0]
    cost = _road_cost(elevation, zones)
    routes = [
        ((towns[i].row, towns[i].col), (towns[j].row, towns[j].col)) for i, j in _town_links(towns)
    ]

    edge_town = min(towns, key=lambda t: _edge_targets(t, n)[0][0])
    edge_count = int(rng.integers(EDGE_ROADS_RANGE[0], EDGE_ROADS_RANGE[1] + 1))
    for _, target in _edge_targets(edge_town, n)[:edge_count]:
        routes.append(((edge_town.row, edge_town.col), target))

    for start, goal in routes:
        path = astar(cost, start, goal)
        if path is None:  # cannot happen: every cost is finite
            continue
        for cell in path:
            cost[cell] = ROAD_EXISTING_COST
            if zones[cell] != URBANA:
                zones[cell] = CAMINO


def _place_parcels(
    zones: np.ndarray, humidity: np.ndarray, rng: np.random.Generator
) -> list[_Parcel]:
    rows, cols = zones.shape
    target_cells = int(round(TARGETS["cultivos"] * zones.size))
    road_distance = _distance_m(zones == CAMINO)
    weights = (np.exp(-road_distance / PARCEL_ROAD_DECAY_M) * humidity).ravel()
    weights[zones.ravel() != FREE] = 0.0
    cumulative = np.cumsum(weights)
    total = cumulative[-1]

    parcels: list[_Parcel] = []
    painted = 0
    low, high = PARCEL_SIDE_RANGE
    while painted < target_cells:
        if total <= 0:
            break
        index = int(np.searchsorted(cumulative, rng.random() * total, side="right"))
        index = min(index, zones.size - 1)
        row, col = divmod(index, cols)
        if zones[row, col] != FREE:
            continue  # rejection sampling: weights are not updated after each parcel
        height, width = (int(v) for v in rng.integers(low, high + 1, size=2))
        top = max(0, row - height // 2)
        left = max(0, col - width // 2)
        block = zones[top : top + height, left : left + width]
        free_r, free_c = np.nonzero(block == FREE)
        if free_r.size == 0:
            continue
        cells = (free_r + top, free_c + left)
        zones[cells] = CULTIVO_BAJO
        painted += free_r.size
        parcels.append(
            _Parcel(
                center_row=top + (height - 1) / 2, center_col=left + (width - 1) / 2, cells=cells
            )
        )
    return parcels


def _assign_intensive(zones: np.ndarray, parcels: list[_Parcel], rng: np.random.Generator) -> None:
    if not parcels:
        return
    total = sum(p.cells[0].size for p in parcels)
    goal = TARGETS["intensiva_de_cultivos"] * total
    centers = np.array([(p.center_row, p.center_col) for p in parcels])
    radius_cells = INTENSIVE_GROUP_RADIUS_M / FINE_CELL_M
    unassigned = np.ones(len(parcels), dtype=bool)
    intensive = 0
    while intensive < goal and unassigned.any():
        pool = np.flatnonzero(unassigned)
        seed_parcel = int(pool[rng.integers(pool.size)])
        distance = np.hypot(*(centers - centers[seed_parcel]).T)
        group = np.flatnonzero(unassigned & (distance <= radius_cells))
        for k in group:
            zones[parcels[k].cells] = INTENSIVA
            intensive += parcels[k].cells[0].size
        unassigned[group] = False


def _paint_vegetation(zones: np.ndarray, humidity: np.ndarray) -> None:
    free = np.flatnonzero(zones.ravel() == FREE)
    order = free[np.argsort(-humidity.ravel()[free], kind="stable")]  # most humid first
    total_weight = sum(VEG_SPLIT.values())
    n_selva = int(round(order.size * VEG_SPLIT["selva"] / total_weight))
    n_matorral = int(round(order.size * VEG_SPLIT["matorral"] / total_weight))
    flat = zones.ravel()
    flat[order[:n_selva]] = SELVA
    flat[order[n_selva : n_selva + n_matorral]] = MATORRAL
    flat[order[n_selva + n_matorral :]] = PASTIZAL


def _majority_smooth(grid: np.ndarray) -> np.ndarray:
    """One 3x3 majority pass over vegetation cells; ties keep the current class."""
    kernel = np.ones((3, 3), dtype=np.int16)
    counts = np.stack(
        [
            ndimage.convolve((grid == code).astype(np.int16), kernel, mode="constant")
            for code in VEGETATION
        ]
    )
    best = counts.max(axis=0)
    result = grid.copy()
    is_veg = np.isin(grid, VEGETATION)
    # A cell keeps its class when that class is among the most frequent (majority or tie).
    keep = np.zeros(grid.shape, dtype=bool)
    for index, code in enumerate(VEGETATION):
        keep |= (grid == code) & (counts[index] == best)
    change = is_veg & ~keep
    # Among the winning classes, the lowest code in VEGETATION order wins (deterministic).
    winner = np.array(VEGETATION, dtype=np.uint8)[np.argmax(counts == best, axis=0)]
    result[change] = winner[change]
    return result


def _distance_m(mask: np.ndarray) -> np.ndarray:
    """Euclidean distance (m) from each cell centre to the nearest ``True`` cell."""
    if not mask.any():
        return np.full(mask.shape, np.inf)
    return ndimage.distance_transform_edt(~mask) * FINE_CELL_M
