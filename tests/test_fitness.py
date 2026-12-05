"""Fitness, violation and Deb's rules.

docs/02-tecnico.md §5.5; 01-propuesta.md §8; D7, D19, D22.
"""

import dataclasses

import numpy as np
import pytest

from hexplore_engine.config import (
    D_REF_M,
    EVAL_CELL_M,
    FINE_N,
    N_MAX,
    S_MAX,
    W_ACCESS,
    W_COMPETITION,
    W_EXPOSURE,
    W_PROFIT,
)
from hexplore_engine.fitness import (
    CHROMOSOME_LENGTH,
    Score,
    achievable_profit,
    deb_better,
    decode,
    fitness,
    score_apiaries,
    score_chromosome,
    sort_key,
    violation,
)
from hexplore_engine.layers import build_layers
from hexplore_engine.mapgen import PASTIZAL, SELVA, generate_map
from hexplore_engine.model import EMPTY_EVALUATION, Apiary, Evaluation


def evaluation(**changes) -> Evaluation:
    base = dataclasses.replace(
        EMPTY_EVALUATION,
        honey_kg=800.0,
        net_profit_mxn=10_000.0,
        active_apiaries=1,
        total_hives=30,
        exposure=0.1,
        access_distance_m=500.0,
        competition=0.0,
        overload=0.1,
        prohibited_apiaries=0,
    )
    return dataclasses.replace(base, **changes)


def score(violation_value: float, fitness_value: float) -> Score:
    return Score(evaluation=EMPTY_EVALUATION, violation=violation_value, fitness=fitness_value)


# --- decode ---------------------------------------------------------------------


def test_chromosome_length() -> None:
    assert CHROMOSOME_LENGTH == 36 == N_MAX * 3


def test_decode_keeps_only_active_slots_with_half_up_rounding() -> None:
    genes = np.zeros(CHROMOSOME_LENGTH)
    genes[0:3] = (100.0, 200.0, 24.4)  # 24 hives
    genes[3:6] = (300.0, 400.0, 0.49)  # inactive
    genes[6:9] = (500.0, 600.0, 0.5)  # 1 hive (half up, D19)
    genes[9:12] = (700.0, 800.0, 2.5)  # 3 hives
    apiaries = decode(genes)
    assert apiaries == [
        Apiary(100.0, 200.0, 24),
        Apiary(500.0, 600.0, 1),
        Apiary(700.0, 800.0, 3),
    ]


def test_decode_rejects_wrong_length() -> None:
    with pytest.raises(ValueError):
        decode(np.zeros(35))


# --- violation ------------------------------------------------------------------


def test_violation_counts_prohibited_apiaries_and_overload_excess() -> None:
    assert violation(evaluation()) == 0.0
    assert violation(evaluation(prohibited_apiaries=2)) == 2.0
    assert violation(evaluation(overload=S_MAX)) == 0.0
    assert violation(evaluation(overload=0.3)) == pytest.approx((0.3 - S_MAX) / S_MAX)
    assert violation(evaluation(prohibited_apiaries=1, overload=0.4)) == pytest.approx(2.0)


def test_empty_configuration_has_zero_violation_and_fitness() -> None:
    assert violation(EMPTY_EVALUATION) == 0.0
    assert fitness(EMPTY_EVALUATION, b_alc=100_000.0) == 0.0  # D7


# --- fitness --------------------------------------------------------------------


def test_fitness_formula() -> None:
    e = evaluation(net_profit_mxn=20_000.0, exposure=0.2, access_distance_m=500.0, competition=0.1)
    b_alc = 100_000.0
    expected = (
        W_PROFIT * 20_000.0 / b_alc
        + W_EXPOSURE * (1 - 0.2)
        + W_ACCESS * (1 - 500.0 / D_REF_M)
        + W_COMPETITION * (1 - 0.1)
    )
    assert fitness(e, b_alc) == pytest.approx(expected)


def test_negative_profit_counts_as_zero_and_far_access_is_capped() -> None:
    e = evaluation(
        net_profit_mxn=-5_000.0, exposure=0.0, access_distance_m=9_000.0, competition=0.0
    )
    assert fitness(e, 100_000.0) == pytest.approx(W_EXPOSURE + W_COMPETITION)


def test_fitness_is_non_negative_on_real_map() -> None:
    layers = build_layers(generate_map(4821).grid)
    rng = np.random.default_rng(0)
    for _ in range(30):
        genes = np.column_stack(
            [
                rng.uniform(0, 20_000, N_MAX),
                rng.uniform(0, 20_000, N_MAX),
                rng.uniform(0, 60, N_MAX),
            ]
        ).ravel()
        s = score_chromosome(genes, layers)
        assert s.fitness >= 0.0  # not capped at 1: the profit term may exceed w_b (D22)
        assert s.violation >= 0.0


# --- Deb's rules ----------------------------------------------------------------


def test_rule_1_feasible_beats_infeasible() -> None:
    assert deb_better(score(0.0, 0.1), score(0.5, 0.9))
    assert not deb_better(score(0.5, 0.9), score(0.0, 0.1))


def test_rule_2_lower_violation_wins_among_infeasible() -> None:
    assert deb_better(score(0.2, 0.1), score(1.0, 0.9))
    assert not deb_better(score(1.0, 0.9), score(0.2, 0.1))


def test_rule_3_higher_fitness_wins_among_feasible() -> None:
    assert deb_better(score(0.0, 0.8), score(0.0, 0.5))
    assert not deb_better(score(0.0, 0.5), score(0.0, 0.8))


def test_ties_are_not_strictly_better() -> None:
    assert not deb_better(score(0.0, 0.5), score(0.0, 0.5))
    assert not deb_better(score(0.3, 0.5), score(0.3, 0.9))


def test_sort_key_orders_like_deb() -> None:
    scores = [score(0.5, 0.9), score(0.0, 0.2), score(0.1, 0.1), score(0.0, 0.7), score(2.0, 0.0)]
    ordered = sorted(scores, key=sort_key, reverse=True)
    assert [(s.violation, s.fitness) for s in ordered] == [
        (0.0, 0.7),
        (0.0, 0.2),
        (0.1, 0.1),
        (0.5, 0.9),
        (2.0, 0.0),
    ]
    for better, worse in zip(ordered, ordered[1:], strict=False):
        assert not deb_better(worse, better)


# --- End to end -----------------------------------------------------------------


def test_feasible_and_infeasible_configurations_on_uniform_selva() -> None:
    layers = build_layers(np.full((FINE_N, FINE_N), SELVA, dtype=np.uint8))
    centre = (50 + 0.5) * EVAL_CELL_M
    good = score_apiaries([Apiary(centre, centre, 34)], layers)
    crowded = score_apiaries([Apiary(centre, centre, 60), Apiary(centre + 400, centre, 60)], layers)
    assert good.feasible and good.fitness > 0
    assert not crowded.feasible
    assert deb_better(good, crowded)


# --- B_alc (D22) -----------------------------------------------------------------


@pytest.fixture(scope="module")
def real_layers():
    return build_layers(generate_map(4821).grid)


def test_fitness_uses_achievable_profit(real_layers) -> None:
    centre = (50 + 0.5) * EVAL_CELL_M
    s = score_apiaries([Apiary(centre, centre, 20)], real_layers)
    assert s.fitness == pytest.approx(fitness(s.evaluation, real_layers.b_alc))


def test_achievable_profit_is_realistic(real_layers) -> None:
    b_alc = real_layers.b_alc
    assert 0 < b_alc < real_layers.b_ref  # B_ref (all the flowering) is unreachable
    assert b_alc == pytest.approx(16_464, abs=1.0)  # value measured in the D22 study


def test_achievable_profit_is_cached_and_deterministic(real_layers) -> None:
    assert real_layers.b_alc is real_layers.b_alc
    assert achievable_profit(real_layers) == real_layers.b_alc


def test_achievable_profit_on_uniform_selva_beats_one_isolated_apiary() -> None:
    layers = build_layers(np.full((FINE_N, FINE_N), SELVA, dtype=np.uint8))
    assert layers.b_alc > 9_171  # one isolated apiary at its optimum (01-propuesta §9.3)


def test_achievable_profit_falls_back_to_b_ref_when_nothing_is_profitable() -> None:
    layers = build_layers(np.full((FINE_N, FINE_N), PASTIZAL, dtype=np.uint8))
    assert layers.b_alc == layers.b_ref
