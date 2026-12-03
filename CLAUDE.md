# Hexplore — Backend

Motor (Python) y API (FastAPI) de Hexplore: ubicación evolutiva de apiarios con un algoritmo genético.
El frontend vive en otro repositorio (moissdev/hexplore-frontend); lo único compartido es el contrato de la API.

## Lee primero
1. docs/03-flujo-de-trabajo.md — reglas, permisos y protocolo de sesión.
2. docs/PROGRESS.md — dónde vamos y qué sigue en este repositorio.
3. docs/01-propuesta.md — modelo del problema (fuente de verdad).
4. docs/02-tecnico.md — arquitectura, algoritmos, contrato de la API y pruebas.

## Reglas clave
- Nunca hagas commit ni push a main ni a develop; trabaja en feature/* y abre PR.
- No cambies el contrato de la API ni constantes sin registrar en docs/DECISIONS.md.
- No inventes valores numéricos; usa hexplore_engine/config.py.
- El motor (hexplore_engine) no importa nada de FastAPI.
- Pruebas en verde antes de cada commit.
- Al terminar, actualiza docs/PROGRESS.md.

## Comandos
- Pruebas: `pytest -m "not slow"` · todas: `pytest`
- Lint: `ruff check .`
- Servidor local: `uvicorn app:app --reload --port 8000`
- Desempeño: `python scripts/benchmark.py`
