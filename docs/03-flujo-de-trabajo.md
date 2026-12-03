# Hexplore — Flujo y reglas de trabajo

> **Para Claude:** este documento define cómo trabajamos: repositorios, fases, checkpoints, ramas, permisos y el protocolo de cada sesión. Léelo completo al iniciar cualquier sesión. Si algo no está definido aquí, pregunta antes de actuar.

**Estado:** v1.0 · **Responsable:** Moisés Pérez Sánchez

---

## 1. Principios

1. **Los documentos son la fuente de verdad.** `01-propuesta.md` (qué y por qué), `02-tecnico.md` (cómo) y este archivo (reglas). Si el código y un documento no coinciden, detente y pregunta.
2. **Una sesión, un repositorio, un checkpoint.** Cada sesión trabaja en un solo repositorio y en un checkpoint con un objetivo y un criterio de terminado claros (sección 4).
3. **Nada se da por hecho si no está en la bitácora.** Cada repositorio tiene su `docs/PROGRESS.md`. Al terminar una sesión se actualiza; la siguiente sesión de ese repositorio empieza leyéndola.
4. **El contrato de la API es lo único que une ambos repositorios.** Ninguna sesión lo cambia sin registrar la decisión, actualizar `02-tecnico.md` y avisar al otro repositorio con un *issue* (sección 7).
5. **No se inventan valores.** Toda constante sale de `02-tecnico.md` §4. Si falta un valor, se pregunta.
6. **Avances pequeños y verificables.** Commits pequeños, pruebas en verde antes de cada commit.

## 2. Repositorios y entornos

| Elemento | Backend | Frontend |
|---|---|---|
| Carpeta local | `C:\Repos\7mo_cuatri\hexplore\hexplore-backend` | `C:\Repos\7mo_cuatri\hexplore\hexplore-frontend` |
| Repositorio de GitHub | https://github.com/moissdev/hexplore-backend | https://github.com/moissdev/hexplore-frontend |
| Proyecto de Vercel | https://hexplore-backend.vercel.app | https://hexplore-frontend.vercel.app |
| Runtime | Python 3.12 (`.python-version`) | Node 24.11.0 (`.nvmrc`) |
| Rama de producción en Vercel | `main` | `main` |
| Variables de entorno | Ninguna | `BACKEND_URL` (local: `http://localhost:8000`; producción: `https://hexplore-backend.vercel.app`) |

- La carpeta `C:\Repos\7mo_cuatri\hexplore\` contiene ambos repositorios, pero **no** es un repositorio. Es la carpeta vinculada al proyecto de Claude, así que las sesiones la ven completa.
- En la raíz de esa carpeta hay un `CLAUDE.md` **no versionado** que explica la estructura y las reglas de trabajo desde ahí.
- **Todo comando de git, pruebas o servidor se ejecuta dentro de la subcarpeta del repositorio** (`hexplore-backend\` o `hexplore-frontend\`), nunca en la raíz.
- Los documentos se leen desde `docs/` del repositorio de la sesión, no desde el otro.
- Para abrir PR e *issues* desde la terminal se usa GitHub CLI (`gh`), autenticado con la cuenta `moissdev`.

## 3. Sesiones y su alcance

| Sesión | Repositorio y carpeta | Alcance | No debe modificar |
|---|---|---|---|
| **Backend** | `hexplore-backend` | Motor, API, pruebas, experimentos, despliegue del backend | El repositorio del frontend |
| **Frontend** | `hexplore-frontend` | Interfaz Next.js, pruebas, despliegue del frontend | El repositorio del backend |
| **Documentación** | Ambas subcarpetas, solo `docs/` y `README.md` | Documentos canónicos, sincronización, reporte y material de presentación | Código (solo lectura) |

Si una sesión necesita algo del otro repositorio (p. ej., el frontend necesita un campo nuevo en la API), **abre un *issue* en el otro repositorio** con la etiqueta `cross-repo` y no lo implementa (sección 7).

## 4. Fases y checkpoints

Cada **milestone** cierra con un PR de `develop` a `main` **en el repositorio que corresponda**. Cada checkpoint tiene un criterio de terminado verificable.

| Milestone | Checkpoint | Repo | Criterio de terminado |
|---|---|---|---|
| **M0 · Base** | C0.1 Estructura de `02-tecnico.md` §3.1, `CLAUDE.md`, docs, ruff + pytest, FastAPI con `/api/health` | Backend | `/api/health` responde en local; pruebas vacías corren; `develop` existe |
| | C0.2 Estructura de §3.2, `CLAUDE.md`, docs, Next.js + Tailwind + Vitest, paleta y fuentes | Frontend | `npm run dev`, `npm test` y `tsc` sin errores; `develop` existe |
| **M1 · Mapa** | C1.1 `config.py`, `rng.py`, `noise.py`, `pathfinding.py` con pruebas | Backend | Pruebas unitarias en verde |
| | C1.2 `mapgen.py` completo con validación | Backend | 50 semillas válidas; proporciones en rango; determinismo |
| | C1.3 `layers.py` y `GET /api/map` | Backend | Contrato §6.3 cumplido; generación < 1 s |
| **M2 · Modelo** | C2.1 `model.py` y `fitness.py` | Backend | Invariantes y **pruebas de calibración** en verde |
| **M3 · AG** | C3.1 `ga.py` y `selection.py` | Backend | Corrida completa < 10 s en local; determinismo |
| | C3.2 `GET /api/run` y `GET /api/parameters` | Backend | Contrato §6.2 y §6.4 cumplidos |
| | C3.3 Despliegue en Vercel | Backend | Endpoints responden en producción dentro del presupuesto |
| **M4 · Interfaz** | C4.1 Layout, `ConfigPanel`, `MapCanvas` (zonas) | Frontend | Mapa dibujado desde `/api/map` (o desde *fixtures* si el backend aún no existe) |
| | C4.2 Ejecución, `EvolutionChart`, `PlaybackControls` | Frontend | Reproducción animada desde `/api/run` |
| | C4.3 `SolutionTabs`, `ResultsPanel`, capa de calor | Frontend | Tres soluciones navegables con sus fichas |
| | C4.4 Responsivo, accesibilidad y despliegue | Frontend | Funciona en móvil; desplegado y conectado al backend de producción |
| **M5 · Evaluación** | C5.1 `baselines.py` y `run_experiments.py` | Backend | `results/summary.md` generado |
| **M6 · Cierre** | C6.1 README de ambos repos, reporte y material de presentación | Documentación | Documentos revisados por Moisés |

**Paralelismo:** M4 puede empezar antes de terminar M3 usando las respuestas de ejemplo de `tests/fixtures/` del frontend, que siguen exactamente el contrato. Al terminar C3.3 se reemplazan por el backend real.

## 5. Documentos compartidos y sincronización

| Archivo | Dónde vive | Quién lo cambia |
|---|---|---|
| `01-propuesta.md`, `02-tecnico.md`, `03-flujo-de-trabajo.md` | Copia idéntica en `docs/` de **ambos** repos y en el proyecto de Claude | Sesión de Documentación, o la sesión que registre una decisión aprobada |
| `DECISIONS.md` | Copia idéntica en `docs/` de ambos repos | Cualquier sesión, con aprobación de Moisés |
| `PROGRESS.md` | Uno **distinto** en cada repo | La sesión de ese repo |

**Regla de sincronización:** cuando cambie un documento compartido:
1. Se edita en el repositorio de la sesión actual, en su rama de trabajo.
2. Se sube el número de versión del documento (línea «Versión del documento»).
3. Se anota en `PROGRESS.md` como pendiente: «Sincronizar `02-tecnico.md` v1.2 con el otro repo y con el proyecto de Claude».
4. Moisés (o la siguiente sesión de Documentación) copia el archivo al otro repositorio y lo vuelve a subir al proyecto de Claude.

Al iniciar una sesión, si la versión de un documento compartido en el repo no coincide con la del proyecto de Claude, **se avisa a Moisés antes de trabajar**.

## 6. Ramas y Pull Requests (en cada repositorio)

- `main`: producción. **Nadie hace commit directo.** Solo recibe PR desde `develop` al cerrar un milestone. Vercel despliega `main` a producción automáticamente.
- `develop`: integración. Vercel crea vistas previas de esta rama.
- `feature/<checkpoint>-<tema>` (p. ej. `feature/c1.2-mapgen`): una rama por checkpoint.
- `docs/<tema>` (p. ej. `docs/sync-02-v1.2`): cambios solo de documentación.
- **PR de checkpoint (`feature/*` → `develop`):** lo abre Claude al cumplir el criterio de terminado; lo fusiona Moisés.
- **PR de milestone (`develop` → `main`):** lo abre Claude con un resumen de lo hecho, pruebas ejecutadas y pendientes; **lo aprueba y fusiona Moisés**. Fusionarlo equivale a desplegar a producción.

## 7. Coordinación entre repositorios

- Toda petición de un repositorio al otro es un **issue** en el repositorio destino con la etiqueta `cross-repo`, por ejemplo:

  ```
  gh issue create --repo moissdev/hexplore-backend --label cross-repo \
    --title "API: agregar campo X a /api/run" --body "Motivo, contrato propuesto y decisión relacionada (D13)."
  ```

- Al iniciar una sesión se revisan los *issues* abiertos con esa etiqueta en el repositorio actual (`gh issue list --label cross-repo`).
- **Cambios de contrato:** decisión registrada → `02-tecnico.md` actualizado → backend implementa primero, solo con cambios compatibles (agregar campos, nunca quitar ni renombrar) → frontend adopta el cambio. Un cambio incompatible exige subir la versión mayor de `ENGINE_VERSION` y aprobación explícita.

## 8. Permisos de Claude

| Acción | Permiso |
|---|---|
| Crear ramas `feature/*` y `docs/*`, editar archivos dentro de su alcance | Permitido |
| Commits en ramas `feature/*` y `docs/*` | Permitido, con pruebas en verde |
| `push` de ramas `feature/*` y `docs/*` | Permitido al terminar el checkpoint |
| Abrir PR `feature/*` → `develop` | Permitido; **fusionar solo Moisés** |
| Abrir PR `develop` → `main` | Permitido; **fusionar solo Moisés** |
| Abrir *issues* `cross-repo` en el otro repositorio | Permitido |
| Commits o push directos a `develop` o `main` | **Prohibido** |
| `push --force`, reescribir historial, borrar ramas remotas | **Prohibido** salvo instrucción explícita |
| Agregar dependencias | Solo con autorización (ver `02-tecnico.md` §1) |
| Cambiar el contrato de la API o constantes del modelo | Solo tras registrar en `DECISIONS.md` y con aprobación |
| Cambiar la configuración de Vercel o sus variables de entorno | Solo con autorización explícita en la sesión |

## 9. Commits y coautoría

- Formato **Conventional Commits** en inglés: `feat(engine): add quantile-based zoning`, `fix(api): …`, `test(model): …`, `docs: …`, `chore: …`.
- Un commit = un cambio coherente; el mensaje explica el *qué* y, si no es obvio, el *por qué*.
- Todos los commits hechos con Claude llevan al final la línea de coautoría:

  ```
  Co-Authored-By: Claude <noreply@anthropic.com>
  ```

  Si la herramienta ya agrega automáticamente una línea de coautoría de Claude, **no se duplica**.
- Nunca se suben secretos (`.env`, `.env.local`, tokens). `.env.example` sí se versiona.

## 10. Protocolo de cada sesión

### 10.1 Al iniciar

1. Confirmar con Moisés el tipo de sesión y el repositorio; a partir de ahí, trabajar solo dentro de su subcarpeta.
2. Leer `CLAUDE.md`, `docs/03-flujo-de-trabajo.md`, `docs/PROGRESS.md` y las secciones relevantes de `01-propuesta.md` y `02-tecnico.md`.
3. `git status`, `git branch` y `git log --oneline -10`; confirmar que el árbol está limpio y actualizado con `develop`.
4. Revisar los *issues* `cross-repo` abiertos.
5. Proponer un **plan breve del checkpoint** (pasos, archivos a tocar, pruebas) y esperar el visto bueno de Moisés antes de escribir código.

### 10.2 Durante

- Trabajar solo dentro del alcance de la sesión y del checkpoint.
- Escribir las pruebas junto con cada módulo (en el motor, preferentemente antes).
- Ante una ambigüedad del diseño, **preguntar**; no decidir en silencio.
- Si se descubre un problema en un documento canónico, proponer la corrección y registrarla en `DECISIONS.md`.

### 10.3 Al terminar

1. Ejecutar todas las pruebas y linters del repositorio.
2. Commit final, push de la rama y PR a `develop` si el checkpoint se completó.
3. Actualizar `docs/PROGRESS.md` con la plantilla de la sección 11, incluidos los pendientes de sincronización y los *issues* abiertos en el otro repositorio.
4. Dar a Moisés un resumen corto: qué se hizo, qué se verificó y qué sigue.

## 11. Plantilla de `PROGRESS.md` (una por repositorio)

```markdown
# Bitácora de avance — hexplore-backend

## Estado actual
- Milestone: M1 · Mapa
- Último checkpoint terminado: C1.1
- Siguiente checkpoint: C1.2
- Versión del motor: 1.0.0
- Versiones de documentos: 01 v1.0 · 02 v1.1 · 03 v0.2
- Issues cross-repo abiertos: ninguno

## Entradas (la más reciente arriba)

### AAAA-MM-DD · C1.1
- Hecho: config.py, rng.py, noise.py, pathfinding.py con 14 pruebas.
- Verificado: pytest -m "not slow" en verde; ruff sin errores.
- Decisiones: ninguna nueva / D13 (ver DECISIONS.md).
- Pendientes de sincronización: ninguno.
- Siguiente paso concreto: implementar mapgen.py según 02-tecnico.md §5.2.
```

## 12. Plantilla de `DECISIONS.md` (idéntico en ambos repositorios)

```markdown
# Registro de decisiones

## D13 · AAAA-MM-DD · Título corto
- Contexto: qué problema apareció.
- Decisión: qué se eligió.
- Alternativas: qué se descartó y por qué.
- Impacto: repositorios, archivos, contrato o constantes que cambian.
- Aprobada por: Moisés.
```

(D1–D12 están resumidas en `02-tecnico.md` §13; se copian aquí al crear el archivo.)

## 13. `CLAUDE.md` de cada repositorio

Claude Code carga este archivo automáticamente en cada sesión.

### 13.1 `hexplore-backend/CLAUDE.md`

```markdown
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
```

### 13.2 `hexplore-frontend/CLAUDE.md`

```markdown
# Hexplore — Frontend

Interfaz (Next.js) de Hexplore: ubicación evolutiva de apiarios con un algoritmo genético.
El backend vive en otro repositorio (moissdev/hexplore-backend); lo único compartido es el contrato de la API.

## Lee primero
1. docs/03-flujo-de-trabajo.md — reglas, permisos y protocolo de sesión.
2. docs/PROGRESS.md — dónde vamos y qué sigue en este repositorio.
3. docs/02-tecnico.md — contrato de la API (§6), frontend (§10) y pruebas.
4. docs/01-propuesta.md — modelo del problema, para entender qué se muestra.

## Reglas clave
- Nunca hagas commit ni push a main ni a develop; trabaja en feature/* y abre PR.
- lib/types.ts refleja exactamente el contrato de docs/02-tecnico.md §6; si necesitas un cambio, abre un issue cross-repo en el backend.
- No escribas ENGINE_VERSION a mano: se obtiene de GET /api/parameters.
- Usa la paleta, tipografía y etiquetas de 02-tecnico.md §10.3 y §10.4.
- Pruebas, lint y tipos en verde antes de cada commit.
- Al terminar, actualiza docs/PROGRESS.md.

## Comandos
- Desarrollo: `npm run dev` (requiere `.env.local` con BACKEND_URL)
- Pruebas: `npm test` · Lint: `npm run lint` · Tipos: `npx tsc --noEmit`
```

