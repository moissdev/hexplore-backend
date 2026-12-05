"""Contract tests for GET /api/run (docs/02-tecnico.md §6.4, §6.5, §8.1; D20, D22, D23).

Fast tests shrink the GA; the full run is a slow test.
"""

import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

import hexplore_api.routes as routes
from app import app
from hexplore_engine import ga
from hexplore_engine.config import ENGINE_VERSION, EVAL_N, HEATMAP_SCALE_MAX, SEED_MAX
from hexplore_engine.fitness import score_apiaries
from hexplore_engine.mapgen import MapGenerationError
from hexplore_engine.model import Apiary, evaluate_detailed
from hexplore_engine.serialize import decode_grid, quantize_heatmap

client = TestClient(app)
SEED = 4821


@pytest.fixture
def small_ga(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ga, "POP_SIZE", 20)
    monkeypatch.setattr(ga, "MAX_GENERATIONS", 8)
    monkeypatch.setattr(ga, "PATIENCE", 1_000)


@pytest.fixture
def body(small_ga: None) -> dict:
    response = client.get("/api/run", params={"seed": SEED, "v": ENGINE_VERSION})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "public, s-maxage=31536000, immutable"
    return response.json()


def test_top_level_shape(body: dict) -> None:
    assert set(body) == {"seed", "engine_version", "summary", "history", "top"}
    assert body["seed"] == SEED
    assert body["engine_version"] == ENGINE_VERSION


def test_summary(body: dict) -> None:
    summary = body["summary"]
    assert set(summary) == {"generations_run", "stop_reason", "elapsed_ms", "evaluations"}
    assert summary["generations_run"] == 8
    assert summary["stop_reason"] == "max_generations"
    assert summary["evaluations"] == 20 + 8 * 18
    assert summary["elapsed_ms"] >= 0


def test_history(body: dict) -> None:
    h = body["history"]
    assert set(h) == {"generation", "best", "mean", "worst", "feasible_ratio", "best_changes"}
    assert h["generation"] == list(range(9))
    for key in ("best", "mean", "worst", "feasible_ratio"):
        assert len(h[key]) == 9
        assert all(round(v, 4) == v for v in h[key])  # 4 decimals (D23)
    assert h["best_changes"][0]["generation"] == 0
    for change in h["best_changes"]:
        assert set(change) == {"generation", "apiaries"}
        for a in change["apiaries"]:
            assert set(a) == {"x_m", "y_m", "hives"}
            assert isinstance(a["hives"], int) and a["hives"] >= 1


def test_top_solutions(body: dict) -> None:
    top = body["top"]
    assert 1 <= len(top) <= 3
    assert [s["rank"] for s in top] == list(range(1, len(top) + 1))
    for solution in top:
        assert set(solution) == {
            "rank",
            "feasible",
            "fitness",
            "violation",
            "metrics",
            "apiaries",
            "heatmap",
        }
        assert set(solution["metrics"]) == {
            "net_profit_mxn",
            "honey_kg",
            "active_apiaries",
            "total_hives",
            "exposure",
            "access_distance_m",
            "competition",
            "overload",
        }
        m = solution["metrics"]
        assert m["active_apiaries"] == len(solution["apiaries"])
        assert m["total_hives"] == sum(a["hives"] for a in solution["apiaries"])
        assert solution["feasible"] == (solution["violation"] == 0)


def test_apiary_sheets_ids_and_order(body: dict) -> None:
    for solution in body["top"]:
        apiaries = solution["apiaries"]
        assert [a["id"] for a in apiaries] == [f"A{i}" for i in range(1, len(apiaries) + 1)]
        order = [(-a["hives"], -a["honey_kg"], a["x_m"], a["y_m"]) for a in apiaries]
        assert order == sorted(order)
        for a in apiaries:
            assert set(a) == {
                "id",
                "x_m",
                "y_m",
                "eval_cell",
                "hives",
                "honey_kg",
                "exposure",
                "road_distance_m",
                "shared_ratio",
            }
            assert a["eval_cell"] == {"row": int(a["y_m"] // 200), "col": int(a["x_m"] // 200)}
            assert 0 <= a["shared_ratio"] <= 1 and 0 <= a["exposure"] <= 1


def test_solution_matches_the_engine(body: dict) -> None:
    _, layers = routes.prepared_map(SEED)
    for solution in body["top"]:
        apiaries = [Apiary(a["x_m"], a["y_m"], a["hives"]) for a in solution["apiaries"]]
        score = score_apiaries(apiaries, layers)
        # Positions are rounded to 0.1 m in the response, so compare with a tolerance.
        assert solution["fitness"] == pytest.approx(score.fitness, abs=1e-3)
        assert solution["metrics"]["net_profit_mxn"] == pytest.approx(
            score.evaluation.net_profit_mxn, abs=1.0
        )


def test_heatmap(body: dict) -> None:
    _, layers = routes.prepared_map(SEED)
    for solution in body["top"]:
        heatmap = solution["heatmap"]
        assert set(heatmap) == {"width", "height", "encoding", "data", "scale_max"}
        assert heatmap["scale_max"] == HEATMAP_SCALE_MAX
        values = decode_grid(heatmap)
        assert values.shape == (EVAL_N, EVAL_N)
        assert (values[layers.capacity == 0] == 0).all()
        assert values.max() > 0


def test_quantize_heatmap_scale() -> None:
    q = quantize_heatmap(np.array([[0.0, 1.0, 2.0, 4.7]]))
    assert q.dtype == np.uint8
    assert q.tolist() == [[0, 128, 255, 255]]  # 1.0 is the middle; above 2 saturates


def test_same_seed_same_body_except_elapsed(small_ga: None) -> None:
    a = client.get("/api/run", params={"seed": 7}).json()
    b = client.get("/api/run", params={"seed": 7}).json()
    a["summary"].pop("elapsed_ms")
    b["summary"].pop("elapsed_ms")
    assert a == b


@pytest.mark.parametrize(
    "params", [{}, {"seed": -1}, {"seed": SEED_MAX + 1}, {"seed": "abc"}, {"seed": "2.5"}]
)
def test_invalid_seed_returns_422(params: dict) -> None:
    assert client.get("/api/run", params=params).status_code == 422


def test_map_generation_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(seed: int):
        raise MapGenerationError("internal details")

    monkeypatch.setattr(routes, "generate_map", fail)
    routes.prepared_map.cache_clear()
    response = client.get("/api/run", params={"seed": 11})
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "MAP_GENERATION_FAILED"
    assert "internal details" not in response.text
    assert "cache-control" not in response.headers


def test_unexpected_error_returns_internal_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(seed, layers):
        raise RuntimeError("secret stack detail")

    monkeypatch.setattr(routes, "run_ga", boom)
    tolerant = TestClient(app, raise_server_exceptions=False)
    response = tolerant.get("/api/run", params={"seed": SEED})
    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "INTERNAL_ERROR", "message": "An unexpected error occurred."}
    }
    assert "secret" not in response.text and "Traceback" not in response.text


def test_map_and_layers_are_reused(small_ga: None) -> None:
    routes.prepared_map.cache_clear()
    client.get("/api/map", params={"seed": 12})
    client.get("/api/run", params={"seed": 12})
    info = routes.prepared_map.cache_info()
    assert info.hits >= 1 and info.misses == 1


@pytest.mark.slow
def test_full_run_endpoint_within_budget() -> None:
    routes.prepared_map.cache_clear()
    start = time.perf_counter()
    response = client.get("/api/run", params={"seed": SEED})
    elapsed = time.perf_counter() - start
    assert response.status_code == 200
    body = response.json()
    assert elapsed < 10.0  # §7 objective (25 s is the GA cut-off)
    assert body["summary"]["stop_reason"] in {"patience", "max_generations"}
    assert len(body["top"]) == 3
    assert body["top"][0]["feasible"]
    assert len(response.content) < 150_000  # tens of KB (§1.1 limit: 4.5 MB)
    # The engine's own detailed evaluation agrees with the published heat map.
    _, layers = routes.prepared_map(SEED)
    best = body["top"][0]
    apiaries = [Apiary(a["x_m"], a["y_m"], a["hives"]) for a in best["apiaries"]]
    expected = quantize_heatmap(evaluate_detailed(apiaries, layers).intensity)
    assert np.abs(decode_grid(best["heatmap"]).astype(int) - expected.astype(int)).max() <= 1
