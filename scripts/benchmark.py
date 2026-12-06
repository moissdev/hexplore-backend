"""Measure the API against the performance budgets of docs/02-tecnico.md §7.

Usage:
    python scripts/benchmark.py                              # local server on :8000
    python scripts/benchmark.py --base-url https://hexplore-backend.vercel.app
    python scripts/benchmark.py --seeds 4821,1006,1007 --keep-cdn-cache

Each request sends a unique ``v`` value (accepted and not validated, D17) so that the
CDN does not answer from cache; ``--keep-cdn-cache`` sends the real engine version
instead. Vercel preview deployments are protected, so use a local server or production.
Standard library only.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

# §7 budgets in seconds: (objective, limit).
MAP_BUDGET_S = (1.0, 3.0)
RUN_BUDGET_S = (10.0, 25.0)
DEFAULT_SEEDS = (4821, 1001, 1007)
TIMEOUT_S = 60.0


@dataclass
class Sample:
    endpoint: str
    seed: int | None
    status: int
    seconds: float
    size_bytes: int
    cdn_cache: str
    engine_ms: int | None = None  # summary.elapsed_ms for /api/run


Fetch = Callable[[str], tuple[int, float, bytes, dict[str, str]]]


def http_fetch(url: str) -> tuple[int, float, bytes, dict[str, str]]:
    """GET ``url``; return (status, seconds, body, lower-cased headers)."""
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT_S) as response:
            body = response.read()
            status = response.status
            headers = {k.lower(): v for k, v in response.headers.items()}
    except urllib.error.HTTPError as error:
        body = error.read()
        status = error.code
        headers = {k.lower(): v for k, v in error.headers.items()}
    return status, time.perf_counter() - start, body, headers


def run_benchmark(
    base_url: str, seeds: list[int], fetch: Fetch = http_fetch, bust_cache: bool = True
) -> list[Sample]:
    base = base_url.rstrip("/")
    samples: list[Sample] = []

    def get(endpoint: str, query: str = "", seed: int | None = None) -> dict | None:
        status, seconds, body, headers = fetch(f"{base}{endpoint}{query}")
        payload = None
        if body:
            try:
                payload = json.loads(body)
            except ValueError:
                payload = None
        engine_ms = None
        if endpoint == "/api/run" and isinstance(payload, dict) and "summary" in payload:
            engine_ms = int(payload["summary"]["elapsed_ms"])
        samples.append(
            Sample(
                endpoint,
                seed,
                status,
                seconds,
                len(body),
                headers.get("x-vercel-cache", "-"),
                engine_ms,
            )
        )
        return payload

    health = get("/api/health") or {}
    version = health.get("engine_version", "unknown")
    get("/api/parameters")
    for seed in seeds:
        v = f"{version}-bench-{time.time_ns()}" if bust_cache else version
        get("/api/map", f"?seed={seed}&v={v}", seed)
        get("/api/run", f"?seed={seed}&v={v}", seed)
    return samples


def verdict(sample: Sample) -> str:
    if sample.status != 200:
        return "FAIL (HTTP)"
    budget = {"/api/map": MAP_BUDGET_S, "/api/run": RUN_BUDGET_S}.get(sample.endpoint)
    if budget is None:
        return "OK"
    objective, limit = budget
    if sample.seconds > limit:
        return "FAIL (limit)"
    if sample.seconds > objective:
        return "WARN (objective)"
    return "OK"


def report(samples: list[Sample]) -> str:
    header = (
        f"{'endpoint':<16}{'seed':>8}{'status':>8}{'total s':>10}"
        f"{'engine s':>10}{'KB':>8}  {'cdn':<6} verdict"
    )
    lines = [header]
    for s in samples:
        engine = f"{s.engine_ms / 1000:.2f}" if s.engine_ms is not None else "-"
        seed = str(s.seed) if s.seed is not None else "-"
        lines.append(
            f"{s.endpoint:<16}{seed:>8}{s.status:>8}{s.seconds:>10.2f}{engine:>10}"
            f"{s.size_bytes / 1024:>8.1f}  {s.cdn_cache:<6} {verdict(s)}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--seeds", default=",".join(map(str, DEFAULT_SEEDS)))
    parser.add_argument("--keep-cdn-cache", action="store_true", help="do not bust the CDN cache")
    args = parser.parse_args(argv)
    seeds = [int(s) for s in args.seeds.split(",") if s.strip()]
    samples = run_benchmark(args.base_url, seeds, bust_cache=not args.keep_cdn_cache)
    print(report(samples))
    return 1 if any(verdict(s).startswith("FAIL") for s in samples) else 0


if __name__ == "__main__":
    sys.exit(main())
