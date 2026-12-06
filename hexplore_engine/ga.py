"""Real-coded genetic algorithm (docs/02-tecnico.md §5.6; D5, D7, D20).

Chromosome: ``N_MAX`` slots of ``(x_m, y_m, hives)`` -> 36 real genes. A slot is active
when its hives round (half up) to at least 1.

Per generation: tournament selection with Deb's rules, slot alignment + BLX-alpha
crossover, Gaussian mutation plus switching slots off/on, repair, generational
replacement with elitism. Stops on patience, ``MAX_GENERATIONS`` or ``TIMEOUT_S``.
All randomness comes from ``ga_rng(seed, run)``; the clock only measures time.
"""

import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from hexplore_engine.config import (
    BLX_ALPHA,
    C_MAX,
    ELITE,
    EVAL_CELL_M,
    EVAL_N,
    IMPROVEMENT_EPS,
    INIT_ACTIVE_RANGE,
    INIT_HIVES_RANGE,
    MAP_SIZE_M,
    MAX_GENERATIONS,
    N_MAX,
    P_CROSSOVER,
    P_SWITCH_OFF,
    P_SWITCH_ON,
    PATIENCE,
    POP_SIZE,
    SIGMA_HIVES,
    SIGMA_XY_M,
    TIMEOUT_S,
    TOURNAMENT_K,
)
from hexplore_engine.fitness import (
    CHROMOSOME_LENGTH,
    GENES_PER_SLOT,
    Score,
    deb_better,
    decode,
    score_apiaries,
    sort_key,
)
from hexplore_engine.layers import EvalLayers
from hexplore_engine.model import Apiary
from hexplore_engine.rng import ga_rng
from hexplore_engine.selection import greedy_matching, top_distinct

MAX_COORD_M = MAP_SIZE_M - 1e-6
INACTIVE_HIVES_MAX = 0.49  # §5.6: inactive slots start with hives in [0, 0.49]
MUTATION_PROBABILITY = 1.0 / CHROMOSOME_LENGTH  # per gene, §5.6
_SIGMAS = np.tile([SIGMA_XY_M, SIGMA_XY_M, SIGMA_HIVES], N_MAX)
_NOT_BOTH_ACTIVE_PENALTY = 1e9  # pushes active-active pairs first in the alignment

StopReason = str  # "patience" | "max_generations" | "timeout" | "budget" (experiments only)


@dataclass(frozen=True, eq=False)  # genes are arrays: compare by identity
class Individual:
    genes: np.ndarray
    apiaries: tuple[Apiary, ...]
    score: Score


@dataclass
class History:
    generation: list[int] = field(default_factory=list)
    best: list[float] = field(default_factory=list)
    mean: list[float] = field(default_factory=list)
    worst: list[float] = field(default_factory=list)
    feasible_ratio: list[float] = field(default_factory=list)
    best_changes: list[tuple[int, tuple[Apiary, ...]]] = field(default_factory=list)


@dataclass(frozen=True)
class GAResult:
    seed: int
    generations_run: int
    stop_reason: StopReason
    elapsed_ms: int
    evaluations: int
    history: History
    unique_individuals: int  # distinct decoded configurations seen in the run
    top: tuple[Individual, ...]  # up to TOP_K distinct configurations (D21)


# --- Chromosome helpers -------------------------------------------------------------


def active_mask(slots: np.ndarray) -> np.ndarray:
    """Active slots of a ``(N_MAX, 3)`` array: ``floor(hives + 0.5) >= 1`` (D19)."""
    return np.floor(slots[:, 2] + 0.5) >= 1


def repair(genes: np.ndarray) -> np.ndarray:
    """Clip coordinates to the map and hives to [0, C_MAX] (in place)."""
    slots = genes.reshape(N_MAX, GENES_PER_SLOT)
    np.clip(slots[:, :2], 0.0, MAX_COORD_M, out=slots[:, :2])
    np.clip(slots[:, 2], 0.0, C_MAX, out=slots[:, 2])
    return genes


def _random_allowed_position(rng: np.random.Generator, allowed: np.ndarray) -> tuple[float, float]:
    """Uniform point inside a random non-prohibited evaluation cell."""
    row, col = divmod(int(allowed[rng.integers(allowed.size)]), EVAL_N)
    offset_y, offset_x = rng.random(2)
    return (col + offset_x) * EVAL_CELL_M, (row + offset_y) * EVAL_CELL_M


def random_individual_genes(rng: np.random.Generator, allowed: np.ndarray) -> np.ndarray:
    """Initial chromosome (§5.6, D20 point 1)."""
    slots = np.empty((N_MAX, GENES_PER_SLOT))
    low, high = INIT_ACTIVE_RANGE
    n_active = int(rng.integers(low, high + 1))
    active = rng.choice(N_MAX, size=n_active, replace=False)
    is_active = np.zeros(N_MAX, dtype=bool)
    is_active[active] = True
    for slot in range(N_MAX):
        if is_active[slot]:
            x_m, y_m = _random_allowed_position(rng, allowed)
            hives = rng.uniform(*INIT_HIVES_RANGE)
        else:
            x_m, y_m = rng.uniform(0.0, MAP_SIZE_M, size=2)
            hives = rng.uniform(0.0, INACTIVE_HIVES_MAX)
        slots[slot] = (x_m, y_m, hives)
    return repair(slots.ravel())


def align(parent_a: np.ndarray, parent_b: np.ndarray) -> np.ndarray:
    """Reorder the slots of ``parent_b`` to match ``parent_a`` by proximity (D20 point 3)."""
    a = parent_a.reshape(N_MAX, GENES_PER_SLOT)
    b = parent_b.reshape(N_MAX, GENES_PER_SLOT)
    distance = np.hypot(a[:, None, 0] - b[None, :, 0], a[:, None, 1] - b[None, :, 1])
    both_active = active_mask(a)[:, None] & active_mask(b)[None, :]
    cost = distance + np.where(both_active, 0.0, _NOT_BOTH_ACTIVE_PENALTY)
    aligned = np.empty_like(b)
    for i, j in greedy_matching(cost):
        aligned[i] = b[j]
    return aligned.ravel()


def blx_alpha(
    rng: np.random.Generator, parent_a: np.ndarray, parent_b: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Two independent BLX-alpha children, gene by gene."""
    low = np.minimum(parent_a, parent_b)
    high = np.maximum(parent_a, parent_b)
    spread = (high - low) * BLX_ALPHA
    lower, upper = low - spread, high + spread
    first = lower + rng.random(CHROMOSOME_LENGTH) * (upper - lower)
    second = lower + rng.random(CHROMOSOME_LENGTH) * (upper - lower)
    return first, second


def mutate(rng: np.random.Generator, genes: np.ndarray, allowed: np.ndarray) -> np.ndarray:
    """Gaussian mutation per gene, then switch a slot off and/or on (§5.6); in place."""
    hit = rng.random(CHROMOSOME_LENGTH) < MUTATION_PROBABILITY
    if hit.any():
        genes[hit] += rng.normal(0.0, _SIGMAS[hit])
    slots = genes.reshape(N_MAX, GENES_PER_SLOT)
    if rng.random() < P_SWITCH_OFF:
        active = np.flatnonzero(active_mask(slots))
        if active.size:
            slots[active[rng.integers(active.size)], 2] = 0.0
    if rng.random() < P_SWITCH_ON:
        inactive = np.flatnonzero(~active_mask(slots))
        if inactive.size:
            slot = inactive[rng.integers(inactive.size)]
            x_m, y_m = _random_allowed_position(rng, allowed)
            slots[slot] = (x_m, y_m, rng.uniform(*INIT_HIVES_RANGE))
    return repair(genes)


def tournament(rng: np.random.Generator, population: list[Individual]) -> Individual:
    """Deb tournament of ``TOURNAMENT_K`` distinct individuals; ties keep the first drawn."""
    picks = rng.choice(len(population), size=TOURNAMENT_K, replace=False)
    winner = population[int(picks[0])]
    for index in picks[1:]:
        challenger = population[int(index)]
        if deb_better(challenger.score, winner.score):
            winner = challenger
    return winner


def _key(apiaries: tuple[Apiary, ...]) -> tuple:
    """Identity of a decoded configuration, independent of slot order."""
    return tuple(sorted((a.x_m, a.y_m, a.hives) for a in apiaries))


def _improved(new: Score, reference: Score) -> bool:
    """D20 point 5."""
    if new.feasible and not reference.feasible:
        return True
    if not new.feasible and not reference.feasible:
        return reference.violation - new.violation > IMPROVEMENT_EPS
    if new.feasible and reference.feasible:
        return new.fitness - reference.fitness > IMPROVEMENT_EPS
    return False


# --- Main loop ------------------------------------------------------------------------


def run_ga(
    seed: int,
    layers: EvalLayers,
    run: int | None = None,
    max_evaluations: int | None = None,
    clock: Callable[[], float] = time.perf_counter,
    timeout_s: float | None = TIMEOUT_S,
) -> GAResult:
    """Run the GA on a map's layers. ``run`` selects the experimental stream (§5.1).

    Experiments pass ``max_evaluations=EVAL_BUDGET`` and ``timeout_s=None`` so that a
    busy machine cannot cut a run short (D60); the API keeps the defaults.
    """
    start = clock()
    rng = ga_rng(seed, run)
    allowed = np.flatnonzero(~layers.prohibited.ravel())
    if allowed.size == 0:
        raise ValueError("the map has no cell where an apiary is allowed")

    evaluations = 0

    def make(genes: np.ndarray) -> Individual:
        nonlocal evaluations
        apiaries = tuple(decode(genes))
        evaluations += 1
        return Individual(
            genes=genes, apiaries=apiaries, score=score_apiaries(list(apiaries), layers)
        )

    population = [make(random_individual_genes(rng, allowed)) for _ in range(POP_SIZE)]

    history = History()
    archive: dict[tuple, Individual] = {}

    def record(generation: int, ranked: list[Individual]) -> None:
        fitness_values = [ind.score.fitness for ind in ranked]
        history.generation.append(generation)
        history.best.append(ranked[0].score.fitness)
        history.mean.append(float(np.mean(fitness_values)))
        history.worst.append(float(np.min(fitness_values)))
        history.feasible_ratio.append(sum(ind.score.feasible for ind in ranked) / len(ranked))
        best_apiaries = ranked[0].apiaries
        if not history.best_changes or _key(history.best_changes[-1][1]) != _key(best_apiaries):
            history.best_changes.append((generation, best_apiaries))
        for ind in ranked:
            archive.setdefault(_key(ind.apiaries), ind)

    def rank(individuals: list[Individual]) -> list[Individual]:
        return sorted(individuals, key=lambda ind: sort_key(ind.score), reverse=True)

    ranked = rank(population)
    record(0, ranked)
    reference = ranked[0].score
    stall = 0
    generation = 0
    stop_reason: StopReason = "max_generations"

    while generation < MAX_GENERATIONS:
        if timeout_s is not None and clock() - start >= timeout_s:
            stop_reason = "timeout"
            break
        children_needed = POP_SIZE - ELITE
        if max_evaluations is not None and evaluations + children_needed > max_evaluations:
            stop_reason = "budget"
            break

        next_population = ranked[:ELITE]  # elites keep their score: no re-evaluation
        offspring: list[np.ndarray] = []
        while len(offspring) < children_needed:
            parent_a = tournament(rng, ranked).genes
            parent_b = tournament(rng, ranked).genes
            if rng.random() < P_CROSSOVER:
                child_a, child_b = blx_alpha(rng, parent_a, align(parent_a, parent_b))
            else:
                child_a, child_b = parent_a.copy(), parent_b.copy()
            offspring.append(mutate(rng, child_a, allowed))
            if len(offspring) < children_needed:
                offspring.append(mutate(rng, child_b, allowed))
        next_population += [make(genes) for genes in offspring]

        generation += 1
        ranked = rank(next_population)
        record(generation, ranked)

        if _improved(ranked[0].score, reference):
            reference = ranked[0].score
            stall = 0
        else:
            stall += 1
            if stall >= PATIENCE:
                stop_reason = "patience"
                break

    ordered = rank(list(archive.values()))  # every unique individual of the run (D21)
    return GAResult(
        seed=seed,
        generations_run=generation,
        stop_reason=stop_reason,
        elapsed_ms=int(math.floor((clock() - start) * 1000)),
        evaluations=evaluations,
        history=history,
        unique_individuals=len(ordered),
        top=tuple(top_distinct(ordered)),
    )
