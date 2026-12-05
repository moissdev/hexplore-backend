"""Constraint violation, fitness and Deb's comparator (docs/02-tecnico.md §5.5;
01-propuesta.md §8; D19).

violation = (active apiaries in prohibited cells) + max(0, overload - S_MAX) / S_MAX
fitness   = w_b * max(0, profit) / B_ref + w_e * (1 - exposure)
          + w_a * (1 - min(1, access / d_ref)) + w_c * (1 - competition)

With no active apiaries both fitness and violation are 0 (D7).
"""

from dataclasses import dataclass

import numpy as np

from hexplore_engine.config import (
    D_REF_M,
    N_MAX,
    S_MAX,
    W_ACCESS,
    W_COMPETITION,
    W_EXPOSURE,
    W_PROFIT,
)
from hexplore_engine.layers import EvalLayers
from hexplore_engine.model import Apiary, Evaluation, evaluate, round_hives

GENES_PER_SLOT = 3  # x, y, hives
CHROMOSOME_LENGTH = N_MAX * GENES_PER_SLOT  # 36


@dataclass(frozen=True)
class Score:
    """Evaluation of one chromosome, ready for selection."""

    evaluation: Evaluation
    violation: float
    fitness: float

    @property
    def feasible(self) -> bool:
        return self.violation == 0.0


def decode(chromosome: np.ndarray) -> list[Apiary]:
    """Active apiaries of a 36-gene chromosome (slots with ``round(hives) >= 1``)."""
    genes = np.asarray(chromosome, dtype=float)
    if genes.shape != (CHROMOSOME_LENGTH,):
        raise ValueError(f"chromosome must have {CHROMOSOME_LENGTH} genes, got {genes.shape}")
    apiaries = []
    for x_m, y_m, hives in genes.reshape(N_MAX, GENES_PER_SLOT):
        count = round_hives(float(hives))
        if count >= 1:
            apiaries.append(Apiary(x_m=float(x_m), y_m=float(y_m), hives=count))
    return apiaries


def violation(evaluation: Evaluation) -> float:
    if evaluation.active_apiaries == 0:
        return 0.0
    overload_excess = max(0.0, evaluation.overload - S_MAX) / S_MAX
    return float(evaluation.prohibited_apiaries) + overload_excess


def fitness(evaluation: Evaluation, b_ref: float) -> float:
    if evaluation.active_apiaries == 0:
        return 0.0
    profit_term = max(0.0, evaluation.net_profit_mxn) / b_ref if b_ref > 0 else 0.0
    access_term = 1.0 - min(1.0, evaluation.access_distance_m / D_REF_M)
    return (
        W_PROFIT * profit_term
        + W_EXPOSURE * (1.0 - evaluation.exposure)
        + W_ACCESS * access_term
        + W_COMPETITION * (1.0 - evaluation.competition)
    )


def score_apiaries(apiaries: list[Apiary], layers: EvalLayers) -> Score:
    evaluation = evaluate(apiaries, layers)
    return Score(
        evaluation=evaluation,
        violation=violation(evaluation),
        fitness=fitness(evaluation, layers.b_ref),
    )


def score_chromosome(chromosome: np.ndarray, layers: EvalLayers) -> Score:
    return score_apiaries(decode(chromosome), layers)


def deb_better(a: Score, b: Score) -> bool:
    """True if ``a`` is strictly better than ``b`` under Deb's rules."""
    if a.feasible != b.feasible:
        return a.feasible  # 1. feasible beats infeasible
    if not a.feasible:
        return a.violation < b.violation  # 2. lower violation among infeasible
    return a.fitness > b.fitness  # 3. higher fitness among feasible


def sort_key(score: Score) -> tuple[bool, float, float]:
    """Total order key; sort with ``reverse=True`` to put the best first."""
    return (score.feasible, -score.violation, score.fitness)
