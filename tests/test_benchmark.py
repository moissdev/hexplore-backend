"""scripts/benchmark.py: budget verdicts and request plan, with a fake HTTP client."""

import importlib.util
import json
import pathlib

import pytest

SCRIPT = pathlib.Path(__file__).parents[1] / "scripts" / "benchmark.py"
spec = importlib.util.spec_from_file_location("benchmark", SCRIPT)
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)


def fake_fetch(timings: dict[str, float]):
    calls: list[str] = []

    def fetch(url: str):
        calls.append(url)
        path = url.split("://", 1)[1].split("/", 1)[1].split("?")[0]
        endpoint = "/" + path
        body: dict = {"status": "ok", "engine_version": "1.0.0"}
        if endpoint == "/api/run":
            body = {"summary": {"elapsed_ms": 4321}}
        return (
            200,
            timings.get(endpoint, 0.1),
            json.dumps(body).encode(),
            {"x-vercel-cache": "MISS"},
        )

    return fetch, calls


def test_request_plan_and_cache_busting() -> None:
    fetch, calls = fake_fetch({})
    samples = benchmark.run_benchmark("https://example.test/", [1, 2], fetch=fetch)
    endpoints = [s.endpoint for s in samples]
    assert endpoints == [
        "/api/health",
        "/api/parameters",
        "/api/map",
        "/api/run",
        "/api/map",
        "/api/run",
    ]
    run_urls = [u for u in calls if "/api/run" in u]
    assert all("v=1.0.0-bench-" in u for u in run_urls)
    assert len(set(run_urls)) == 2
    assert samples[3].engine_ms == 4321


def test_keep_cdn_cache_uses_the_engine_version() -> None:
    fetch, calls = fake_fetch({})
    benchmark.run_benchmark("https://example.test", [7], fetch=fetch, bust_cache=False)
    assert any(u.endswith("/api/run?seed=7&v=1.0.0") for u in calls)


@pytest.mark.parametrize(
    ("endpoint", "seconds", "expected"),
    [
        ("/api/map", 0.5, "OK"),
        ("/api/map", 2.0, "WARN (objective)"),
        ("/api/map", 3.5, "FAIL (limit)"),
        ("/api/run", 8.0, "OK"),
        ("/api/run", 12.0, "WARN (objective)"),
        ("/api/run", 26.0, "FAIL (limit)"),
        ("/api/health", 9.0, "OK"),
    ],
)
def test_verdicts_follow_section_7(endpoint: str, seconds: float, expected: str) -> None:
    sample = benchmark.Sample(endpoint, 1, 200, seconds, 10, "-")
    assert benchmark.verdict(sample) == expected


def test_http_errors_fail() -> None:
    assert benchmark.verdict(benchmark.Sample("/api/run", 1, 500, 1.0, 10, "-")) == "FAIL (HTTP)"


def test_report_lists_every_sample() -> None:
    fetch, _ = fake_fetch({"/api/run": 4.2})
    text = benchmark.report(benchmark.run_benchmark("http://x.test", [5], fetch=fetch))
    assert text.count("\n") == 4  # header + health, parameters, map, run
    assert "4.32" in text  # engine seconds of /api/run
