"""Reference methods for the experiments (docs/02-tecnico.md §5.8, §9; D60).

- Random search: ``budget`` chromosomes drawn with the GA's initial distribution (§5.6)
  from ``baseline_rng(seed, run)``; keeps the best one under Deb's rules.
- Greedy heuristic: deterministic. Candidates are the allowed evaluation cells of a
  sub-grid every ``GREEDY_GRID_STEP`` cells. Each step adds, with ``GREEDY_START_HIVES``
  hives, the candidate that is best under Deb's rules, then tunes its hives in
  {5, 10, ..., C_MAX}. Stops when adding an apiary no longer improves (Deb), at
  ``N_MAX`` apiaries or when the evaluation budget runs out.

Both return the same ``Score`` as the GA, so fitness is normalised by the map's
``B_alc`` in every method. Used only by ``scripts/run_experiments.py``, never by the API.
"""

from dataclasses import dataclass

import numpy as np

from hexplore_engine.config import (
    C_MAX,
    EVAL_BUDGET,
    EVAL_CELL_M,
    EVAL_N,
    GREEDY_GRID_STEP,
    GREEDY_HIVES_STEP,
    GREEDY_START_HIVES,
    N_MAX,
)
from hexplore_engine.fitness import Score, deb_better, decode, score_apiaries
from hexplore_engine.ga import random_individual_genes
from hexplore_engine.layers import EvalLayers
from hexplore_engine.model import Apiary
from hexplore_engine.rng import baseline_rng


@dataclass(frozen=True)
class BaselineResult:
    method: str  # "random" | "greedy"
    apiaries: tuple[Apiary, ...]
    score: Score
    evaluations: int


def _allowed_cells(layers: EvalLayers) -> np.ndarray:
    allowed = np.flatnonzero(~layers.prohibited.ravel())
    if allowed.size == 0:
        raise ValueError("the map has no cell where an apiary is allowed")
    return allowed


def random_search(
    seed: int, layers: EvalLayers, run: int, budget: int = EVAL_BUDGET
) -> BaselineResult:
    """Best of ``budget`` random chromosomes under Deb's rules (ties keep the first)."""
    if budget < 1:
        raise ValueError(f"budget must be >= 1, got {budget}")
    rng = baseline_rng(seed, run)
    allowed = _allowed_cells(layers)
    best_apiaries: tuple[Apiary, ...] = ()
    best_score: Score | None = None
    for _ in range(budget):
        apiaries = tuple(decode(random_individual_genes(rng, allowed)))
        score = score_apiaries(list(apiaries), layers)
        if best_score is None or deb_better(score, best_score):
            best_apiaries, best_score = apiaries, score
    return BaselineResult("random", best_apiaries, best_score, budget)


def greedy_candidates(layers: EvalLayers) -> list[tuple[float, float]]:
    """Centres of the allowed evaluation cells on the sub-grid (row-major order)."""
    return [
        ((col + 0.5) * EVAL_CELL_M, (row + 0.5) * EVAL_CELL_M)
        for row in range(0, EVAL_N, GREEDY_GRID_STEP)
        for col in range(0, EVAL_N, GREEDY_GRID_STEP)
        if not layers.prohibited[row, col]
    ]


def greedy_search(layers: EvalLayers, budget: int = EVAL_BUDGET) -> BaselineResult:
    """Deterministic greedy construction under Deb's rules (§5.8)."""
    if budget < 1:
        raise ValueError(f"budget must be >= 1, got {budget}")
    candidates = greedy_candidates(layers)
    if not candidates:
        raise ValueError("the map has no allowed greedy candidate")
    hive_steps = [h for h in range(GREEDY_HIVES_STEP, C_MAX + 1, GREEDY_HIVES_STEP)]
    hive_steps = [h for h in hive_steps if h != GREEDY_START_HIVES]  # already evaluated

    chosen: list[Apiary] = []
    current = score_apiaries([], layers)  # empty configuration: fitness 0, feasible (D7)
    evaluations = 0  # the empty configuration is the starting point, not a search step

    while len(chosen) < N_MAX and evaluations < budget:
        step_best: tuple[Score, Apiary] | None = None
        for x_m, y_m in candidates:
            if evaluations >= budget:
                break
            apiary = Apiary(x_m, y_m, GREEDY_START_HIVES)
            score = score_apiaries([*chosen, apiary], layers)
            evaluations += 1
            if step_best is None or deb_better(score, step_best[0]):
                step_best = (score, apiary)
        if step_best is None:
            break
        best_score, best_apiary = step_best
        for hives in hive_steps:
            if evaluations >= budget:
                break
            tuned = Apiary(best_apiary.x_m, best_apiary.y_m, hives)
            score = score_apiaries([*chosen, tuned], layers)
            evaluations += 1
            if deb_better(score, best_score):
                best_score, best_apiary = score, tuned
        if not deb_better(best_score, current):
            break
        chosen.append(best_apiary)
        current = best_score

    return BaselineResult("greedy", tuple(chosen), current, evaluations)
