"""Top-3 distinct selection (docs/02-tecnico.md §5.7; D20, D21)."""

from dataclasses import dataclass

import numpy as np

from hexplore_engine.config import DUPLICATE_DISTANCE_M
from hexplore_engine.model import Apiary
from hexplore_engine.selection import greedy_matching, is_duplicate, top_distinct


@dataclass
class Entry:
    name: str
    apiaries: tuple[Apiary, ...]


def config(*points: tuple[float, float], hives: int = 20) -> tuple[Apiary, ...]:
    return tuple(Apiary(x, y, hives) for x, y in points)


def test_greedy_matching_takes_cheapest_pairs_first() -> None:
    cost = np.array([[1.0, 0.5], [0.2, 9.0]])
    assert sorted(greedy_matching(cost)) == [(0, 1), (1, 0)]


def test_greedy_matching_is_deterministic_on_ties() -> None:
    assert greedy_matching(np.zeros((3, 3))) == [(0, 0), (1, 1), (2, 2)]


def test_greedy_matching_on_rectangular_cost() -> None:
    pairs = greedy_matching(np.array([[3.0, 1.0, 2.0]]))
    assert pairs == [(0, 1)]


def test_duplicate_requires_same_count_and_close_pairs() -> None:
    a = config((1_000, 1_000), (8_000, 8_000))
    b = config((8_500, 8_200), (1_300, 900))  # other order, every pair < 1 km
    assert is_duplicate(a, b)
    assert is_duplicate(b, a)
    assert not is_duplicate(a, config((1_000, 1_000)))  # different count
    far = config((1_000, 1_000), (8_000, 8_000 + DUPLICATE_DISTANCE_M))  # exactly 1 km
    assert not is_duplicate(a, far)


def test_duplicate_ignores_hive_counts() -> None:
    assert is_duplicate(config((5_000, 5_000), hives=10), config((5_100, 5_000), hives=60))


def test_empty_configurations_are_duplicates() -> None:
    assert is_duplicate((), ())


def test_top_distinct_skips_duplicates_and_keeps_order() -> None:
    entries = [
        Entry("best", config((1_000, 1_000))),
        Entry("dup of best", config((1_200, 1_100))),
        Entry("second", config((9_000, 9_000))),
        Entry("dup of second", config((9_000, 9_500))),
        Entry("third", config((1_000, 1_000), (15_000, 15_000))),
        Entry("fourth", config((18_000, 2_000))),
    ]
    assert [e.name for e in top_distinct(entries)] == ["best", "second", "third"]


def test_top_distinct_returns_what_exists() -> None:
    entries = [Entry("a", config((1_000, 1_000))), Entry("b", config((1_100, 1_000)))]
    assert [e.name for e in top_distinct(entries)] == ["a"]
    assert top_distinct([]) == []
