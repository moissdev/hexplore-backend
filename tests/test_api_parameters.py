"""Contract tests for GET /api/parameters (docs/02-tecnico.md §6.2; D23)."""

from fastapi.testclient import TestClient

from app import app
from hexplore_engine import config as c

client = TestClient(app)


def test_parameters_match_contract_and_config() -> None:
    response = client.get("/api/parameters")
    assert response.status_code == 200
    assert "immutable" not in response.headers.get("cache-control", "")
    body = response.json()
    assert body == {
        "engine_version": c.ENGINE_VERSION,
        "visible": {
            "price_mxn_kg": 50,
            "cost_hive_mxn": 850,
            "cost_apiary_mxn": 5000,
            "q_kg": 30,
            "k_max_kg_ha": 0.15,
            "lambda_km": 2,
            "r_km": 6,
        },
        "internal": {
            "map_size_m": 20000,
            "fine_cell_m": 100,
            "eval_cell_m": 200,
            "s_max": 0.2,
            "urban_safety_m": 500,
            "risk_buffer_m": 1000,
            "weights": {"profit": 0.55, "exposure": 0.2, "access": 0.15, "competition": 0.1},
            "n_max": 12,
            "c_max": 60,
            "pop_size": 100,
            "max_generations": 200,
            "patience": 50,
        },
    }
