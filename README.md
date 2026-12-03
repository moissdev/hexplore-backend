# hexplore-backend

Motor (Python) y API (FastAPI) de **Hexplore**: ubicación evolutiva de apiarios con un algoritmo genético.
La interfaz vive en [hexplore-frontend](https://github.com/moissdev/hexplore-frontend); lo único compartido es el contrato de la API (`docs/02-tecnico.md` §6).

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

## Documentación

- `docs/01-propuesta.md` — modelo del problema.
- `docs/02-tecnico.md` — arquitectura, algoritmos y contrato de la API.
- `docs/03-flujo-de-trabajo.md` — ramas, checkpoints y reglas de trabajo.
- `docs/DECISIONS.md` — registro de decisiones.
- `docs/PROGRESS.md` — bitácora de este repositorio.
