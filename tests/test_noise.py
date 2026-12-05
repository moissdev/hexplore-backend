"""Fractal Perlin noise (docs/02-tecnico.md §5.2 step 1, §8.1)."""

import numpy as np
import pytest

from hexplore_engine.config import FINE_CELL_M, FINE_N
from hexplore_engine.noise import fractal_noise, perlin

SHAPE = (FINE_N, FINE_N)
BASE_SCALE_M = 5_000.0


def rng(seed: int) -> np.random.Generator:
    return np.random.default_rng(seed)


def roughness(field: np.ndarray) -> float:
    """Mean absolute difference between horizontally and vertically adjacent cells."""
    return float(
        (np.abs(np.diff(field, axis=0)).mean() + np.abs(np.diff(field, axis=1)).mean()) / 2
    )


def test_same_seed_gives_identical_field() -> None:
    a = fractal_noise(SHAPE, FINE_CELL_M, BASE_SCALE_M, rng(7))
    b = fractal_noise(SHAPE, FINE_CELL_M, BASE_SCALE_M, rng(7))
    assert a.tobytes() == b.tobytes()


def test_different_seeds_give_different_fields() -> None:
    a = fractal_noise(SHAPE, FINE_CELL_M, BASE_SCALE_M, rng(7))
    b = fractal_noise(SHAPE, FINE_CELL_M, BASE_SCALE_M, rng(8))
    assert not np.array_equal(a, b)


def test_fractal_noise_shape_and_range() -> None:
    field = fractal_noise((150, 200), FINE_CELL_M, BASE_SCALE_M, rng(1))
    assert field.shape == (150, 200)
    assert field.dtype == np.float64
    assert field.min() == 0.0
    assert field.max() == 1.0
    assert np.isfinite(field).all()


def test_perlin_is_bounded() -> None:
    field = perlin(SHAPE, FINE_CELL_M, 1_000.0, rng(3))
    assert np.abs(field).max() <= np.sqrt(0.5) + 1e-12


def test_noise_is_smooth_compared_with_white_noise() -> None:
    field = fractal_noise(SHAPE, FINE_CELL_M, BASE_SCALE_M, rng(2))
    shuffled = rng(0).permutation(field.ravel()).reshape(field.shape)
    assert roughness(field) < 0.2 * roughness(shuffled)


def test_larger_scale_is_smoother() -> None:
    coarse = perlin(SHAPE, FINE_CELL_M, 6_000.0, rng(4))
    fine = perlin(SHAPE, FINE_CELL_M, 1_000.0, rng(4))
    assert roughness(coarse) < roughness(fine)


def test_octaves_add_detail() -> None:
    one = fractal_noise(SHAPE, FINE_CELL_M, BASE_SCALE_M, rng(5), octaves=1)
    four = fractal_noise(SHAPE, FINE_CELL_M, BASE_SCALE_M, rng(5), octaves=4)
    assert roughness(four) > roughness(one)


def test_noise_uses_only_the_given_generator() -> None:
    # The global NumPy state must not influence the result.
    np.random.seed(0)  # noqa: NPY002 - deliberately perturbs the legacy global state
    a = fractal_noise(SHAPE, FINE_CELL_M, BASE_SCALE_M, rng(9))
    np.random.seed(1)  # noqa: NPY002 - deliberately perturbs the legacy global state
    b = fractal_noise(SHAPE, FINE_CELL_M, BASE_SCALE_M, rng(9))
    assert a.tobytes() == b.tobytes()


@pytest.mark.parametrize(
    "kwargs",
    [
        {"octaves": 0},
        {"persistence": 0.0},
        {"persistence": 1.5},
        {"lacunarity": 1.0},
    ],
)
def test_fractal_noise_rejects_invalid_parameters(kwargs: dict) -> None:
    with pytest.raises(ValueError):
        fractal_noise(SHAPE, FINE_CELL_M, BASE_SCALE_M, rng(0), **kwargs)


@pytest.mark.parametrize(
    "args", [((0, 10), 100.0, 1_000.0), ((10, 10), 0.0, 1_000.0), ((10, 10), 100.0, -1.0)]
)
def test_perlin_rejects_invalid_arguments(args: tuple) -> None:
    with pytest.raises(ValueError):
        perlin(*args, rng(0))
