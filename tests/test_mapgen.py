"""Map generator (docs/02-tecnico.md §5.2, §8.1; D16)."""

import hashlib

import numpy as np
import pytest
from scipy import ndimage

from hexplore_engine import mapgen
from hexplore_engine.config import (
    FINE_CELL_M,
    FINE_N,
    MAX_MAP_ATTEMPTS,
    N_TOWNS,
    TARGETS,
    TOWN_MIN_SEPARATION_M,
    VALID_RANGES,
    ZONES,
)
from hexplore_engine.mapgen import (
    AGUA,
    CAMINO,
    INTENSIVA,
    MATORRAL,
    PASTIZAL,
    SELVA,
    URBANA,
    MapGenerationError,
    Town,
    generate_map,
    validate_map,
    zone_proportions,
)

FAST_SEEDS = (0, 4821, 2_147_483_647)


@pytest.fixture(scope="module", params=FAST_SEEDS)
def generated(request: pytest.FixtureRequest) -> mapgen.MapResult:
    return generate_map(request.param)


def digest(grid: np.ndarray) -> str:
    return hashlib.sha256(grid.tobytes()).hexdigest()


# --- Output shape and validity -------------------------------------------------


def test_output_shape_and_codes(generated: mapgen.MapResult) -> None:
    assert generated.grid.shape == (FINE_N, FINE_N)
    assert generated.grid.dtype == np.uint8
    assert set(np.unique(generated.grid)) <= set(ZONES)
    assert 1 <= generated.attempts <= MAX_MAP_ATTEMPTS


def test_generated_map_passes_validation(generated: mapgen.MapResult) -> None:
    assert validate_map(generated.grid, generated.towns) == []


def test_proportions_cover_every_zone_and_sum_to_one(generated: mapgen.MapResult) -> None:
    keys = {key for key, *_ in ZONES.values()}
    assert set(generated.proportions) == keys
    assert sum(generated.proportions.values()) == pytest.approx(1.0)


def test_proportions_within_valid_ranges(generated: mapgen.MapResult) -> None:
    p = generated.proportions
    crops = p["cultivo_bajo"] + p["intensiva"]
    measured = {**p, "cultivos": crops, "intensiva_de_cultivos": p["intensiva"] / crops}
    for name, (low, high) in VALID_RANGES.items():
        assert low <= measured[name] <= high, name


def test_urban_share_is_exact(generated: mapgen.MapResult) -> None:
    expected = round(TARGETS["urbana"] * FINE_N * FINE_N)
    # Roads never overwrite urban cells, so the quantile count is preserved.
    assert int((generated.grid == URBANA).sum()) == expected


def test_towns(generated: mapgen.MapResult) -> None:
    towns = generated.towns
    assert len(towns) == N_TOWNS
    for i, a in enumerate(towns):
        assert generated.grid[a.row, a.col] == URBANA
        assert 0 < a.x_m < FINE_N * FINE_CELL_M and 0 < a.y_m < FINE_N * FINE_CELL_M
        for b in towns[i + 1 :]:
            distance_m = np.hypot(a.row - b.row, a.col - b.col) * FINE_CELL_M
            assert distance_m >= TOWN_MIN_SEPARATION_M


def test_some_road_reaches_the_map_edge(generated: mapgen.MapResult) -> None:
    network = (generated.grid == CAMINO) | (generated.grid == URBANA)
    labels, _ = ndimage.label(network, structure=np.ones((3, 3), dtype=bool))
    town_label = labels[generated.towns[0].row, generated.towns[0].col]
    border = np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]])
    assert town_label in border


# --- Determinism -----------------------------------------------------------------


def test_same_seed_gives_same_map() -> None:
    a = generate_map(123)
    b = generate_map(123)
    assert digest(a.grid) == digest(b.grid)
    assert a.towns == b.towns
    assert a.attempts == b.attempts


def test_different_seeds_give_different_maps() -> None:
    assert digest(generate_map(1).grid) != digest(generate_map(2).grid)


def test_global_numpy_state_does_not_matter() -> None:
    np.random.seed(0)  # noqa: NPY002 - deliberately perturbs the legacy global state
    a = generate_map(77)
    np.random.seed(1)  # noqa: NPY002
    b = generate_map(77)
    assert digest(a.grid) == digest(b.grid)


def test_town_coordinates_are_cell_centres() -> None:
    town = Town(row=3, col=10)
    assert town.x_m == 1_050.0
    assert town.y_m == 350.0


# --- Retries and errors ----------------------------------------------------------


def test_retries_until_validation_passes(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}
    real = mapgen.validate_map

    def fail_twice(grid: np.ndarray, towns: tuple) -> list[str]:
        calls["n"] += 1
        return ["forced failure"] if calls["n"] <= 2 else real(grid, towns)

    monkeypatch.setattr(mapgen, "validate_map", fail_twice)
    result = generate_map(5)
    assert result.attempts == 3


def test_raises_after_max_attempts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mapgen, "validate_map", lambda grid, towns: ["forced failure"])
    with pytest.raises(MapGenerationError):
        generate_map(5)


def test_rejects_invalid_seed() -> None:
    with pytest.raises(ValueError):
        generate_map(-1)


# --- Validation rules on hand-built maps -----------------------------------------


def valid_like_grid() -> tuple[np.ndarray, tuple[Town, ...]]:
    """A synthetic map that satisfies every rule; tests break one rule at a time."""
    n = FINE_N
    grid = np.full((n, n), SELVA, dtype=np.uint8)
    flat = grid.ravel()
    counts = {  # filled from the bottom; intensiva ends next to the selva rows
        AGUA: 0.03,
        URBANA: 0.035,
        mapgen.CULTIVO_BAJO: 0.12,
        MATORRAL: 0.15,
        PASTIZAL: 0.15,
        INTENSIVA: 0.08,
    }
    start = 0
    # Fill whole rows from the bottom so that the top-left corner stays selva.
    order = np.arange(n * n)[::-1]
    for code, share in counts.items():
        k = int(share * n * n)
        flat[order[start : start + k]] = code
        start += k
    road_row = n - 1 - int(sum(counts.values()) * n) - 1
    towns = (Town(road_row, 10), Town(road_row, 100), Town(road_row, 190))
    grid[road_row, :] = CAMINO
    for t in towns:
        grid[t.row, t.col] = URBANA
    return grid, towns


def test_hand_built_grid_is_valid() -> None:
    grid, towns = valid_like_grid()
    assert validate_map(grid, towns) == []


def test_detects_disconnected_towns() -> None:
    grid, towns = valid_like_grid()
    grid[towns[0].row, 50] = SELVA
    assert any("connected" in p for p in validate_map(grid, towns))


def test_detects_proportion_out_of_range() -> None:
    grid, towns = valid_like_grid()
    grid[grid == MATORRAL] = SELVA
    assert any(p.startswith("matorral=") for p in validate_map(grid, towns))


def test_detects_missing_selva_far_from_roads() -> None:
    grid, towns = valid_like_grid()
    grid[::20, :] = np.where(grid[::20, :] == URBANA, URBANA, CAMINO)
    assert any("3 km" in p for p in validate_map(grid, towns))


def test_zone_proportions_counts_cells() -> None:
    grid = np.zeros((10, 10), dtype=np.uint8)
    grid[0, :5] = AGUA
    proportions = zone_proportions(grid)
    assert proportions["agua"] == pytest.approx(0.05)
    assert proportions["selva"] == pytest.approx(0.95)


# --- Internal steps ----------------------------------------------------------------


def test_intensive_groups_do_not_chain() -> None:
    # Ten one-cell parcels in a row, 800 m apart. Chained grouping (<= 1 km between
    # neighbours) would put all ten in one group; a seed-radius group holds at most 3.
    zones = np.full((1, 100), mapgen.CULTIVO_BAJO, dtype=np.int8)
    parcels = [
        mapgen._Parcel(
            center_row=0.0, center_col=float(8 * k), cells=(np.array([0]), np.array([8 * k]))
        )
        for k in range(10)
    ]
    mapgen._assign_intensive(zones, parcels, np.random.default_rng(0))
    marked = sum(int(zones[p.cells][0] == INTENSIVA) for p in parcels)
    goal = TARGETS["intensiva_de_cultivos"] * len(parcels)  # 4 parcels
    assert goal <= marked <= goal + 2


def test_majority_smoothing_only_touches_vegetation() -> None:
    grid = np.full((5, 5), SELVA, dtype=np.uint8)
    grid[2, 2] = PASTIZAL  # isolated cell: becomes selva
    grid[0, 0] = AGUA  # non-vegetation: untouched
    grid[4, 4] = CAMINO
    out = mapgen._majority_smooth(grid)
    assert out[2, 2] == SELVA
    assert out[0, 0] == AGUA
    assert out[4, 4] == CAMINO


def test_majority_smoothing_keeps_class_on_tie() -> None:
    grid = np.array(
        [
            [SELVA, SELVA, MATORRAL],
            [SELVA, MATORRAL, MATORRAL],
            [AGUA, AGUA, AGUA],
        ],
        dtype=np.uint8,
    )
    out = mapgen._majority_smooth(grid)
    assert out[1, 1] == MATORRAL  # 3 selva vs 3 matorral around the centre: tie, keep


def test_lowest_selects_exact_count() -> None:
    field = np.random.default_rng(0).random((50, 50))
    mask = mapgen._lowest(field, 0.03)
    assert int(mask.sum()) == round(0.03 * field.size)
    assert field[mask].max() <= field[~mask].min()


# --- Checkpoint C1.2 acceptance: 50 seeds (slow) -----------------------------------

ACCEPTANCE_SEEDS = range(1_000, 1_050)


@pytest.mark.slow
@pytest.mark.parametrize("seed", ACCEPTANCE_SEEDS)
def test_fifty_seeds_generate_valid_maps(seed: int) -> None:
    result = generate_map(seed)  # raises MapGenerationError if no attempt is valid
    assert result.attempts <= MAX_MAP_ATTEMPTS
    assert validate_map(result.grid, result.towns) == []
