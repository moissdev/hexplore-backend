"""Seed derivation (docs/02-tecnico.md §5.1)."""

import numpy as np
import pytest

from hexplore_engine.config import SEED_MAX, SEED_MIN
from hexplore_engine.rng import baseline_rng, ga_rng, map_rng, validate_seed


def draw(rng: np.random.Generator) -> np.ndarray:
    return rng.random(8)


@pytest.mark.parametrize("seed", [SEED_MIN, 1, 4821, SEED_MAX])
def test_validate_seed_accepts_domain(seed: int) -> None:
    assert validate_seed(seed) == seed


def test_validate_seed_accepts_numpy_integers() -> None:
    assert validate_seed(np.int64(7)) == 7
    assert type(validate_seed(np.int64(7))) is int


@pytest.mark.parametrize("seed", [SEED_MIN - 1, SEED_MAX + 1, -5])
def test_validate_seed_rejects_out_of_range(seed: int) -> None:
    with pytest.raises(ValueError):
        validate_seed(seed)


@pytest.mark.parametrize("seed", [True, 1.0, "3", None])
def test_validate_seed_rejects_non_integers(seed: object) -> None:
    with pytest.raises(TypeError):
        validate_seed(seed)  # type: ignore[arg-type]


def test_streams_match_the_documented_seed_sequences() -> None:
    def reference(*entropy: int) -> np.ndarray:
        return draw(np.random.default_rng(np.random.SeedSequence(list(entropy))))

    np.testing.assert_array_equal(draw(map_rng(4821, 0)), reference(4821, 0, 0))
    np.testing.assert_array_equal(draw(map_rng(4821, 3)), reference(4821, 0, 3))
    np.testing.assert_array_equal(draw(ga_rng(4821)), reference(4821, 1))
    np.testing.assert_array_equal(draw(ga_rng(4821, run=5)), reference(4821, 1, 5))
    np.testing.assert_array_equal(draw(baseline_rng(4821, 2)), reference(4821, 2, 2))


def test_same_inputs_give_same_stream() -> None:
    np.testing.assert_array_equal(draw(map_rng(10, 1)), draw(map_rng(10, 1)))
    np.testing.assert_array_equal(draw(ga_rng(10)), draw(ga_rng(10)))


def test_streams_are_independent() -> None:
    samples = [
        draw(map_rng(10, 0)),
        draw(map_rng(10, 1)),
        draw(map_rng(11, 0)),
        draw(ga_rng(10)),
        draw(ga_rng(10, run=1)),
        draw(baseline_rng(10, 0)),
    ]
    for i in range(len(samples)):
        for j in range(i + 1, len(samples)):
            assert not np.array_equal(samples[i], samples[j]), (i, j)


def test_experimental_run_zero_reproduces_normal_ga_run() -> None:
    # NumPy pads SeedSequence entropy with zeros, so [seed, 1] and [seed, 1, 0] are the
    # same stream. With §5.1 as written, experimental run 0 equals the web run of the seed.
    np.testing.assert_array_equal(draw(ga_rng(10)), draw(ga_rng(10, run=0)))


@pytest.mark.parametrize("bad", [-1, True, 1.5])
def test_attempt_and_run_indices_are_validated(bad: object) -> None:
    with pytest.raises((ValueError, TypeError)):
        map_rng(10, bad)  # type: ignore[arg-type]
    with pytest.raises((ValueError, TypeError)):
        ga_rng(10, run=bad)  # type: ignore[arg-type]
    with pytest.raises((ValueError, TypeError)):
        baseline_rng(10, bad)  # type: ignore[arg-type]


def test_generators_reject_invalid_seed() -> None:
    with pytest.raises(ValueError):
        map_rng(SEED_MAX + 1, 0)
    with pytest.raises(ValueError):
        ga_rng(-1)
