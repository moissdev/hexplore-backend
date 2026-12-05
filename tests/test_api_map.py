"""Contract tests for GET /api/map (docs/02-tecnico.md §6.3, §6.5; D17)."""

import base64

import numpy as np
import pytest
from fastapi.testclient import TestClient

import hexplore_api.routes as routes
from app import app
from hexplore_engine.config import ENGINE_VERSION, FINE_CELL_M, FINE_N, SEED_MAX, ZONES
from hexplore_engine.mapgen import MapGenerationError, generate_map
from hexplore_engine.serialize import decode_grid, encode_grid

client = TestClient(app)
SEED = 4821


@pytest.fixture(scope="module")
def response():
    return client.get("/api/map", params={"seed": SEED, "v": ENGINE_VERSION})


def test_status_and_cache_header(response) -> None:
    assert response.status_code == 200
    assert response.headers["cache-control"] == "public, s-maxage=31536000, immutable"
    assert response.headers["content-type"].startswith("application/json")


def test_top_level_shape(response) -> None:
    body = response.json()
    assert set(body) == {"seed", "engine_version", "grid", "zones", "towns", "stats"}
    assert body["seed"] == SEED
    assert body["engine_version"] == ENGINE_VERSION


def test_grid_payload(response) -> None:
    grid = response.json()["grid"]
    assert set(grid) == {"width", "height", "cell_m", "encoding", "data"}
    assert (grid["width"], grid["height"], grid["cell_m"]) == (FINE_N, FINE_N, FINE_CELL_M)
    assert grid["encoding"] == "base64-uint8-rowmajor"
    decoded = decode_grid(grid)
    np.testing.assert_array_equal(decoded, generate_map(SEED).grid)


def test_zones_towns_and_stats(response) -> None:
    body = response.json()
    assert body["zones"] == [{"code": c, "key": ZONES[c][0]} for c in sorted(ZONES)]
    expected_towns = [{"x_m": t.x_m, "y_m": t.y_m} for t in generate_map(SEED).towns]
    assert body["towns"] == expected_towns
    stats = body["stats"]
    assert set(stats) == {"proportions", "attempts"}
    assert set(stats["proportions"]) == {key for key, *_ in ZONES.values()}
    assert sum(stats["proportions"].values()) == pytest.approx(1.0)
    assert stats["attempts"] >= 1


def test_v_is_optional_and_not_validated() -> None:
    without_v = client.get("/api/map", params={"seed": SEED})
    old_v = client.get("/api/map", params={"seed": SEED, "v": "0.0.1-old"})
    assert without_v.status_code == old_v.status_code == 200
    assert without_v.json() == old_v.json()


def test_same_seed_same_body() -> None:
    a = client.get("/api/map", params={"seed": 7}).json()
    b = client.get("/api/map", params={"seed": 7}).json()
    assert a == b


@pytest.mark.parametrize(
    "params",
    [{}, {"seed": -1}, {"seed": SEED_MAX + 1}, {"seed": "abc"}, {"seed": "1.5"}],
)
def test_invalid_seed_returns_422(params: dict) -> None:
    assert client.get("/api/map", params=params).status_code == 422


def test_boundary_seeds_are_accepted() -> None:
    assert client.get("/api/map", params={"seed": 0}).status_code == 200
    assert client.get("/api/map", params={"seed": SEED_MAX}).status_code == 200


def test_map_generation_failure_returns_contract_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(seed: int):
        raise MapGenerationError(f"seed {seed}: internal details that must not leak")

    monkeypatch.setattr(routes, "generate_map", fail)
    routes.prepared_map.cache_clear()  # the map of seed 3 may already be cached
    response = client.get("/api/map", params={"seed": 3})
    assert response.status_code == 500
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "MAP_GENERATION_FAILED"
    assert "internal details" not in response.text
    assert "cache-control" not in response.headers  # errors must not be cached forever


def test_encode_grid_round_trip_and_row_major() -> None:
    values = np.arange(6, dtype=np.uint8).reshape(2, 3)
    payload = encode_grid(values)
    assert (payload["width"], payload["height"]) == (3, 2)
    np.testing.assert_array_equal(decode_grid(payload), values)
    # index = row * width + column; row 0 first (north)
    raw = np.frombuffer(base64.b64decode(payload["data"]), dtype=np.uint8)
    assert raw[1 * 3 + 2] == values[1, 2]


def test_encode_grid_rejects_non_uint8() -> None:
    with pytest.raises(ValueError):
        encode_grid(np.zeros((2, 2), dtype=np.int32))
