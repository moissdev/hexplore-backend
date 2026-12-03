# Bitácora de avance — hexplore-backend

## Estado actual
- Milestone: M1 · Mapa
- Último checkpoint terminado: C1.1
- Siguiente checkpoint: C1.2
- Versión del motor: 1.0.0
- Versiones de documentos: 01 v1.0 · 02 v1.2 · 03 v1.0
- Issues cross-repo abiertos: ninguno

## Entradas (la más reciente arriba)

### 2026-12-03 · C1.1
- Hecho: `config.py` con todas las constantes de §4 (una por línea) más las de D14; `rng.py` (`validate_seed`, `map_rng`, `ga_rng`, `baseline_rng` según §5.1); `noise.py` (Perlin vectorizado con gradientes aleatorios, suavizado quíntico y desplazamiento aleatorio por octava; `fractal_noise` normalizado a [0, 1]); `pathfinding.py` (A* de 8 vecinos con heurística octil admisible, desempates deterministas, `path_cost` y `octile_distance`). 93 pruebas nuevas, entre ellas una que compara `config.py` contra el bloque de §4 del documento y otra que compara el A* contra un Dijkstra de referencia en 25 cuadrículas aleatorias.
- Verificado: con Python 3.12, `ruff check .` sin errores; `pytest -m "not slow"` con 95 pruebas en verde; `pytest -m slow` con 4 pruebas en verde.
- Desempeño (contenedor de 2 núcleos): campo de ruido de 200 × 200 con 4 octavas en ~10 ms; A* sobre 200 × 200 con agua y un camino previo de costo 0.3 en ~90 ms por búsqueda (~0.1–0.13 s en el peor caso medido).
- Decisiones: D14 (dominio de semilla y parámetros del ruido en `config.py`, lacunaridad 2.0) y D15 (A* con 8 vecinos). `02-tecnico.md` pasa a v1.2.
- Pendientes de sincronización: copiar `02-tecnico.md` v1.2 y `DECISIONS.md` (D13–D15) al repositorio del frontend y subir `02-tecnico.md` v1.2 al proyecto de Claude (la v1.1 ya está en el proyecto).
- Notas:
  - NumPy rellena con ceros la entropía de `SeedSequence`, así que `[seed, 1]` y `[seed, 1, 0]` dan el mismo flujo: con §5.1 tal como está, la corrida experimental 0 del AG reproduce la corrida normal de esa semilla. Queda documentado en `tests/test_rng.py`; no afecta el uso normal.
  - Riesgo para C1.2: con unas 5 búsquedas A* por mapa, los caminos consumen ~0.5 s del objetivo de < 1 s de `GET /api/map`. Si el generador completo no cabe, opciones a decidir: A* ponderado (W > 1, caminos casi óptimos y mucho más rápido) o buscar sobre una cuadrícula más gruesa.
- Siguiente paso concreto: C1.2, implementar `mapgen.py` según §5.2 (agregar a `config.py` la escala de 4–6 km y los costos de caminos 4, 20 y 0.3) con la validación de 50 semillas.

### 2026-12-03 · C0.1
- Hecho: estructura base de `02-tecnico.md` §3.1 (sin módulos de checkpoints futuros); `CLAUDE.md`; copias canónicas en `docs/`, `DECISIONS.md` y esta bitácora; `pyproject.toml` (ruff + pytest con marcador `slow`); `requirements.txt` y `requirements-dev.txt` con versiones fijadas; `hexplore_engine/config.py` con `ENGINE_VERSION`; FastAPI con `GET /api/health` (`app.py`, `hexplore_api/routes.py`, `hexplore_api/schemas.py`); 6 pruebas (contrato de `/api/health` y aislamiento del motor respecto de FastAPI).
- Verificado: con Python 3.12, `ruff check .` sin errores, `pytest -m "not slow"` con 6 pruebas en verde, y `uvicorn app:app --port 8000` responde `{"status":"ok","engine_version":"1.0.0"}` en `/api/health`.
- Decisiones: D13 (`uvicorn` como dependencia de desarrollo).
- Pendientes de sincronización: sincronizar `02-tecnico.md` v1.1 (§1 agrega `uvicorn`, D13) con el repositorio del frontend y con el proyecto de Claude; copiar `DECISIONS.md` (con D13) al repositorio del frontend.
- Notas: Starlette emite `StarletteDeprecationWarning` porque `TestClient` usa `httpx` (sugiere `httpx2`). Es solo una advertencia; se mantiene `httpx` porque §1 lo especifica. Si se vuelve error en una versión futura, se registrará la decisión.
- Siguiente paso concreto: C1.1, completar `config.py` con §4 e implementar `rng.py`, `noise.py` y `pathfinding.py` con sus pruebas.
