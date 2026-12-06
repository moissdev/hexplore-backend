"""scripts/run_experiments.py: metrics, summary and a reduced end-to-end run (§9; D60)."""

import csv
import importlib.util
import math
import pathlib
import sys

import pytest

from hexplore_engine.ga import History

SCRIPT = pathlib.Path(__file__).parents[1] / "scripts" / "run_experiments.py"
spec = importlib.util.spec_from_file_location("run_experiments", SCRIPT)
experiments = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(SCRIPT.parent))  # spawned workers import run_task by module name
sys.modules["run_experiments"] = experiments
spec.loader.exec_module(experiments)

SEED = 1001
ARGS = ["--seeds", str(SEED), "--runs", "2", "--budget", "300", "--quiet"]


def history(best: list[float], feasible: list[float]) -> History:
    return History(
        generation=list(range(len(best))),
        best=best,
        mean=best,
        worst=best,
        feasible_ratio=feasible,
    )


# --- Metrics -------------------------------------------------------------------------


def test_generation_to_target_skips_infeasible_generations() -> None:
    h = history([1.2, 0.5, 0.9, 0.95, 1.0], [0.0, 0.1, 0.2, 0.3, 0.4])
    assert experiments.generation_to_target(h) == 3  # 0.95 >= 0.95 * 1.0; gen 0 infeasible


def test_generation_to_target_at_generation_zero() -> None:
    assert experiments.generation_to_target(history([0.8, 0.8], [1.0, 1.0])) == 0


def test_generation_to_target_without_a_feasible_final_best() -> None:
    assert experiments.generation_to_target(history([0.3, 0.4], [0.0, 0.0])) is None
    assert experiments.generation_to_target(History()) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [("1001-1003,1005", (1001, 1002, 1003, 1005)), ("7", (7,)), ("5,5,4", (5, 4))],
)
def test_parse_seeds(text: str, expected: tuple[int, ...]) -> None:
    assert experiments.parse_seeds(text) == expected


def test_plan_runs_greedy_once_per_map() -> None:
    tasks = experiments.plan([1, 2], runs=3, budget=10)
    assert len(tasks) == 2 * (1 + 3 + 3)
    assert [t for t in tasks if t[1] == "greedy"] == [(1, "greedy", 0, 10), (2, "greedy", 0, 10)]


def synthetic(seed: int, ga: list[float], rand: list[float], greedy: float) -> list[dict]:
    def row(method: str, run: int, fitness: float, feasible: int = 1) -> dict:
        base = {c: "" for c in experiments.COLUMNS}
        base |= {
            "map_seed": str(seed),
            "method": method,
            "run": str(run),
            "feasible": str(feasible),
            "fitness": str(fitness),
            "net_profit_mxn": "1000",
            "active_apiaries": "4",
            "total_hives": "80",
            "evaluations": "100",
            "elapsed_ms": "10",
        }
        if method == "ga":
            base["gen_95"] = "20"
        return base

    rows = [row("ga", i, f) for i, f in enumerate(ga)]
    rows += [row("random", i, f) for i, f in enumerate(rand)]
    return rows + [row("greedy", 0, greedy)]


def test_compare_map_criterion() -> None:
    rows = synthetic(
        1, ga=[0.9, 0.91, 0.92, 0.93, 0.94], rand=[0.5, 0.52, 0.54, 0.56, 0.58], greedy=0.915
    )
    c = experiments.compare_map(rows)
    assert c["beats_random"] and c["p_value"] < experiments.ALPHA
    assert c["matches_greedy"]  # mean 0.92 >= 0.915
    assert c["ge_greedy_pct"] == pytest.approx(60.0)


def test_compare_map_needs_significance() -> None:
    c = experiments.compare_map(synthetic(1, ga=[0.6, 0.61], rand=[0.5, 0.59], greedy=0.7))
    assert not c["beats_random"] and not c["matches_greedy"]


def test_summary_reports_criterion_and_infeasible_runs() -> None:
    good = synthetic(
        1, ga=[0.9, 0.91, 0.92, 0.93, 0.94], rand=[0.5, 0.52, 0.54, 0.56, 0.58], greedy=0.8
    )
    text = experiments.summarize(good, {"Fecha": "hoy"})
    assert "**1 de 1** mapas" in text and "**cumplido**" in text
    assert "Corridas infactibles: ninguna." in text
    good[0]["feasible"] = "0"
    text = experiments.summarize(good, {})
    assert "Corridas infactibles: **1**" in text


def test_method_stats() -> None:
    rows = [r for r in synthetic(1, [0.2, 0.4], [0.1], 0.3) if r["method"] == "ga"]
    stats = experiments.method_stats(rows)
    assert stats["fitness_mean"] == pytest.approx(0.3)
    assert stats["fitness_std"] == pytest.approx(math.sqrt(0.02))
    assert stats["feasible_pct"] == 100.0 and stats["gen_95_mean"] == 20.0


# --- Reduced end-to-end run ------------------------------------------------------------


def read(path: pathlib.Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def without_time(rows: list[dict]) -> list[dict]:
    return [{k: v for k, v in r.items() if k != "elapsed_ms"} for r in rows]


@pytest.fixture(scope="module")
def serial_out(tmp_path_factory: pytest.TempPathFactory) -> pathlib.Path:
    out = tmp_path_factory.mktemp("serial")
    assert experiments.main([*ARGS, "--workers", "1", "--out", str(out)]) == 0
    return out


def test_end_to_end_writes_csv_and_summary(serial_out: pathlib.Path) -> None:
    with (serial_out / "experiments.csv").open(encoding="utf-8") as f:
        assert f.readline().strip().split(",") == list(experiments.COLUMNS)
    rows = read(serial_out / "experiments.csv")
    assert [(r["method"], r["run"]) for r in rows] == [
        ("ga", "0"),
        ("ga", "1"),
        ("random", "0"),
        ("random", "1"),
        ("greedy", "0"),
    ]
    assert all(int(r["evaluations"]) <= 300 for r in rows)
    assert {r["stop_reason"] for r in rows if r["method"] == "ga"} <= {
        "budget",
        "patience",
        "max_generations",
    }
    summary = (serial_out / "summary.md").read_text(encoding="utf-8")
    assert "## Criterio de éxito" in summary and f"| {SEED} |" in summary


def test_end_to_end_is_deterministic_and_parallel_safe(
    serial_out: pathlib.Path, tmp_path: pathlib.Path
) -> None:
    assert experiments.main([*ARGS, "--workers", "2", "--out", str(tmp_path)]) == 0
    assert without_time(read(tmp_path / "experiments.csv")) == without_time(
        read(serial_out / "experiments.csv")
    )


def test_summary_only_rebuilds_from_the_csv(serial_out: pathlib.Path) -> None:
    before = (serial_out / "summary.md").read_text(encoding="utf-8")
    assert (
        experiments.main(
            [
                "--summary-only",
                "--budget",
                "300",
                "--quiet",
                "--workers",
                "1",
                "--out",
                str(serial_out),
            ]
        )
        == 0
    )
    after = (serial_out / "summary.md").read_text(encoding="utf-8")
    strip = lambda text: [ln for ln in text.splitlines() if not ln.startswith("- Tiempo total")]  # noqa: E731
    assert strip(after) == strip(before)
