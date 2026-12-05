"""Contract tests for GET /api/health (docs/02-tecnico.md §6.1)."""

from fastapi.testclient import TestClient

from app import app
from hexplore_engine.config import ENGINE_VERSION

client = TestClient(app)


def test_health_returns_200() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200


def test_health_matches_contract_shape() -> None:
    body = client.get("/api/health").json()
    assert set(body) == {"status", "engine_version"}
    assert body["status"] == "ok"


def test_health_reports_engine_version_from_config() -> None:
    body = client.get("/api/health").json()
    assert body["engine_version"] == ENGINE_VERSION


def test_unknown_route_returns_404() -> None:
    assert client.get("/api/does-not-exist").status_code == 404
