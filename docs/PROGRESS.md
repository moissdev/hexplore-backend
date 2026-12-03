# Bitácora de avance — hexplore-backend

## Estado actual
- Milestone: M0 · Base
- Último checkpoint terminado: C0.1
- Siguiente checkpoint: C1.1
- Versión del motor: 1.0.0
- Versiones de documentos: 01 v1.0 · 02 v1.1 · 03 v1.0
- Issues cross-repo abiertos: ninguno

## Entradas (la más reciente arriba)

### 2026-12-03 · C0.1
- Hecho: estructura base de `02-tecnico.md` §3.1 (sin módulos de checkpoints futuros); `CLAUDE.md`; copias canónicas en `docs/`, `DECISIONS.md` y esta bitácora; `pyproject.toml` (ruff + pytest con marcador `slow`); `requirements.txt` y `requirements-dev.txt` con versiones fijadas; `hexplore_engine/config.py` con `ENGINE_VERSION`; FastAPI con `GET /api/health` (`app.py`, `hexplore_api/routes.py`, `hexplore_api/schemas.py`); 6 pruebas (contrato de `/api/health` y aislamiento del motor respecto de FastAPI).
- Verificado: con Python 3.12, `ruff check .` sin errores, `pytest -m "not slow"` con 6 pruebas en verde, y `uvicorn app:app --port 8000` responde `{"status":"ok","engine_version":"1.0.0"}` en `/api/health`.
- Decisiones: D13 (`uvicorn` como dependencia de desarrollo).
- Pendientes de sincronización: sincronizar `02-tecnico.md` v1.1 (§1 agrega `uvicorn`, D13) con el repositorio del frontend y con el proyecto de Claude; copiar `DECISIONS.md` (con D13) al repositorio del frontend.
- Notas: Starlette emite `StarletteDeprecationWarning` porque `TestClient` usa `httpx` (sugiere `httpx2`). Es solo una advertencia; se mantiene `httpx` porque §1 lo especifica. Si se vuelve error en una versión futura, se registrará la decisión.
- Siguiente paso concreto: C1.1, completar `config.py` con §4 e implementar `rng.py`, `noise.py` y `pathfinding.py` con sus pruebas.
