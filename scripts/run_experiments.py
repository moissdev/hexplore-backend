"""Experimental evaluation (docs/02-tecnico.md §9; 01-propuesta.md §11; D60).

Runs the GA, random search and the greedy heuristic on fixed maps and writes:

- ``<out>/experiments.csv``: one row per run.
- ``<out>/summary.md``: tables per map and overall, plus the success criterion.

Usage:
    python scripts/run_experiments.py                       # 1001-1010, 30 runs, all cores
    python scripts/run_experiments.py --seeds 1001,1002 --runs 5 --workers 2
    python scripts/run_experiments.py --summary-only        # rebuild summary.md from the CSV

Every method shares the map's layers and ``B_alc``. The GA keeps its production stopping
rules plus an ``EVAL_BUDGET`` cap and runs without the 25 s timeout; the greedy
heuristic is deterministic, so it runs once per map (D60). Runs locally only.
"""

import argparse
import csv
import datetime
import math
import multiprocessing
import os
import platform
import statistics
import sys
import time
from collections.abc import Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scipy.stats import mannwhitneyu  # noqa: E402

from hexplore_engine import ENGINE_VERSION, build_layers, generate_map  # noqa: E402
from hexplore_engine.baselines import greedy_search, random_search  # noqa: E402
from hexplore_engine.config import EVAL_BUDGET  # noqa: E402
from hexplore_engine.fitness import Score  # noqa: E402
from hexplore_engine.ga import History, run_ga  # noqa: E402
from hexplore_engine.layers import EvalLayers  # noqa: E402

DEFAULT_SEEDS = tuple(range(1001, 1011))
DEFAULT_RUNS = 30
METHODS = ("ga", "random", "greedy")
METHOD_LABELS = {"ga": "AG", "random": "Aleatoria", "greedy": "Voraz"}
TARGET_RATIO = 0.95  # "generation at which 95 % of the final fitness is reached"
ALPHA = 0.05  # one-sided Mann-Whitney U, GA > random (D60)

COLUMNS = (
    "map_seed",
    "method",
    "run",
    "feasible",
    "violation",
    "fitness",
    "net_profit_mxn",
    "honey_kg",
    "active_apiaries",
    "total_hives",
    "exposure",
    "access_distance_m",
    "competition",
    "overload",
    "evaluations",
    "generations_run",
    "stop_reason",
    "gen_95",
    "elapsed_ms",
)

Row = dict[str, object]


# --- Running ------------------------------------------------------------------------


@cache
def map_layers(seed: int) -> EvalLayers:
    """Layers of a map with ``B_alc`` already computed (cached per worker process)."""
    layers = build_layers(generate_map(seed).grid)
    _ = layers.b_alc
    return layers


def generation_to_target(history: History, ratio: float = TARGET_RATIO) -> int | None:
    """First generation whose best is feasible and reaches ``ratio`` of the final best.

    The best of a generation is feasible when any individual is (Deb ranks feasible
    first), i.e. when ``feasible_ratio > 0``. ``None`` if the final best is infeasible.
    """
    if not history.best or history.feasible_ratio[-1] == 0:
        return None
    target = ratio * history.best[-1]
    for generation, best, feasible in zip(
        history.generation, history.best, history.feasible_ratio, strict=True
    ):
        if feasible > 0 and best >= target:
            return generation
    return history.generation[-1]


def score_row(seed: int, method: str, run: int, score: Score) -> Row:
    e = score.evaluation
    return {
        "map_seed": seed,
        "method": method,
        "run": run,
        "feasible": int(score.feasible),
        "violation": round(score.violation, 6),
        "fitness": round(score.fitness, 6),
        "net_profit_mxn": round(e.net_profit_mxn, 2),
        "honey_kg": round(e.honey_kg, 2),
        "active_apiaries": e.active_apiaries,
        "total_hives": e.total_hives,
        "exposure": round(e.exposure, 6),
        "access_distance_m": round(e.access_distance_m, 2),
        "competition": round(e.competition, 6),
        "overload": round(e.overload, 6),
    }


def run_task(task: tuple[int, str, int, int]) -> Row:
    """One run of one method on one map: ``(seed, method, run, budget)``."""
    seed, method, run, budget = task
    layers = map_layers(seed)
    start = time.perf_counter()
    if method == "ga":
        result = run_ga(seed, layers, run=run, max_evaluations=budget, timeout_s=None)
        row = score_row(seed, method, run, result.top[0].score)
        gen_95 = generation_to_target(result.history)
        row |= {
            "evaluations": result.evaluations,
            "generations_run": result.generations_run,
            "stop_reason": result.stop_reason,
            "gen_95": "" if gen_95 is None else gen_95,
        }
    elif method == "random":
        result = random_search(seed, layers, run, budget)
        row = score_row(seed, method, run, result.score)
        row |= {
            "evaluations": result.evaluations,
            "generations_run": "",
            "stop_reason": "",
            "gen_95": "",
        }
    elif method == "greedy":
        result = greedy_search(layers, budget)
        row = score_row(seed, method, run, result.score)
        row |= {
            "evaluations": result.evaluations,
            "generations_run": "",
            "stop_reason": "",
            "gen_95": "",
        }
    else:
        raise ValueError(f"unknown method {method!r}")
    row["elapsed_ms"] = int((time.perf_counter() - start) * 1000)
    return row


def plan(seeds: Sequence[int], runs: int, budget: int) -> list[tuple[int, str, int, int]]:
    """Tasks grouped by map; the deterministic greedy runs once per map (D60)."""
    tasks = []
    for seed in seeds:
        tasks.append((seed, "greedy", 0, budget))
        tasks += [(seed, "ga", run, budget) for run in range(runs)]
        tasks += [(seed, "random", run, budget) for run in range(runs)]
    return tasks


def sort_rows(rows: Iterable[Row]) -> list[Row]:
    order = {m: i for i, m in enumerate(METHODS)}
    return sorted(rows, key=lambda r: (int(r["map_seed"]), order[str(r["method"])], int(r["run"])))


def execute(tasks: list[tuple[int, str, int, int]], workers: int, progress: bool) -> list[Row]:
    if workers <= 1:
        results = []
        for i, task in enumerate(tasks, 1):
            results.append(run_task(task))
            if progress:
                print(f"\r{i}/{len(tasks)}", end="", file=sys.stderr, flush=True)
    else:
        # spawn: same behaviour as on Windows and no fork of a multi-threaded process
        context = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=workers, mp_context=context) as pool:
            results = []
            for i, row in enumerate(pool.map(run_task, tasks, chunksize=1), 1):
                results.append(row)
                if progress:
                    print(f"\r{i}/{len(tasks)}", end="", file=sys.stderr, flush=True)
    if progress:
        print(file=sys.stderr)
    return sort_rows(results)


def write_csv(rows: list[Row], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[Row]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# --- Summary ------------------------------------------------------------------------


def _floats(rows: Iterable[Row], key: str) -> list[float]:
    return [float(r[key]) for r in rows if r[key] != ""]


def _mean(values: Sequence[float]) -> float:
    return statistics.fmean(values) if values else math.nan


def _std(values: Sequence[float]) -> float:
    return statistics.stdev(values) if len(values) > 1 else 0.0


def method_stats(rows: Sequence[Row]) -> dict[str, float]:
    """Aggregate metrics of one method's runs (01-propuesta.md §11)."""
    fitness = _floats(rows, "fitness")
    return {
        "runs": len(rows),
        "fitness_mean": _mean(fitness),
        "fitness_std": _std(fitness),
        "fitness_max": max(fitness) if fitness else math.nan,
        "feasible_pct": 100.0 * _mean(_floats(rows, "feasible")) if rows else math.nan,
        "infeasible": sum(1 for r in rows if int(r["feasible"]) == 0),
        "profit_mean": _mean(_floats(rows, "net_profit_mxn")),
        "apiaries_mean": _mean(_floats(rows, "active_apiaries")),
        "hives_mean": _mean(_floats(rows, "total_hives")),
        "evaluations_mean": _mean(_floats(rows, "evaluations")),
        "gen_95_mean": _mean(_floats(rows, "gen_95")),
        "elapsed_s_mean": _mean(_floats(rows, "elapsed_ms")) / 1000,
    }


def compare_map(rows: Sequence[Row]) -> dict[str, object]:
    """GA against the references on one map (success criterion of §11, D60)."""
    by_method = {m: [r for r in rows if r["method"] == m] for m in METHODS}
    ga = _floats(by_method["ga"], "fitness")
    rand = _floats(by_method["random"], "fitness")
    greedy = _floats(by_method["greedy"], "fitness")
    result: dict[str, object] = {
        "p_value": math.nan,
        "beats_random": False,
        "ge_greedy_pct": math.nan,
        "matches_greedy": False,
    }
    if ga and rand:
        p_value = float(mannwhitneyu(ga, rand, alternative="greater").pvalue)
        result["p_value"] = p_value
        result["beats_random"] = _mean(ga) > _mean(rand) and p_value < ALPHA
    if ga and greedy:
        reference = greedy[0]
        result["ge_greedy_pct"] = 100.0 * sum(f >= reference for f in ga) / len(ga)
        result["matches_greedy"] = _mean(ga) >= reference
    return result


def _fmt(value: float, digits: int = 4) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "—"
    return f"{value:,.{digits}f}".replace(",", " ")  # thousands as in the docs: 30 000


def _pm(stats: dict[str, float]) -> str:
    return f"{_fmt(stats['fitness_mean'])} ± {_fmt(stats['fitness_std'])}"


def _p(value: float) -> str:
    if math.isnan(value):
        return "—"
    return "< 0.0001" if value < 1e-4 else f"{value:.4f}"


def summarize(rows: Sequence[Row], meta: dict[str, str]) -> str:
    seeds = sorted({int(r["map_seed"]) for r in rows})
    per_map = {s: [r for r in rows if int(r["map_seed"]) == s] for s in seeds}
    comparisons = {s: compare_map(per_map[s]) for s in seeds}
    beats = sum(bool(c["beats_random"]) for c in comparisons.values())
    matches = sum(bool(c["matches_greedy"]) for c in comparisons.values())
    n = len(seeds)
    success = n > 0 and beats == n and matches > n / 2
    infeasible = [r for r in rows if int(r["feasible"]) == 0]

    out = ["# Resultados experimentales — Hexplore", ""]
    out += [f"- {k}: {v}" for k, v in meta.items()]
    out += [
        "",
        "Generado por `scripts/run_experiments.py` (`02-tecnico.md` §9; `01-propuesta.md` §11; "
        "D60). La aptitud de los tres métodos se normaliza con el mismo `B_alc` de cada mapa. "
        "El AG usa los criterios de paro de producción más el tope de evaluaciones y sin el "
        "límite de 25 s; la voraz es determinista y se ejecuta una vez por mapa.",
        "",
        "## Criterio de éxito",
        "",
        f"- El AG supera a la búsqueda aleatoria (media mayor y Mann–Whitney unilateral, "
        f"p < {ALPHA}) en **{beats} de {n}** mapas.",
        f"- La media del AG iguala o supera a la voraz en **{matches} de {n}** mapas.",
        f"- Veredicto: **{'cumplido' if success else 'no cumplido'}** (aleatoria en todos los "
        "mapas y voraz en la mayoría).",
    ]
    if infeasible:
        out.append(f"- Corridas infactibles: **{len(infeasible)}** (ver `experiments.csv`).")
    else:
        out.append("- Corridas infactibles: ninguna.")

    out += [
        "",
        "## Resumen global",
        "",
        "| Método | Corridas | Factibles | Aptitud (media ± desv.) | Beneficio medio (MXN) | "
        "Apiarios | Colmenas | Evaluaciones | Gen. al 95 % | Tiempo por corrida (s) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for method in METHODS:
        stats = method_stats([r for r in rows if r["method"] == method])
        out.append(
            f"| {METHOD_LABELS[method]} | {stats['runs']} | {_fmt(stats['feasible_pct'], 1)} % | "
            f"{_pm(stats)} | {_fmt(stats['profit_mean'], 0)} | {_fmt(stats['apiaries_mean'], 1)} | "
            f"{_fmt(stats['hives_mean'], 1)} | {_fmt(stats['evaluations_mean'], 0)} | "
            f"{_fmt(stats['gen_95_mean'], 1)} | {_fmt(stats['elapsed_s_mean'], 1)} |"
        )

    out += [
        "",
        "## Aptitud por mapa",
        "",
        "| Mapa | AG (media ± desv.) | AG máx. | AG factibles | Aleatoria (media ± desv.) | "
        "Voraz | p (AG > aleatoria) | AG ≥ voraz (corridas) | Gen. al 95 % (AG) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for seed in seeds:
        stats = {m: method_stats([r for r in per_map[seed] if r["method"] == m]) for m in METHODS}
        c = comparisons[seed]
        out.append(
            f"| {seed} | {_pm(stats['ga'])} | {_fmt(stats['ga']['fitness_max'])} | "
            f"{_fmt(stats['ga']['feasible_pct'], 1)} % | {_pm(stats['random'])} | "
            f"{_fmt(stats['greedy']['fitness_mean'])} | {_p(float(c['p_value']))} | "
            f"{_fmt(float(c['ge_greedy_pct']), 1)} % | {_fmt(stats['ga']['gen_95_mean'], 1)} |"
        )

    out += [
        "",
        "## Mejor solución por mapa (medias de las corridas)",
        "",
        "| Mapa | AG: apiarios / colmenas | Aleatoria: apiarios / colmenas | "
        "Voraz: apiarios / colmenas | AG: beneficio (MXN) | Voraz: beneficio (MXN) |",
        "|---|---|---|---|---|---|",
    ]
    for seed in seeds:
        stats = {m: method_stats([r for r in per_map[seed] if r["method"] == m]) for m in METHODS}
        cells = [
            f"{_fmt(stats[m]['apiaries_mean'], 1)} / {_fmt(stats[m]['hives_mean'], 1)}"
            for m in METHODS
        ]
        out.append(
            f"| {seed} | {' | '.join(cells)} | {_fmt(stats['ga']['profit_mean'], 0)} | "
            f"{_fmt(stats['greedy']['profit_mean'], 0)} |"
        )
    out.append("")
    return "\n".join(out)


def parse_seeds(text: str) -> tuple[int, ...]:
    """``"1001-1010"`` or ``"1001,1005"`` (both forms can be combined)."""
    seeds: list[int] = []
    for part in text.split(","):
        part = part.strip()
        if "-" in part:
            low, high = (int(v) for v in part.split("-", 1))
            seeds += range(low, high + 1)
        elif part:
            seeds.append(int(part))
    if not seeds:
        raise argparse.ArgumentTypeError("no seeds given")
    return tuple(dict.fromkeys(seeds))


def build_meta(args: argparse.Namespace, seeds: Sequence[int], elapsed_s: float | None) -> dict:
    meta = {
        "Fecha": datetime.date.today().isoformat(),
        "`ENGINE_VERSION`": ENGINE_VERSION,
        "Mapas": f"{len(seeds)} ({seeds[0]}–{seeds[-1]})" if seeds else "0",
        "Corridas por método y mapa": f"{args.runs} (voraz: 1, determinista)",
        "Presupuesto": f"{args.budget:,} evaluaciones".replace(",", " "),
        "Máquina": f"{platform.system()} {platform.machine()}, {os.cpu_count()} núcleos, "
        f"Python {platform.python_version()}, {args.workers} procesos",
    }
    if elapsed_s is not None:
        meta["Tiempo total"] = f"{elapsed_s / 60:.1f} min"
    return meta


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seeds", type=parse_seeds, default=DEFAULT_SEEDS)
    parser.add_argument("--runs", type=int, default=DEFAULT_RUNS)
    parser.add_argument("--budget", type=int, default=EVAL_BUDGET)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--out", type=Path, default=Path("results"))
    parser.add_argument(
        "--summary-only",
        action="store_true",
        help="rebuild summary.md from an existing experiments.csv "
        "(pass the --budget used for the CSV)",
    )
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)
    if args.runs < 1 or args.budget < 1 or args.workers < 1:
        parser.error("--runs, --budget and --workers must be >= 1")

    csv_path, md_path = args.out / "experiments.csv", args.out / "summary.md"
    if args.summary_only:
        rows = read_csv(csv_path)
        seeds = sorted({int(r["map_seed"]) for r in rows})
        args.runs = 1 + max((int(r["run"]) for r in rows if r["method"] == "ga"), default=-1)
        elapsed_s = None
    else:
        seeds = list(args.seeds)
        start = time.perf_counter()
        rows = execute(plan(seeds, args.runs, args.budget), args.workers, not args.quiet)
        elapsed_s = time.perf_counter() - start
        write_csv(rows, csv_path)
        rows = read_csv(csv_path)  # one code path for the summary, as with --summary-only
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(summarize(rows, build_meta(args, seeds, elapsed_s)), encoding="utf-8")
    if not args.quiet:
        print(f"{csv_path}\n{md_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
