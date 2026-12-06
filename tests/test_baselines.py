"""Reference methods for the experiments (docs/02-tecnico.md §5.8; D60)."""

import numpy as np
import pytest

from hexplore_engine import ga
from hexplore_engine.baselines import greedy_candidates, greedy_search, random_search
from hexplore_engine.config import (
    C_MAX,
    EVAL_CELL_M,
    GREEDY_GRID_STEP,
    GREEDY_HIVES_STEP,
    N_MAX,
)
from hexplore_engine.fitness import deb_better, decode, score_apiaries, sort_key
from hexplore_engine.layers import EvalLayers, build_layers
from hexplore_engine.mapgen import generate_map
from hexplore_engine.rng import baseline_rng

SEED = 4821
SMALL_BUDGET = 150


@pytest.fixture(scope="module")
def layers() -> EvalLayers:
    return build_layers(generate_map(SEED).grid)


@pytest.fixture(scope="module")
def greedy(layers: EvalLayers):
    return greedy_search(layers)


def cell(apiary) -> tuple[int, int]:
    return int(apiary.y_m // EVAL_CELL_M), int(apiary.x_m // EVAL_CELL_M)


# --- Random search -------------------------------------------------------------------


def test_random_search_is_deterministic_per_run(layers: EvalLayers) -> None:
    a = random_search(SEED, layers, run=3, budget=SMALL_BUDGET)
    b = random_search(SEED, layers, run=3, budget=SMALL_BUDGET)
    c = random_search(SEED, layers, run=4, budget=SMALL_BUDGET)
    assert a.apiaries == b.apiaries and a.score == b.score
    assert a.apiaries != c.apiaries


def test_random_search_keeps_the_best_draw(layers: EvalLayers) -> None:
    result = random_search(SEED, layers, run=0, budget=SMALL_BUDGET)
    rng = baseline_rng(SEED, 0)
    allowed = np.flatnonzero(~layers.prohibited.ravel())
    scores = [
        score_apiaries(decode(ga.random_individual_genes(rng, allowed)), layers)
        for _ in range(SMALL_BUDGET)
    ]
    assert result.evaluations == SMALL_BUDGET
    assert result.method == "random"
    assert sort_key(result.score) == max(sort_key(s) for s in scores)
    assert not any(deb_better(s, result.score) for s in scores)


def test_random_search_uses_the_initial_distribution(layers: EvalLayers) -> None:
    result = random_search(SEED, layers, run=1, budget=SMALL_BUDGET)
    assert 1 <= len(result.apiaries) <= N_MAX
    assert all(not layers.prohibited[cell(a)] for a in result.apiaries)
    assert all(1 <= a.hives <= C_MAX for a in result.apiaries)


@pytest.mark.parametrize("budget", [0, -5])
def test_budgets_must_be_positive(layers: EvalLayers, budget: int) -> None:
    with pytest.raises(ValueError):
        random_search(SEED, layers, run=0, budget=budget)
    with pytest.raises(ValueError):
        greedy_search(layers, budget=budget)


# --- Greedy heuristic ----------------------------------------------------------------


def test_greedy_candidates_lie_on_the_allowed_sub_grid(layers: EvalLayers) -> None:
    candidates = greedy_candidates(layers)
    assert candidates
    for x_m, y_m in candidates:
        row, col = int(y_m // EVAL_CELL_M), int(x_m // EVAL_CELL_M)
        assert row % GREEDY_GRID_STEP == 0 and col % GREEDY_GRID_STEP == 0
        assert not layers.prohibited[row, col]
        assert x_m == (col + 0.5) * EVAL_CELL_M and y_m == (row + 0.5) * EVAL_CELL_M


def test_greedy_is_deterministic(layers: EvalLayers, greedy) -> None:
    again = greedy_search(layers)
    assert again.apiaries == greedy.apiaries and again.evaluations == greedy.evaluations


def test_greedy_improves_on_the_empty_configuration(layers: EvalLayers, greedy) -> None:
    assert greedy.method == "greedy"
    assert greedy.score.feasible
    assert greedy.score == score_apiaries(list(greedy.apiaries), layers)
    assert deb_better(greedy.score, score_apiaries([], layers))
    assert 1 <= len(greedy.apiaries) <= N_MAX


def test_greedy_apiaries_follow_the_grid_and_hive_steps(greedy) -> None:
    allowed_hives = set(range(GREEDY_HIVES_STEP, C_MAX + 1, GREEDY_HIVES_STEP))
    for apiary in greedy.apiaries:
        row, col = cell(apiary)
        assert row % GREEDY_GRID_STEP == 0 and col % GREEDY_GRID_STEP == 0
        assert apiary.hives in allowed_hives


def test_greedy_each_step_improves(layers: EvalLayers, greedy) -> None:
    prefixes = [
        score_apiaries(list(greedy.apiaries[:k]), layers) for k in range(len(greedy.apiaries) + 1)
    ]
    assert all(deb_better(b, a) for a, b in zip(prefixes, prefixes[1:], strict=False))


def test_greedy_respects_the_budget(layers: EvalLayers) -> None:
    result = greedy_search(layers, budget=SMALL_BUDGET)
    assert result.evaluations <= SMALL_BUDGET
    full = greedy_search(layers)
    assert 0 < full.evaluations <= 30_000
