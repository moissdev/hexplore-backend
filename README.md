# hexplore-backend

Motor (Python) y API (FastAPI) de **Hexplore**: ubicación evolutiva de apiarios con un algoritmo genético.
La interfaz vive en [hexplore-frontend](https://github.com/moissdev/hexplore-frontend); lo único compartido es el contrato de la API (`docs/02-tecnico.md` §6).

**Producción:** https://hexplore-backend.vercel.app (rama `main`; la rama `develop` genera vistas previas protegidas por Vercel Authentication).

## Endpoints (contrato en `docs/02-tecnico.md` §6)

| Endpoint | Descripción | Tiempo típico en producción |
|---|---|---|
| `GET /api/health` | Estado y versión del motor | < 0.1 s |
| `GET /api/parameters` | Parámetros de solo lectura para la interfaz (§6.2) | < 0.1 s |
| `GET /api/map?seed={int}&v={versión}` | Mapa de 200 × 200 celdas de la semilla (§6.3) | < 1 s |
| `GET /api/run?seed={int}&v={versión}` | Algoritmo genético completo: historial y top 3 (§6.4) | 8–12 s la primera vez; inmediato desde la caché del CDN |

`seed` es un entero en [0, 2^31 − 1]; `v` es opcional y solo sirve para invalidar la caché. `/map` y `/run` son deterministas y se guardan en el CDN (`Cache-Control: public, s-maxage=31536000, immutable`).

## Requisitos

- Python 3.12 (ver `.python-version`)

## Puesta en marcha local

```bash
python -m venv .venv
# Windows (PowerShell): .venv\Scripts\Activate.ps1
# Linux/macOS:          source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app:app --reload --port 8000
```

Comprobación: `GET http://localhost:8000/api/health` → `{"status": "ok", "engine_version": "1.0.0"}`.

## Calidad

```bash
ruff check .
pytest -m "not slow"   # todas: pytest
```

## Desempeño

```bash
python scripts/benchmark.py                                   # servidor local en :8000
python scripts/benchmark.py --base-url https://hexplore-backend.vercel.app
```

Compara `/map` y `/run` con los presupuestos de `docs/02-tecnico.md` §7 y evita la caché del CDN con un `v` único.

## Evaluación experimental

```bash
python scripts/run_experiments.py                              # mapas 1001–1010, 30 corridas, todos los núcleos
python scripts/run_experiments.py --seeds 1001,1002 --runs 5 --workers 2 --out /tmp/prueba
python scripts/run_experiments.py --summary-only               # rehace summary.md desde el CSV
```

Compara el AG con la búsqueda aleatoria y la heurística voraz (`docs/02-tecnico.md` §5.8 y §9, D60). Los resultados versionados están en `results/experiments.csv` y `results/summary.md`.

## Documentación

- `docs/01-propuesta.md` — modelo del problema.
- `docs/02-tecnico.md` — arquitectura, algoritmos y contrato de la API.
- `docs/03-flujo-de-trabajo.md` — ramas, checkpoints y reglas de trabajo.
- `docs/DECISIONS.md` — registro de decisiones.
- `docs/PROGRESS.md` — bitácora de este repositorio.
