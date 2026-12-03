"""Seed derivation (docs/02-tecnico.md §5.1).

One user seed drives every random stream of the engine. Each stream comes from its own
``SeedSequence`` so that, for example, retrying the map generator never shifts the
genetic algorithm. The engine must never use the global ``np.random`` state, the
standard library ``random`` module or the system clock.
"""

import numbers

import numpy as np

from hexplore_engine.config import SEED_MAX, SEED_MIN

# First entropy word after the seed: identifies the stream family (§5.1).
_STREAM_MAP = 0
_STREAM_GA = 1
_STREAM_BASELINE = 2


def _as_int(value: object, name: str) -> int:
    """Return ``value`` as ``int``; reject bools, floats and non-numbers."""
    if isinstance(value, bool) or not isinstance(value, numbers.Integral):
        raise TypeError(f"{name} must be an integer, got {type(value).__name__}")
    return int(value)


def _index(value: object, name: str) -> int:
    index = _as_int(value, name)
    if index < 0:
        raise ValueError(f"{name} must be >= 0, got {index}")
    return index


def validate_seed(seed: object) -> int:
    """Return the seed as ``int`` if it lies in [SEED_MIN, SEED_MAX]."""
    value = _as_int(seed, "seed")
    if not SEED_MIN <= value <= SEED_MAX:
        raise ValueError(f"seed must be in [{SEED_MIN}, {SEED_MAX}], got {value}")
    return value


def _generator(*entropy: int) -> np.random.Generator:
    return np.random.default_rng(np.random.SeedSequence(list(entropy)))


def map_rng(seed: int, attempt: int) -> np.random.Generator:
    """Generator for map attempt ``attempt`` (0, 1, 2...): ``SeedSequence([seed, 0, attempt])``."""
    return _generator(validate_seed(seed), _STREAM_MAP, _index(attempt, "attempt"))


def ga_rng(seed: int, run: int | None = None) -> np.random.Generator:
    """Generator for the genetic algorithm.

    Normal use (``run=None``): ``SeedSequence([seed, 1])``.
    Experimental run ``k``: ``SeedSequence([seed, 1, k])``.
    """
    value = validate_seed(seed)
    if run is None:
        return _generator(value, _STREAM_GA)
    return _generator(value, _STREAM_GA, _index(run, "run"))


def baseline_rng(seed: int, run: int) -> np.random.Generator:
    """Generator for baseline run ``k`` (random search, greedy): ``SeedSequence([seed, 2, k])``."""
    return _generator(validate_seed(seed), _STREAM_BASELINE, _index(run, "run"))
