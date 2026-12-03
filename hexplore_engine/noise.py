"""Vectorized fractal Perlin noise (docs/02-tecnico.md §5.2, step 1).

Gradient noise on a square lattice with random unit gradients drawn from the caller's
generator, quintic fade and bilinear blending. Sample points are cell centres, so a
grid of ``shape`` cells of ``cell_m`` metres covers ``shape * cell_m`` metres.
"""

import numpy as np

from hexplore_engine.config import NOISE_LACUNARITY, NOISE_OCTAVES, NOISE_PERSISTENCE


def _fade(t: np.ndarray) -> np.ndarray:
    """Quintic interpolant 6t^5 - 15t^4 + 10t^3 (zero first and second derivatives at 0 and 1)."""
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def _check_shape(shape: tuple[int, int]) -> tuple[int, int]:
    rows, cols = (int(n) for n in shape)
    if rows < 1 or cols < 1:
        raise ValueError(f"shape must be positive, got {shape}")
    return rows, cols


def perlin(
    shape: tuple[int, int], cell_m: float, scale_m: float, rng: np.random.Generator
) -> np.ndarray:
    """Single-octave Perlin noise with lattice spacing ``scale_m`` metres.

    Values lie in [-sqrt(0.5), sqrt(0.5)]. The lattice is shifted by a random offset so
    that the lattice points (where the noise is 0) do not line up across octaves.
    """
    rows, cols = _check_shape(shape)
    if cell_m <= 0 or scale_m <= 0:
        raise ValueError("cell_m and scale_m must be positive")

    offset_y, offset_x = rng.random(2)
    ys = (np.arange(rows) + 0.5) * (cell_m / scale_m) + offset_y
    xs = (np.arange(cols) + 0.5) * (cell_m / scale_m) + offset_x

    lattice_rows = int(np.floor(ys[-1])) + 2
    lattice_cols = int(np.floor(xs[-1])) + 2
    angles = rng.uniform(0.0, 2.0 * np.pi, size=(lattice_rows, lattice_cols))
    grad_y, grad_x = np.sin(angles), np.cos(angles)

    y0 = np.floor(ys).astype(np.intp)
    x0 = np.floor(xs).astype(np.intp)
    fy = (ys - y0)[:, None]  # (rows, 1)
    fx = (xs - x0)[None, :]  # (1, cols)
    r0, r1 = y0[:, None], y0[:, None] + 1
    c0, c1 = x0[None, :], x0[None, :] + 1

    def corner(r: np.ndarray, c: np.ndarray, dy: np.ndarray, dx: np.ndarray) -> np.ndarray:
        return grad_y[r, c] * dy + grad_x[r, c] * dx

    n00 = corner(r0, c0, fy, fx)
    n01 = corner(r0, c1, fy, fx - 1.0)
    n10 = corner(r1, c0, fy - 1.0, fx)
    n11 = corner(r1, c1, fy - 1.0, fx - 1.0)

    u = _fade(fx)
    v = _fade(fy)
    top = n00 + u * (n01 - n00)
    bottom = n10 + u * (n11 - n10)
    return top + v * (bottom - top)


def fractal_noise(
    shape: tuple[int, int],
    cell_m: float,
    base_scale_m: float,
    rng: np.random.Generator,
    octaves: int = NOISE_OCTAVES,
    persistence: float = NOISE_PERSISTENCE,
    lacunarity: float = NOISE_LACUNARITY,
) -> np.ndarray:
    """Sum of ``octaves`` Perlin layers, normalized to [0, 1].

    Octave ``o`` uses lattice spacing ``base_scale_m / lacunarity**o`` and amplitude
    ``persistence**o``. A constant field (degenerate case) is returned as zeros.
    """
    if octaves < 1:
        raise ValueError(f"octaves must be >= 1, got {octaves}")
    if not 0.0 < persistence <= 1.0:
        raise ValueError(f"persistence must be in (0, 1], got {persistence}")
    if lacunarity <= 1.0:
        raise ValueError(f"lacunarity must be > 1, got {lacunarity}")

    rows, cols = _check_shape(shape)
    total = np.zeros((rows, cols))
    amplitude = 1.0
    scale_m = float(base_scale_m)
    for _ in range(octaves):
        total += amplitude * perlin((rows, cols), cell_m, scale_m, rng)
        amplitude *= persistence
        scale_m /= lacunarity

    low, high = total.min(), total.max()
    if high - low <= np.finfo(float).eps:
        return np.zeros_like(total)
    return (total - low) / (high - low)
