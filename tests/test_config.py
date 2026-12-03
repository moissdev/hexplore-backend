"""Consistency checks for hexplore_engine.config (docs/02-tecnico.md §4).

They do not restate every value; they catch transcription errors by checking the
relations that the documents state between constants.
"""

import math

from hexplore_engine import config as c


def test_engine_version_is_semver() -> None:
    parts = c.ENGINE_VERSION.split(".")
    assert len(parts) == 3
    assert all(p.isdigit() for p in parts)


def test_seed_domain() -> None:
    assert c.SEED_MIN == 0
    assert c.SEED_MAX == 2_147_483_647


def test_grids_cover_the_same_territory() -> None:
    assert c.FINE_N * c.FINE_CELL_M == c.MAP_SIZE_M
    assert c.EVAL_N * c.EVAL_CELL_M == c.MAP_SIZE_M
    assert c.EVAL_CELL_M == c.EVAL_FACTOR * c.FINE_CELL_M
    assert c.FINE_N == c.EVAL_FACTOR * c.EVAL_N


def test_zone_catalog() -> None:
    assert sorted(c.ZONES) == list(range(8))
    keys = [zone[0] for zone in c.ZONES.values()]
    assert len(set(keys)) == len(keys)
    prohibited = {code for code, zone in c.ZONES.items() if zone[3]}
    assert prohibited == {5, 6, 7}
    risky = {code for code, zone in c.ZONES.items() if zone[2] > 0}
    assert risky == {3}
    for _key, potential, risk, _prohibited in c.ZONES.values():
        assert 0.0 <= potential <= 1.0
        assert 0.0 <= risk <= 1.0


def test_generator_targets_and_ranges() -> None:
    for low, high in c.VALID_RANGES.values():
        assert 0.0 < low < high < 1.0
    for zone in ("agua", "urbana", "cultivos"):
        low, high = c.VALID_RANGES[zone]
        assert low <= c.TARGETS[zone] <= high
    assert 0.0 < c.TARGETS["intensiva_de_cultivos"] < 1.0
    assert set(c.VEG_SPLIT) == {"selva", "matorral", "pastizal"}


def test_noise_parameters() -> None:
    assert c.NOISE_OCTAVES >= 1
    assert 0.0 < c.NOISE_PERSISTENCE < 1.0
    assert c.NOISE_LACUNARITY > 1.0


def test_flower_capacity_matches_per_hectare_value() -> None:
    hectares_per_eval_cell = (c.EVAL_CELL_M * c.EVAL_CELL_M) / 10_000
    assert math.isclose(c.K_MAX_KG_PER_EVAL_CELL / hectares_per_eval_cell, 0.15)


def test_profitability_threshold_from_proposal() -> None:
    # 01-propuesta.md §9.3: c_col / v = 17 kg (57 % of q).
    assert math.isclose(c.COST_HIVE_MXN / c.PRICE_MXN_KG, 17.0)
    assert round(c.COST_HIVE_MXN / c.PRICE_MXN_KG / c.Q_KG, 2) == 0.57


def test_foraging_kernel_fits_the_map() -> None:
    assert 0 < c.LAMBDA_M < c.R_M < c.MAP_SIZE_M


def test_fitness_weights_sum_to_one() -> None:
    weights = (c.W_PROFIT, c.W_EXPOSURE, c.W_ACCESS, c.W_COMPETITION)
    assert math.isclose(sum(weights), 1.0)


def test_genetic_algorithm_ranges() -> None:
    low, high = c.INIT_ACTIVE_RANGE
    assert 1 <= low <= high <= c.N_MAX
    low, high = c.INIT_HIVES_RANGE
    assert 1 <= low <= high <= c.C_MAX
    assert c.ELITE < c.POP_SIZE
    assert c.TOURNAMENT_K <= c.POP_SIZE
    assert c.PATIENCE < c.MAX_GENERATIONS
    assert 0.0 <= c.P_CROSSOVER <= 1.0
    assert c.TOP_K <= c.ARCHIVE_SIZE


def test_config_matches_canonical_document() -> None:
    """Every constant in the §4 code block of 02-tecnico.md equals the one in config.py."""
    import pathlib
    import re

    doc = (pathlib.Path(__file__).parents[1] / "docs" / "02-tecnico.md").read_text("utf-8")
    section = doc.split("## 4. Constantes canónicas", 1)[1]
    block = re.search(r"```python\n(.*?)```", section, re.DOTALL)
    assert block is not None
    documented: dict[str, object] = {}
    exec(block.group(1), {}, documented)  # trusted: canonical doc in this repository

    assert documented, "no constants parsed from §4"
    for name, value in documented.items():
        assert hasattr(c, name), f"{name} is documented in §4 but missing from config.py"
        assert getattr(c, name) == value, f"{name} differs from §4"

    public = {n for n in dir(c) if n.isupper()}
    assert public == set(documented), f"not in §4: {sorted(public - set(documented))}"
