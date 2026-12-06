"""Genetic algorithm (docs/02-tecnico.md §5.6, §8.1; D20, D21).

Fast tests shrink the population and generations with monkeypatch; full runs are slow.
"""

import itertools

import numpy as np
import pytest

from hexplore_engine import ga
from hexplore_engine.config import (
    BLX_ALPHA,
    C_MAX,
    ELITE,
    INIT_ACTIVE_RANGE,
    INIT_HIVES_RANGE,
    MAP_SIZE_M,
    N_MAX,
    TIMEOUT_S,
)
from hexplore_engine.fitness import (
    CHROMOSOME_LENGTH,
    Score,
    deb_better,
    score_apiaries,
    score_chromosome,
    sort_key,
)
from hexplore_engine.layers import EvalLayers, build_layers
from hexplore_engine.mapgen import generate_map
from hexplore_engine.model import EMPTY_EVALUATION
from hexplore_engine.selection import is_duplicate

SEED = 4821


@pytest.fixture(scope="module")
def layers() -> EvalLayers:
    return build_layers(generate_map(SEED).grid)


@pytest.fixture(scope="module")
def allowed(layers: EvalLayers) -> np.ndarray:
    return np.flatnonzero(~layers.prohibited.ravel())


@pytest.fixture
def small(monkeypatch: pytest.MonkeyPatch) -> None:
    """A tiny GA: 20 individuals, at most 12 generations."""
    monkeypatch.setattr(ga, "POP_SIZE", 20)
    monkeypatch.setattr(ga, "MAX_GENERATIONS", 12)
    monkeypatch.setattr(ga, "PATIENCE", 1_000)


def slots(genes: np.ndarray) -> np.ndarray:
    return genes.reshape(N_MAX, 3)


def assert_in_domain(genes: np.ndarray) -> None:
    s = slots(genes)
    assert genes.shape == (CHROMOSOME_LENGTH,)
    assert (s[:, :2] >= 0).all() and (s[:, :2] < MAP_SIZE_M).all()
    assert (s[:, 2] >= 0).all() and (s[:, 2] <= C_MAX).all()


# --- Operators ------------------------------------------------------------------------


def test_repair_clips_every_gene() -> None:
    genes = np.tile([-50.0, 25_000.0, 75.0], N_MAX)
    genes[2] = -3.0
    ga.repair(genes)
    assert_in_domain(genes)
    assert genes[0] == 0.0 and genes[1] == ga.MAX_COORD_M
    assert genes[2] == 0.0 and genes[5] == C_MAX


def test_initial_individuals(layers: EvalLayers, allowed: np.ndarray) -> None:
    rng = np.random.default_rng(0)
    for _ in range(50):
        genes = ga.random_individual_genes(rng, allowed)
        assert_in_domain(genes)
        s = slots(genes)
        active = ga.active_mask(s)
        assert INIT_ACTIVE_RANGE[0] <= active.sum() <= INIT_ACTIVE_RANGE[1]
        assert (s[active, 2] >= INIT_HIVES_RANGE[0]).all()
        assert (s[active, 2] <= INIT_HIVES_RANGE[1]).all()
        assert (s[~active, 2] <= 0.49).all()
        for x_m, y_m, _ in s[active]:
            assert not layers.prohibited[int(y_m // 200), int(x_m // 200)]


def test_active_mask_rounds_half_up() -> None:
    s = np.zeros((N_MAX, 3))
    s[:4, 2] = (0.49, 0.5, 1.2, 60.0)
    assert ga.active_mask(s)[:4].tolist() == [False, True, True, True]


def test_align_recovers_a_permutation() -> None:
    rng = np.random.default_rng(1)
    parent_a = np.column_stack(
        [rng.uniform(0, 20_000, N_MAX), rng.uniform(0, 20_000, N_MAX), rng.uniform(1, 60, N_MAX)]
    ).ravel()
    permuted = slots(parent_a)[rng.permutation(N_MAX)].ravel()
    np.testing.assert_array_equal(ga.align(parent_a, permuted), parent_a)


def test_align_pairs_active_slots_first() -> None:
    a = np.zeros((N_MAX, 3))
    b = np.zeros((N_MAX, 3))
    a[0] = (1_000, 1_000, 20)  # active
    b[0] = (1_050, 1_000, 0.1)  # inactive but closest
    b[5] = (9_000, 9_000, 30)  # the only active slot of b
    aligned = slots(ga.align(a.ravel(), b.ravel()))
    np.testing.assert_array_equal(aligned[0], b[5])


def test_blx_alpha_children_stay_in_the_extended_interval() -> None:
    rng = np.random.default_rng(2)
    a = rng.uniform(0, 100, CHROMOSOME_LENGTH)
    b = rng.uniform(0, 100, CHROMOSOME_LENGTH)
    low, high = np.minimum(a, b), np.maximum(a, b)
    spread = (high - low) * BLX_ALPHA
    for _ in range(100):
        for child in ga.blx_alpha(rng, a, b):
            assert (child >= low - spread - 1e-9).all() and (child <= high + spread + 1e-9).all()
    same_a, same_b = ga.blx_alpha(rng, a, a)
    np.testing.assert_array_equal(same_a, a)
    np.testing.assert_array_equal(same_b, a)


def test_mutation_keeps_domains_and_switches_slots(layers: EvalLayers, allowed: np.ndarray) -> None:
    rng = np.random.default_rng(3)
    switched_off = switched_on = 0
    for _ in range(400):
        genes = ga.random_individual_genes(rng, allowed)
        before = ga.active_mask(slots(genes)).sum()
        mutated = ga.mutate(rng, genes.copy(), allowed)
        assert_in_domain(mutated)
        after = ga.active_mask(slots(mutated)).sum()
        switched_off += after < before
        switched_on += after > before
    assert switched_off > 0 and switched_on > 0  # both happen with p = 0.05 each


def test_tournament_returns_the_deb_best() -> None:
    def individual(violation: float, fitness: float) -> ga.Individual:
        return ga.Individual(
            genes=np.zeros(CHROMOSOME_LENGTH),
            apiaries=(),
            score=Score(EMPTY_EVALUATION, violation, fitness),
        )

    population = [individual(0.4, 0.9), individual(0.0, 0.3), individual(0.0, 0.6)]
    rng = np.random.default_rng(0)
    for _ in range(10):
        assert ga.tournament(rng, population) is population[2]


@pytest.mark.parametrize(
    ("new", "reference", "expected"),
    [
        ((0.0, 0.1), (0.5, 0.9), True),  # becomes feasible
        ((0.2, 0.1), (0.5, 0.9), True),  # lower violation
        ((0.5, 0.9), (0.5, 0.1), False),  # same violation, fitness does not matter
        ((0.0, 0.6), (0.0, 0.5), True),  # higher fitness
        ((0.0, 0.5 + 1e-7), (0.0, 0.5), False),  # below IMPROVEMENT_EPS
    ],
)
def test_improvement_rule(new: tuple, reference: tuple, expected: bool) -> None:
    def s(v: float, f: float) -> Score:
        return Score(EMPTY_EVALUATION, v, f)

    assert ga._improved(s(*new), s(*reference)) is expected


# --- Whole run (small) ------------------------------------------------------------------


def test_small_run_structure(small: None, layers: EvalLayers) -> None:
    result = ga.run_ga(SEED, layers)
    h = result.history
    assert result.stop_reason == "max_generations"
    assert result.generations_run == 12
    assert h.generation == list(range(13))
    assert len(h.best) == len(h.mean) == len(h.worst) == len(h.feasible_ratio) == 13
    assert result.evaluations == 20 + 12 * (20 - ELITE)  # elites are not re-evaluated
    for best, mean, worst, ratio in zip(h.best, h.mean, h.worst, h.feasible_ratio, strict=True):
        assert 0.0 <= worst <= mean <= 1.0
        assert 0.0 <= best <= 1.0
        assert 0.0 <= ratio <= 1.0
    assert h.best_changes[0][0] == 0
    assert [g for g, _ in h.best_changes] == sorted({g for g, _ in h.best_changes})
    assert 1 <= len(result.top) <= 3
    assert result.unique_individuals >= len(result.top)
    assert result.elapsed_ms >= 0


def test_top_is_distinct_and_best_first(small: None, layers: EvalLayers) -> None:
    result = ga.run_ga(SEED, layers)
    for a, b in itertools.combinations(result.top, 2):
        assert not is_duplicate(a.apiaries, b.apiaries)
    for better, worse in itertools.pairwise(result.top):
        assert not deb_better(worse.score, better.score)
    best = result.top[0]
    assert sort_key(best.score) == sort_key(score_chromosome(best.genes, layers))


def test_elitism_never_loses_the_best(small: None, layers: EvalLayers) -> None:
    result = ga.run_ga(SEED, layers)
    # Re-score each recorded best: under Deb the sequence never gets worse.
    scores = [score_apiaries(list(apiaries), layers) for _, apiaries in result.history.best_changes]
    for earlier, later in itertools.pairwise(scores):
        assert not deb_better(earlier, later)


def test_same_seed_same_run(small: None, layers: EvalLayers) -> None:
    a = ga.run_ga(SEED, layers)
    b = ga.run_ga(SEED, layers)
    assert a.history == b.history
    assert [t.apiaries for t in a.top] == [t.apiaries for t in b.top]
    assert (a.generations_run, a.evaluations, a.stop_reason) == (
        b.generations_run,
        b.evaluations,
        b.stop_reason,
    )


def test_experimental_runs_differ(small: None, layers: EvalLayers) -> None:
    a = ga.run_ga(SEED, layers, run=1)
    b = ga.run_ga(SEED, layers, run=2)
    assert a.history.best_changes[0][1] != b.history.best_changes[0][1]


def test_patience_stops_the_run(monkeypatch: pytest.MonkeyPatch, layers: EvalLayers) -> None:
    monkeypatch.setattr(ga, "POP_SIZE", 20)
    monkeypatch.setattr(ga, "MAX_GENERATIONS", 500)
    monkeypatch.setattr(ga, "PATIENCE", 3)
    result = ga.run_ga(SEED, layers)
    assert result.stop_reason == "patience"
    assert result.generations_run < 500


def test_timeout_stops_the_run(small: None, layers: EvalLayers) -> None:
    ticks = iter([0.0, 1.0, 2.0] + [TIMEOUT_S + 1.0] * 100)
    result = ga.run_ga(SEED, layers, clock=lambda: next(ticks))
    assert result.stop_reason == "timeout"
    assert result.generations_run == 2
    assert result.top  # the best found so far is returned


def test_evaluation_budget_stops_the_run(small: None, layers: EvalLayers) -> None:
    result = ga.run_ga(SEED, layers, max_evaluations=20 + 3 * (20 - ELITE))
    assert result.stop_reason == "budget"
    assert result.evaluations == 20 + 3 * (20 - ELITE)


# --- Full runs (slow) ---------------------------------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize("seed", [4821, 1001])
def test_full_run_within_budget_and_deterministic(seed: int) -> None:
    layers = build_layers(generate_map(seed).grid)
    first = ga.run_ga(seed, layers)
    assert first.elapsed_ms < 10_000  # C3.1: full run < 10 s locally
    assert first.stop_reason in {"patience", "max_generations"}
    assert first.top[0].score.feasible
    assert len(first.top) == 3
    second = ga.run_ga(seed, layers)
    assert first.history == second.history
    assert [t.apiaries for t in first.top] == [t.apiaries for t in second.top]


@pytest.mark.slow
@pytest.mark.parametrize("seed", [4821, 1001])
def test_ga_beats_random_search_with_the_same_evaluations(seed: int) -> None:
    layers = build_layers(generate_map(seed).grid)
    result = ga.run_ga(seed, layers)
    rng = np.random.default_rng(seed)
    allowed = np.flatnonzero(~layers.prohibited.ravel())
    best_random = None
    for _ in range(result.evaluations):
        score = score_chromosome(ga.random_individual_genes(rng, allowed), layers)
        if best_random is None or deb_better(score, best_random):
            best_random = score
    assert deb_better(result.top[0].score, best_random)


# --- Experiment switches (D60) ------------------------------------------------------


def test_run_ga_without_timeout_ignores_the_clock(small: None, layers: EvalLayers) -> None:
    ticks = iter(range(0, 10_000, int(TIMEOUT_S) + 1))
    result = ga.run_ga(SEED, layers, run=0, clock=lambda: next(ticks), timeout_s=None)
    assert result.stop_reason == "max_generations"
    assert result.generations_run == 12


def test_run_ga_budget_stops_before_exceeding(
    monkeypatch: pytest.MonkeyPatch, layers: EvalLayers
) -> None:
    monkeypatch.setattr(ga, "POP_SIZE", 20)
    monkeypatch.setattr(ga, "MAX_GENERATIONS", 50)
    monkeypatch.setattr(ga, "PATIENCE", 1_000)
    result = ga.run_ga(SEED, layers, run=0, max_evaluations=100, timeout_s=None)
    assert result.stop_reason == "budget"
    assert result.evaluations <= 100
