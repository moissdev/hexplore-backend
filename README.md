# hexplore-backend

Motor (Python) y API (FastAPI) de **Hexplore**: ubicación evolutiva de apiarios con un algoritmo genético.
La interfaz vive en [hexplore-frontend](https://github.com/moissdev/hexplore-frontend); lo único compartido es el contrato de la API (`docs/02-tecnico.md` §6).

- **App:** https://hexplore-frontend.vercel.app
- **API (producción):** https://hexplore-backend.vercel.app (rama `main`; la rama `develop` genera vistas previas protegidas por Vercel Authentication).
- **Versión:** 1.0.0 (`ENGINE_VERSION`; etiqueta `v1.0.0`).

## Qué hace

A partir de una sola semilla, el motor:

1. **Genera un territorio** de 20 × 20 km en celdas de 100 m (ruido Perlin fractal, cuantiles para las proporciones de zonas, lagos y un río, poblados, caminos con A* y parcelas de cultivo), con validación y reintentos.
2. **Calcula capas de evaluación** en celdas de 200 m: potencial de floración, riesgo por agroquímicos, zonas prohibidas, capacidad y distancia a caminos.
3. **Ejecuta un algoritmo genético** de codificación real (12 ranuras de apiario con posición y colmenas; BLX-α con alineación de ranuras, mutación gaussiana, torneo con reglas de Deb y élite de 2) que decide cuántos apiarios instalar, dónde y con cuántas colmenas.
4. **Evalúa cada solución** con un modelo de producción con saturación: beneficio neto, exposición a agroquímicos, acceso a caminos y competencia entre apiarios, con la sobrecarga como restricción.
5. **Devuelve** el historial de la evolución y las tres mejores soluciones distintas, con métricas por apiario y un mapa de calor de pecoreo.

Todo es determinista: la misma semilla produce el mismo mapa y el mismo resultado. El modelo está en `docs/01-propuesta.md`; la implementación, en `docs/02-tecnico.md` §5.

## Resultados

Evaluación experimental en los mapas 1001–1010, con 30 corridas por método y un presupuesto de 30 000 evaluaciones (`results/summary.md`):

| Método | Aptitud (media ± desv.) | Corridas factibles | Beneficio medio (MXN) |
|---|---|---|---|
| Algoritmo genético | 0.8362 ± 0.0283 | 100 % | 19 129 |
| Búsqueda aleatoria | 0.6407 ± 0.0343 | 100 % | 12 536 |
| Heurística voraz | 0.7745 | 100 % | 16 876 |

El AG supera a la búsqueda aleatoria en los 10 mapas (Mann–Whitney unilateral, p < 0.0001) e iguala o supera a la heurística voraz en los 10, con la mitad de las evaluaciones de la aleatoria.

## Endpoints (contrato en `docs/02-tecnico.md` §6)

| Endpoint | Descripción | Tiempo típico en producción |
|---|---|---|
| `GET /api/health` | Estado y versión del motor | < 0.1 s |
| `GET /api/parameters` | Parámetros de solo lectura para la interfaz (§6.2) | < 0.1 s |
| `GET /api/map?seed={int}&v={versión}` | Mapa de 200 × 200 celdas de la semilla (§6.3) | < 1 s |
| `GET /api/run?seed={int}&v={versión}` | Algoritmo genético completo: historial y top 3 (§6.4) | 8–13 s la primera vez; < 1 s desde la caché del CDN |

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

## Estructura

| Ruta | Contenido |
|---|---|
| `hexplore_engine/` | Motor puro, sin dependencias web: `config.py` (todas las constantes), `rng.py`, `noise.py`, `pathfinding.py`, `mapgen.py`, `layers.py`, `model.py`, `fitness.py`, `ga.py`, `selection.py`, `baselines.py`, `serialize.py` |
| `hexplore_api/` | Endpoints (`routes.py`) y modelos Pydantic del contrato (`schemas.py`) |
| `app.py` | Aplicación FastAPI que sirve Vercel |
| `scripts/` | `benchmark.py` (tiempos) y `run_experiments.py` (evaluación experimental) |
| `results/` | Resultados versionados de la evaluación |
| `tests/` | Pruebas de pytest (las lentas llevan la marca `slow`) |

## Documentación

- `docs/01-propuesta.md` — modelo del problema.
- `docs/02-tecnico.md` — arquitectura, algoritmos y contrato de la API.
- `docs/03-flujo-de-trabajo.md` — ramas, checkpoints y reglas de trabajo.
- `docs/DECISIONS.md` — registro de decisiones.
- `docs/PROGRESS.md` — bitácora de este repositorio.

## Autoría

Proyecto de la materia Fundamentos de Inteligencia Artificial, desarrollado por Moisés Pérez Sánchez ([@moissdev](https://github.com/moissdev)).
