"""Top-3 distinct configurations (docs/02-tecnico.md §5.7; D20).

From the archive sorted by Deb, take the first entry and then every next one that is
not a duplicate of an already chosen one. Duplicate = same number of active apiaries
and, after pairing them by proximity, every apiary within ``DUPLICATE_DISTANCE_M`` of
its counterpart. If there are fewer than three distinct entries, return those.
"""

from collections.abc import Sequence
from typing import Protocol

import numpy as np

from hexplore_engine.config import DUPLICATE_DISTANCE_M, TOP_K
from hexplore_engine.model import Apiary


class HasApiaries(Protocol):
    apiaries: tuple[Apiary, ...]


def greedy_matching(cost: np.ndarray) -> list[tuple[int, int]]:
    """Pair rows with columns, cheapest pair first, each row and column used once.

    Ties are broken by row, then column, so the result is deterministic.
    """
    rows, cols = cost.shape
    order = np.lexsort(
        (np.tile(np.arange(cols), rows), np.repeat(np.arange(rows), cols), cost.ravel())
    )
    used_rows = np.zeros(rows, dtype=bool)
    used_cols = np.zeros(cols, dtype=bool)
    pairs: list[tuple[int, int]] = []
    limit = min(rows, cols)
    for flat in order:
        i, j = divmod(int(flat), cols)
        if used_rows[i] or used_cols[j]:
            continue
        used_rows[i] = used_cols[j] = True
        pairs.append((i, j))
        if len(pairs) == limit:
            break
    return pairs


def positions(apiaries: Sequence[Apiary]) -> np.ndarray:
    return np.array([(a.x_m, a.y_m) for a in apiaries], dtype=float).reshape(-1, 2)


def is_duplicate(a: Sequence[Apiary], b: Sequence[Apiary]) -> bool:
    """Same number of apiaries and every paired apiary closer than 1 000 m."""
    if len(a) != len(b):
        return False
    if not a:
        return True
    pa, pb = positions(a), positions(b)
    distance = np.hypot(pa[:, None, 0] - pb[None, :, 0], pa[:, None, 1] - pb[None, :, 1])
    return all(distance[i, j] < DUPLICATE_DISTANCE_M for i, j in greedy_matching(distance))


def top_distinct[T: HasApiaries](entries: Sequence[T], k: int = TOP_K) -> list[T]:
    """First ``k`` non-duplicate entries of a list already sorted best first."""
    chosen: list[T] = []
    for entry in entries:
        if all(not is_duplicate(entry.apiaries, kept.apiaries) for kept in chosen):
            chosen.append(entry)
            if len(chosen) == k:
                break
    return chosen
