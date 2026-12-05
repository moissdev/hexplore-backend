"""Production model (docs/02-tecnico.md §5.4, §8.1; 01-propuesta.md §6, §7, §9.3; D19)."""

import numpy as np
import pytest

from hexplore_engine.config import (
    C_MAX,
    COST_APIARY_MXN,
    COST_HIVE_MXN,
    EVAL_CELL_M,
    FINE_N,
    PRICE_MXN_KG,
    Q_KG,
)
from hexplore_engine.layers import EvalLayers, build_layers
from hexplore_engine.mapgen import (
    AGUA,
    CULTIVO_BAJO,
    INTENSIVA,
    MATORRAL,
    PASTIZAL,
    SELVA,
    generate_map,
)
from hexplore_engine.model import (
    Apiary,
    eval_index,
    evaluate,
    evaluate_detailed,
    round_hives,
)


def uniform_layers(code: int) -> EvalLayers:
    return build_layers(np.full((FINE_N, FINE_N), code, dtype=np.uint8))


def at_cell(row: int, col: int, hives: int) -> Apiary:
    """Apiary at the centre of an evaluation cell."""
    return Apiary(x_m=(col + 0.5) * EVAL_CELL_M, y_m=(row + 0.5) * EVAL_CELL_M, hives=hives)


def best_single_apiary(layers: EvalLayers) -> tuple[int, float]:
    """Hives that maximise the net profit of one isolated apiary at the map centre."""
    profits = {
        n: evaluate([at_cell(50, 50, n)], layers).net_profit_mxn for n in range(1, C_MAX + 1)
    }
    best = max(profits, key=profits.get)
    return best, profits[best]


@pytest.fixture(scope="module")
def selva() -> EvalLayers:
    return uniform_layers(SELVA)


@pytest.fixture(scope="module")
def real() -> EvalLayers:
    return build_layers(generate_map(4821).grid)


# --- Calibration: 01-propuesta.md §9.3 ---------------------------------------------


@pytest.mark.parametrize(
    ("code", "hives", "kg_per_hive", "profit_mxn"),
    [
        (SELVA, 34, 25.3, 9_171),
        (INTENSIVA, 24, 25.3, 4_919),
        (MATORRAL, 21, 25.1, 3_497),
        (CULTIVO_BAJO, 17, 25.3, 2_086),
    ],
)
def test_calibration_isolated_apiary(
    code: int, hives: int, kg_per_hive: float, profit_mxn: float
) -> None:
    layers = uniform_layers(code)
    best, profit = best_single_apiary(layers)
    assert abs(best - hives) <= 2  # §8.1: optimum 34 +/- 2 hives in selva
    evaluation = evaluate([at_cell(50, 50, best)], layers)
    assert evaluation.honey_kg / best == pytest.approx(kg_per_hive, abs=0.5)
    assert evaluation.overload == pytest.approx(0.16, abs=0.01)
    assert profit == pytest.approx(profit_mxn, rel=0.01)


def test_calibration_pastizal_is_never_profitable() -> None:
    _, profit = best_single_apiary(uniform_layers(PASTIZAL))
    assert profit < 0
    assert profit == pytest.approx(-2_168, rel=0.01)


@pytest.mark.parametrize(
    ("distance_km", "profit_mxn", "overload"),
    [(2, 1_147, 0.31), (4, 6_462, 0.25), (6, 13_768, 0.17)],
)
def test_calibration_competition_between_two_apiaries(
    selva: EvalLayers, distance_km: int, profit_mxn: float, overload: float
) -> None:
    gap = distance_km * 1_000 // EVAL_CELL_M
    left = 50 - gap // 2
    evaluation = evaluate([at_cell(50, left, 30), at_cell(50, left + gap, 30)], selva)
    assert evaluation.net_profit_mxn == pytest.approx(profit_mxn, rel=0.01)
    assert evaluation.overload == pytest.approx(overload, abs=0.01)
    assert evaluation.competition > 0


# --- Invariants (§8.1) ----------------------------------------------------------------


def random_apiaries(rng: np.random.Generator, count: int) -> list[Apiary]:
    xy = rng.uniform(0, 20_000, size=(count, 2))
    hives = rng.integers(1, C_MAX + 1, size=count)
    return [Apiary(float(x), float(y), int(h)) for (x, y), h in zip(xy, hives, strict=True)]


@pytest.mark.parametrize("seed", range(10))
def test_invariants_on_random_configurations(real: EvalLayers, seed: int) -> None:
    rng = np.random.default_rng(seed)
    apiaries = random_apiaries(rng, int(rng.integers(1, 13)))
    e = evaluate(apiaries, real)
    assert e.honey_kg <= real.capacity.sum() + 1e-9  # M <= sum K_c
    assert e.honey_kg <= Q_KG * e.total_hives + 1e-9  # M <= q * sum n_i
    assert 0.0 <= e.competition <= e.overload + 1e-12 <= 1.0 + 1e-12
    assert 0.0 <= e.exposure <= 1.0
    assert e.net_profit_mxn == pytest.approx(
        PRICE_MXN_KG * e.honey_kg
        - COST_APIARY_MXN * e.active_apiaries
        - COST_HIVE_MXN * e.total_hives
    )


def test_small_isolated_apiary_has_no_overload(selva: EvalLayers) -> None:
    e = evaluate([at_cell(50, 50, 2)], selva)
    assert e.overload == 0.0
    assert e.competition == 0.0
    assert e.honey_kg == pytest.approx(2 * Q_KG)  # unsaturated: every hive gets q


def test_single_apiary_has_no_competition(selva: EvalLayers) -> None:
    e = evaluate([at_cell(50, 50, 60)], selva)
    assert e.overload > 0
    assert e.competition == 0.0


def test_empty_configuration(real: EvalLayers) -> None:
    e = evaluate([], real)
    assert (e.honey_kg, e.net_profit_mxn, e.active_apiaries, e.total_hives) == (0, 0, 0, 0)
    assert (e.exposure, e.access_distance_m, e.competition, e.overload) == (0, 0, 0, 0)


def test_no_foraging_outside_the_map(selva: EvalLayers) -> None:
    corner = evaluate([at_cell(0, 0, 10)], selva)
    centre = evaluate([at_cell(50, 50, 10)], selva)
    # The same demand is spread over fewer cells at the corner, so it saturates sooner.
    assert corner.honey_kg <= centre.honey_kg


# --- Metrics ------------------------------------------------------------------------


def test_exposure_near_intensive_agriculture() -> None:
    grid = np.full((FINE_N, FINE_N), SELVA, dtype=np.uint8)
    grid[:, 100:] = INTENSIVA
    layers = build_layers(grid)
    inside = evaluate([at_cell(50, 90, 10)], layers)
    far = evaluate([at_cell(50, 5, 10)], layers)
    assert inside.exposure > far.exposure
    assert far.exposure == pytest.approx(0.0, abs=1e-12)


def test_access_distance_is_mean_road_distance(real: EvalLayers) -> None:
    apiaries = [at_cell(10, 10, 5), at_cell(80, 30, 5)]
    expected = (real.road_dist_m[10, 10] + real.road_dist_m[80, 30]) / 2
    assert evaluate(apiaries, real).access_distance_m == pytest.approx(expected)


def test_prohibited_apiaries_are_counted(real: EvalLayers) -> None:
    rows, cols = np.nonzero(real.prohibited)
    allowed_rows, allowed_cols = np.nonzero(~real.prohibited)
    apiaries = [
        at_cell(int(rows[0]), int(cols[0]), 5),
        at_cell(int(allowed_rows[0]), int(allowed_cols[0]), 5),
    ]
    assert evaluate(apiaries, real).prohibited_apiaries == 1


def test_zero_denominator_produces_nothing() -> None:
    layers = uniform_layers(AGUA)  # potential 0 everywhere
    e = evaluate([at_cell(50, 50, 10)], layers)
    assert e.honey_kg == 0.0
    assert e.net_profit_mxn == pytest.approx(-COST_APIARY_MXN - 10 * COST_HIVE_MXN)


# --- Detailed evaluation (contract §6.4) ----------------------------------------------


def test_detailed_matches_global_metrics(real: EvalLayers) -> None:
    apiaries = random_apiaries(np.random.default_rng(42), 6)
    detailed = evaluate_detailed(apiaries, real)
    assert detailed.evaluation == evaluate(apiaries, real)
    honey = sum(d.honey_kg for d in detailed.apiaries)
    assert honey == pytest.approx(detailed.evaluation.honey_kg)
    for d in detailed.apiaries:
        assert 0.0 <= d.shared_ratio <= 1.0
        assert 0.0 <= d.exposure <= 1.0
        assert d.road_distance_m == pytest.approx(real.road_dist_m[d.apiary.row, d.apiary.col])
    assert detailed.intensity.shape == real.capacity.shape
    assert (detailed.intensity[real.capacity == 0] == 0).all()


def test_shared_ratio_is_zero_for_a_lone_apiary_and_positive_when_close(selva: EvalLayers) -> None:
    lone = evaluate_detailed([at_cell(50, 50, 30)], selva)
    assert lone.apiaries[0].shared_ratio == 0.0
    pair = evaluate_detailed([at_cell(50, 45, 30), at_cell(50, 55, 30)], selva)
    assert all(d.shared_ratio > 0.5 for d in pair.apiaries)


# --- Rounding and cells (D19) -------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"), [(0.49, 0), (0.5, 1), (1.5, 2), (2.5, 3), (3.5, 4), (59.6, 60)]
)
def test_round_hives_is_half_up(value: float, expected: int) -> None:
    assert round_hives(value) == expected


@pytest.mark.parametrize(
    ("coord", "index"),
    [(0.0, 0), (199.9, 0), (200.0, 1), (19_999.999, 99), (20_000.0, 99), (-1.0, 0)],
)
def test_eval_index(coord: float, index: int) -> None:
    assert eval_index(coord) == index


def test_apiary_cell_uses_x_for_column_and_y_for_row() -> None:
    a = Apiary(x_m=15_000.0, y_m=1_500.0, hives=34)  # contract §6.4 example
    assert (a.row, a.col) == (7, 75)
