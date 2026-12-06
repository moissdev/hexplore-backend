# Bitácora de avance — hexplore-backend

## Estado actual
- Milestone: M6 · Cierre (C6.1 terminado; se cierra con el PR `develop` → `main` y la etiqueta `v1.0.0`)
- Último checkpoint terminado: C6.1
- Siguiente checkpoint: ninguno; versión 1.0.0 cerrada. Pendiente fuera del repositorio: reporte en la plantilla de Overleaf (D61). Trabajo futuro: perfiles de pesos (C5.2, D60)
- Versión del motor: 1.0.0
- Versiones de documentos: 01 v1.1 · 02 v1.18 · 03 v1.0 · DECISIONS D1–D61
- Issues cross-repo abiertos: ninguno en ninguno de los dos repositorios

## Entradas (la más reciente arriba)

### 2026-12-06 · C6.1 (sesión de Documentación)
- Hecho: `02-tecnico.md` v1.18 (§5.4 con el costo medido por evaluación, ~0.15 ms con 4 apiarios y ~0.25 ms con 8; §7 con los tiempos de producción de `/api/run`, 7.9–13.3 s la primera vez por semilla; §13); D61; README final (qué hace el motor, resultados de la evaluación, estructura, versión 1.0.0 y autoría). La sincronización de `02` v1.18 y `DECISIONS.md` D1–D61 con el frontend se hace en la misma sesión (rama `docs/c6.1-cierre` de ese repositorio).
- Verificado: `ruff check .` sin errores; `pytest -m "not slow"` en verde, incluida la comparación de `config.py` con §4; los cuatro documentos canónicos son idénticos en ambos repositorios.
- Decisiones: D61 (cierre de la versión 1.0.0; reporte en la plantilla de Overleaf del profesor y sin presentación con diapositivas por ahora).
- Pendientes de sincronización: subir `02-tecnico.md` v1.18 al proyecto de Claude al fusionar.
- Siguiente paso concreto: PR `develop` → `main` (M6), etiqueta `v1.0.0` y Release.

### 2026-12-06 · C5.1
- Hecho: `hexplore_engine/baselines.py` con `random_search` (`EVAL_BUDGET` cromosomas con la distribución inicial del AG y `baseline_rng(seed, k)`) y `greedy_search` (submalla cada 4 celdas, apiarios de 20 colmenas, ajuste en {5…60}, comparación de Deb, determinista); `run_ga(..., timeout_s=None)` para experimentos (por defecto `TIMEOUT_S`); `scripts/run_experiments.py` (procesos con `spawn`, `--seeds`, `--runs`, `--budget`, `--workers`, `--out`, `--summary-only`) que escribe `results/experiments.csv` y `results/summary.md`; sección del README. 27 pruebas nuevas (`tests/test_baselines.py`, `tests/test_run_experiments.py` y 2 en `tests/test_ga.py`).
- Verificado: con Python 3.12, `ruff check .` sin errores; `pytest -m "not slow"` con 317 pruebas en verde; `pytest -m slow` con 66 en verde. `/api/run` de 4821 y 1001 da el mismo JSON (sin `elapsed_ms`) que en `develop`: no cambian resultados ni `ENGINE_VERSION`, así que no hace falta issue cross-repo.
- Resultados (mapas 1001–1010, 30 corridas, 30 000 evaluaciones; 40.6 min con 2 procesos en el contenedor de Claude):
  - AG 0.8362 ± 0.0283, aleatoria 0.6407 ± 0.0343, voraz 0.7745 ± 0.0632 (media de los 10 valores); 100 % de corridas factibles en los tres métodos.
  - El AG supera a la aleatoria en 10 de 10 mapas (Mann–Whitney p < 0.0001) e iguala o supera a la voraz en 10 de 10 (80–100 % de sus corridas por mapa). Criterio de éxito de `01-propuesta.md` §11 cumplido.
  - El AG usa en promedio 15 648 evaluaciones (214 corridas paran por paciencia y 86 en 200 generaciones) frente a 30 000 de la aleatoria; alcanza el 95 % de su aptitud final en la generación 41.8 de media.
  - Mejor solución media del AG: 4.3 apiarios y 91.5 colmenas, con 19 129 MXN de beneficio (voraz: 16 876 MXN).
- Decisiones: D60 (detalles de la evaluación experimental). `02-tecnico.md` pasa a v1.17 (§5.6, §5.8, §9 y §13).
- Pendientes de sincronización: copiar `02-tecnico.md` v1.17 y `DECISIONS.md` (D60) al repositorio del frontend (sesión de Documentación) y subir `02-tecnico.md` v1.17 al proyecto de Claude. Con C5.1 se cumple el criterio de M5: corresponde el PR de milestone `develop` → `main`.
- Notas: los perfiles de pesos («análisis adicional» de `01-propuesta.md` §11) quedaban para un C5.2 opcional, porque requieren pesos aprobados y parametrizar `fitness` sin cambiar la API. Moisés decidió omitirlo por ahora.
- Siguiente paso concreto: PR de M5 (`develop` → `main`) y después C6.1 (M6, Documentación).

### 2026-12-06 · Sincronización de documentos tras M4 (frontend)
- Hecho: `docs/02-tecnico.md` pasa de v1.11 a v1.16 y `docs/DECISIONS.md` de D1–D24 a D1–D59, copiados sin modificar desde `hexplore-frontend/docs/` (`main` del frontend = PR #8, M4 cerrado). `01-propuesta.md` (v1.1) y `03-flujo-de-trabajo.md` (v1.0) ya eran idénticos byte a byte en ambos repositorios; no se tocaron.
- Alcance: D25–D59 son decisiones del frontend. Los cambios de `02-tecnico.md` están en §1, §3.2, §8.2, §10.1–§10.5, §11 y §13; §4 (constantes), §5 (motor) y §6 (contrato) no cambian, así que no hay cambios de código ni de `ENGINE_VERSION`.
- Verificado: con Python 3.12, `ruff check .` sin errores y `pytest -m "not slow"` con 290 pruebas en verde (incluida la que compara `config.py` con el bloque de §4).
- Pendientes de sincronización: ninguno (el proyecto de Claude ya tiene `02-tecnico.md` v1.16).
- Siguiente paso concreto: C5.1, `baselines.py` (§5.8) y `scripts/run_experiments.py` (§9).

### 2026-12-06 · Cierre de M3 (verificación en producción)
- Despliegue: `main` = PR #14 (`0b41c6b`), despliegue de producción `dpl_J5emJ3…` en `READY` (región `iad1`); `develop` y `main` coinciden con lo verificado en C3.3.
- Producción (https://hexplore-backend.vercel.app), medida con el conector de Vercel (el contenedor de Claude no alcanza el dominio desde la terminal, así que `scripts/benchmark.py` no se pudo ejecutar contra producción desde ahí):
  - `/api/health` y `/api/parameters`: 200; `max_generations: 200`.
  - `/api/map?seed=1007`: 200, 53 KB, `Cache-Control: public, immutable`.
  - `/api/run` (tiempo del motor, peticiones en secuencia): 1001 → 7.9 s (paciencia, 126 generaciones); 4821 → 10.5–11.7 s; 1007 → 11.9–12.5 s (ambas en el tope de 200). Mejor aptitud idéntica a la local (0.821 / 0.9271 / 0.8948). Respuestas de 53–69 KB.
  - Caché del CDN: la segunda petición idéntica responde con `x-vercel-cache: HIT` y el mismo cuerpo.
- Hallazgo: con el mismo código, la instancia de producción es ~1.35 veces más lenta que la vista previa de C3.3 (1007: 11.9 frente a 8.8 s; 4821: 10.5 frente a 7.6 s), medidas en secuencia y a la misma hora. `get_deployment` no muestra diferencias de configuración (misma región y tipo de función). Peticiones en paralelo a la misma instancia empeoran los tiempos (Fluid compute comparte CPU).
- Evaluación contra §7: todas las respuestas quedan bajo el corte de 25 s; las semillas que llegan al tope de 200 generaciones superan el objetivo de 10 s en producción (≤ 12.5 s). Mitigaciones vigentes: caché inmutable del CDN (cada semilla se calcula una sola vez) y precarga de las semillas de demostración antes de presentar (§11). Si se requiere cumplir 10 s en producción, opciones a decidir: `MAX_GENERATIONS = 150` (requiere medir la pérdida de aptitud) o una función de Vercel con más CPU (cambio de configuración que requiere autorización y puede depender del plan).
- Hecho: `README.md` con URL de producción, endpoints, tiempos y uso de `scripts/benchmark.py`.
- Pendientes de sincronización: copiar `01-propuesta.md` v1.1, `02-tecnico.md` v1.11 y `DECISIONS.md` (D13–D24) al repositorio del frontend antes de su sesión (el proyecto de Claude ya tiene `01` v1.1 y `02` v1.11).
- Pendiente para Moisés (opcional): `python scripts/benchmark.py --base-url https://hexplore-backend.vercel.app` desde su máquina para medir el tiempo total (red y arranque en frío incluidos).
- Siguiente paso concreto: sesión de Frontend (C0.2: el repositorio del frontend solo tiene README.md; después C4.1 usando moissdev/hexplore-frontend#1); en este repositorio, C5.1 (`baselines.py` y `run_experiments.py`).

### 2026-12-05 · C3.3
- Medición previa en la vista previa de Vercel (`develop`, C3.2) con el conector de Vercel: `/api/health` y `/api/parameters` 200; `/api/run` 200 para 1001 / 4821 / 1007 en 5.1 / 9.1 / **10.9 s** (~1.3 veces más lento que en local), con JSON idéntico al local (determinismo entre entornos) y `Cache-Control: public, immutable` (Vercel consume `s-maxage`).
- Hecho: D24 (`MAX_GENERATIONS = 200`), `/api/map` ya no calcula `B_alc` (queda diferido para `/api/run` en la misma caché: `/map` pasa de ~0.5–0.9 s a ~0.14 s), `scripts/benchmark.py` (mide `/health`, `/parameters`, `/map` y `/run` contra §7 en local o producción; evita la caché del CDN con un `v` único; sin dependencias nuevas) y 11 pruebas nuevas (`tests/test_benchmark.py`). `02-tecnico.md` pasa a v1.11.
- Verificado: con Python 3.12, `ruff check .` sin errores; `pytest -m "not slow"` con 290 pruebas en verde; `pytest -m slow` con 66 en verde. `scripts/benchmark.py` contra `uvicorn` local: `/map` 0.14 s; `/run` 4821 / 1006 / 1007 / 1002 en 5.2–6.3 s (objetivo 10 s).
- Estudio para D24 (11 mapas): `POP_SIZE = 80` bajaba el tiempo medio (4.7 → 3.9 s) pero no el peor caso (7.9 s, 300 generaciones) y perdió frente a la voraz en 1 mapa; `MAX_GENERATIONS = 200` baja el peor caso local de 7.2 a ~5.8 s con pérdida de aptitud ≤ 0.0003 en 1 de 11 mapas.
- Decisiones: D24.
- Coordinación: comentario en moissdev/hexplore-frontend#1 sobre `max_generations: 200`.
- Pendientes de sincronización: copiar `01-propuesta.md` v1.1, `02-tecnico.md` v1.11 y `DECISIONS.md` (D13–D24) al frontend; subir `02-tecnico.md` v1.11 al proyecto de Claude.
- Pendiente: medir la vista previa de esta rama y, tras el PR de M3, producción (incluido el arranque en frío) con `python scripts/benchmark.py --base-url https://hexplore-backend.vercel.app`; registrar el resultado en la siguiente entrada.
- Siguiente paso concreto: cerrar M3 (PR `develop` → `main`) y verificar producción; después, C5.1 (`baselines.py` y `run_experiments.py`).

### 2026-12-05 · C3.2
- Hecho: `GET /api/run` (mapa, capas y `B_alc` reutilizados en una caché de 16 semillas; AG; top 3 con métricas, fichas por apiario y mapa de calor) y `GET /api/parameters` según §6.2 y §6.4; `serialize.py` (`run_to_dict`, `parameters_to_dict`, `quantize_heatmap`); esquemas Pydantic de ambos endpoints; manejador `INTERNAL_ERROR` (500 sin trazas); `HEATMAP_SCALE_MAX = 2.0`. 19 pruebas nuevas (18 rápidas y 1 `slow`).
- Verificado: con Python 3.12, `ruff check .` sin errores; `pytest -m "not slow"` con 279 pruebas en verde; `pytest -m slow` con 66 en verde. Servidor `uvicorn`: `/api/run` para 4821 / 1001 / 1007 en 6.9 / 4.0 / 8.4 s, 72 / 54 / 69 KB, `Cache-Control` inmutable; top 3 con aptitud 0.81–0.93; `/api/parameters` 431 B. Misma semilla → mismo JSON salvo `elapsed_ms`.
- Decisiones: D23 (detalles de `/api/run` y `/api/parameters`). `02-tecnico.md` pasa a v1.10.
- Coordinación: issue `cross-repo` moissdev/hexplore-frontend#1 (aptitud sin tope, curva `best` que puede bajar una vez, escala fija del mapa de calor, IDs, precisión, tiempos).
- Pendientes de sincronización: copiar `01-propuesta.md` v1.1, `02-tecnico.md` v1.10 y `DECISIONS.md` (D13–D23) al frontend; subir `02-tecnico.md` v1.10 al proyecto de Claude.
- Riesgo para C3.3: en local, `/api/run` llega a 8.4 s (semilla 1007, 248 generaciones), cerca del objetivo de 10 s. Si producción no cumple, el primer ajuste documentado (§7) es `POP_SIZE = 80`, que requiere registrar la decisión.
- Siguiente paso concreto: C3.3, medir `/api/run` y `/api/map` en producción contra §7 (cierra M3).

### 2026-12-05 · C3.1 · Recalibración de la aptitud (D22)
- Hecho: estudio de 3 alternativas en 2 mapas (imágenes comparativas para Moisés) y validación de la elegida en 11. Implementación de D22: `achievable_profit` (búsqueda voraz de solo beneficio) en `fitness.py`; `EvalLayers.b_alc` diferido y en caché; la aptitud normaliza con `B_alc` sin tope; constantes `GREEDY_GRID_STEP`, `GREEDY_START_HIVES` y `GREEDY_HIVES_STEP` (compartidas con §5.8). 5 pruebas nuevas; la prueba «AG supera a la búsqueda aleatoria» deja de ser *xfail*.
- Verificado: con Python 3.12, `ruff check .` sin errores; `pytest -m "not slow"` con 261 pruebas en verde; `pytest -m slow` con 65 en verde (incluida AG > aleatoria en 4821 y 1001). Mapa + capas + `B_alc` < 1 s.
- Resultados (semillas 1001–1010 y 4821): AG > aleatoria 11/11 y AG ≥ voraz 11/11; aptitud 0.80–0.93; 4–6 apiarios y 18 000–21 000 MXN; `B_alc` 0.3–0.6 s por mapa.
- Decisiones: D22 (sustituye a D6). `01-propuesta.md` pasa a v1.1 y `02-tecnico.md` a v1.9.
- Pendientes de sincronización: copiar `01-propuesta.md` v1.1, `02-tecnico.md` v1.9 y `DECISIONS.md` (D13–D22) al frontend; subir `01-propuesta.md` v1.1 y `02-tecnico.md` v1.9 al proyecto de Claude. En C3.2, abrir un issue `cross-repo` en el frontend: la aptitud no está acotada a 1.
- Siguiente paso concreto: C3.2, `GET /api/run` y `GET /api/parameters` (contrato §6.2 y §6.4).

### 2026-12-05 · C3.1
- Hecho: `ga.py` (`run_ga` con inicialización, torneo de Deb, alineación de ranuras + BLX-α, mutación gaussiana y encendido/apagado, reparación, élite, paciencia/máximo/timeout, historial, `best_changes` y todos los individuos únicos) y `selection.py` (`greedy_matching`, `is_duplicate`, `top_distinct`). `max_evaluations` listo para C5.1. 33 pruebas nuevas (29 rápidas y 4 `slow`).
- Verificado: con Python 3.12, `ruff check .` sin errores; `pytest -m "not slow"` con 256 pruebas en verde; `pytest -m slow` con 63 en verde, 1 *xfail* documentado (semilla 4821) y 1 *xpass* (semilla 1001). Corridas completas en 6 semillas: 2.6–5.8 s (criterio < 10 s), todas terminan por paciencia (114–248 generaciones), mejor solución factible y 3 configuraciones distintas en el top 3; misma semilla → mismo resultado.
- Decisiones: D20 (detalles del AG y del top 3) y D21 (top 3 sobre todos los individuos únicos; se elimina `ARCHIVE_SIZE`). `02-tecnico.md` pasa a v1.8.
- **Problema de modelo detectado (pendiente de decisión):** `B_ref` (D6) es ~5 veces el beneficio alcanzable (semilla 4821: B_ref 85 594 MXN; máximo factible encontrado ~16 900), así que el término de beneficio aporta ≤ 0.11 de 0.55 y dominan exposición, acceso y competencia. Resultado en 6 semillas (aptitud / apiarios / beneficio):

  | Semilla | AG | Aleatoria (mismas evaluaciones) | Voraz (§5.8) |
  |---|---|---|---|
  | 4821 | 0.368 / 3 / 14 220 | 0.370 / 2 / 3 965 | 0.376 / 1 / 3 796 |
  | 1001 | 0.368 / 4 / 18 915 | 0.355 / 2 / 6 446 | 0.371 / 2 / 7 128 |
  | 1002 | 0.376 / 4 / 17 036 | 0.348 / 2 / 9 632 | 0.370 / 1 / 3 605 |
  | 1003 | 0.395 / 5 / 20 332 | 0.349 / 2 / 8 106 | 0.360 / 1 / 3 820 |
  | 1004 | 0.368 / 4 / 16 907 | 0.339 / 3 / 12 149 | 0.393 / 2 / 6 843 |
  | 7 | 0.387 / 4 / 18 750 | 0.363 / 2 / 4 564 | 0.396 / 2 / 5 469 |

  Un solo apiario pequeño junto a un camino obtiene casi gratis los puntos de exposición, acceso y competencia. Con el modelo actual no se cumpliría el criterio de éxito de `01-propuesta.md` §11. La prueba `test_ga_beats_random_search_with_the_same_evaluations` queda como *xfail* hasta resolverlo.
- Pendientes de sincronización: copiar `02-tecnico.md` v1.8 y `DECISIONS.md` (D13–D21) al frontend; subir `02-tecnico.md` v1.8 al proyecto de Claude.
- Siguiente paso concreto: decidir con Moisés cómo recalibrar la aptitud (cambio de modelo, D22) antes de exponerla en `/api/run` (C3.2).

### 2026-12-05 · C2.1
- Hecho: `model.py` (`Apiary`, `evaluate`, `evaluate_detailed` con miel, exposición, distancia a camino y fracción compartida por apiario, más la intensidad T/K para el mapa de calor) y `fitness.py` (`decode`, `violation`, `fitness`, `score_chromosome`, `deb_better`, `sort_key`). Redondeo de colmenas `floor(h + 0.5)` (D19). 56 pruebas nuevas (55 rápidas y 1 de desempeño `slow`).
- Verificado: con Python 3.12, `ruff check .` sin errores; `pytest -m "not slow"` con 227 pruebas en verde; `pytest -m slow` con 61 en verde. **Calibración idéntica a `01-propuesta.md` §9.3**: selva 34 colmenas, 25.3 kg/colmena, sobrecarga 0.16, 9 171 MXN; intensiva 24 / 4 919; matorral 21 / 3 497; cultivo bajo 17 / 2 086; pastizal no rentable (−2 168); dos apiarios de 30 colmenas a 2 / 4 / 6 km: 1 147 / 6 462 / 13 768 MXN con sobrecarga 0.31 / 0.25 / 0.17. Invariantes de §8.1 en verde.
- Desempeño (contenedor de 2 núcleos): ~0.22 ms por evaluación con 8 apiarios (referencia de §5.4: ~0.16 ms). La optimización (rectángulo envolvente y productos punto) dio resultados idénticos a la implementación directa (diferencia relativa ≤ 4·10⁻¹⁴).
- Decisiones: D19 (redondeo mitad hacia arriba). `02-tecnico.md` pasa a v1.6.
- Pendientes de sincronización: copiar `02-tecnico.md` v1.6 y `DECISIONS.md` (D13–D19) al frontend y subir `02-tecnico.md` v1.6 al proyecto de Claude. Con C2.1 se cierra M2: corresponde el PR de milestone `develop` → `main`.
- Notas: con ~0.22 ms por evaluación, una corrida típica del AG (~19 000 evaluaciones) tomaría ~4 s más la sobrecarga del propio AG; C3.1 medirá la corrida completa contra el límite de 10 s.
- Siguiente paso concreto: C3.1, `ga.py` y `selection.py` (§5.6–5.7).

### 2026-12-05 · Corrección del despliegue de M1 (D18)
- Problema: tras fusionar M1 en `main`, producción respondía 404. Moisés cambió el Framework Preset de Vercel de «Other» a «FastAPI» (Settings → Build and Deployment); desde entonces la función se crea, pero fallaba al arrancar con `ModuleNotFoundError: No module named 'fastapi'` (500 `FUNCTION_INVOCATION_FAILED`). El log de compilación mostraba «Installing required dependencies from pyproject.toml»: Vercel lee `[project].dependencies` y, como `pyproject.toml` no las declaraba, no instaló nada.
- Hecho: dependencias de producción fijadas en `pyproject.toml` (idénticas a `requirements.txt`) y `tests/test_dependencies.py` para que no diverjan. `02-tecnico.md` pasa a v1.5 (§3.1, §11, §13).
- Verificado: ruff sin errores; `pytest -m "not slow"` con 172 pruebas en verde; `pytest -m slow` con 60 en verde. Simulación de Vercel: entorno limpio con Python 3.12 y `uv` instalando solo desde `pyproject.toml` (sin `requirements*.txt`); `app.py` importa y `uvicorn` sirve `/api/health` (200), `/api/map?seed=4821` (200, `Cache-Control` inmutable) y `seed=-1` (422).
- Decisiones: D18 (dependencias de producción también en `pyproject.toml`).
- Pendientes de sincronización: copiar `02-tecnico.md` v1.5 y `DECISIONS.md` (D13–D18) al frontend; subir `02-tecnico.md` v1.5 al proyecto de Claude. Tras fusionar en `main`, comprobar `/api/health` y `/api/map` en https://hexplore-backend.vercel.app.
- Notas: el proyecto de Vercel tiene Vercel Authentication en todas las vistas previas (solo el dominio de producción es público). Cuando el frontend en vista previa llame al backend en vista previa recibirá un error de autenticación; resolverlo en C3.3/C4.4.
- Siguiente paso concreto: C2.1, `model.py` y `fitness.py` (§5.4–5.5).

### 2026-12-05 · C1.3
- Hecho: `layers.py` con `build_layers(grid) -> EvalLayers` (potential, risk, prohibited, capacity, road_dist_m, denominator, b_ref; kernel 61 × 61 compartido y de solo lectura); `serialize.py` (`encode_grid`, `decode_grid`, `map_to_dict`); `GET /api/map` con los modelos Pydantic de §6.3, `Cache-Control` inmutable, 422 por semilla inválida y 500 `MAP_GENERATION_FAILED` sin detalles internos; `hexplore_engine/__init__.py` expone las funciones públicas. 40 pruebas nuevas (37 rápidas y 3 de desempeño `slow`).
- Verificado: con Python 3.12, `ruff check .` sin errores; `pytest -m "not slow"` con 169 pruebas en verde; `pytest -m slow` con 60 pruebas en verde; `uvicorn` sirve `/api/map?seed=4821` con el encabezado de caché y 422 con `seed=-1`.
- Desempeño (contenedor de 2 núcleos): capas ~11 ms; `GET /api/map` ~120 ms por petición; respuesta de ~53 KB. Contrato §6.3 cumplido y generación < 1 s.
- Decisiones: D17 (`v` opcional y sin validar; `road_dist_m` exacta con `cKDTree`). `02-tecnico.md` pasa a v1.4.
- Pendientes de sincronización: copiar `02-tecnico.md` v1.4 y `DECISIONS.md` (D13–D17) al repositorio del frontend y subir `02-tecnico.md` v1.4 al proyecto de Claude. Con C1.3 se cierra M1: corresponde el PR de milestone `develop` → `main`.
- Siguiente paso concreto: C2.1, `model.py` y `fitness.py` (§5.4–5.5) con invariantes y pruebas de calibración de `01-propuesta.md` §9.3.

### 2026-12-05 · C1.2
- Hecho: `mapgen.py` con los pasos 1–8 de §5.2 según D16: campos de elevación y humedad; lagos por cuantil y un cauce; poblados y mancha urbana por puntaje (exactamente 3.5 %); caminos con A* (árbol de expansión mínima + arista extra + 1–2 caminos al borde); parcelas ponderadas por distancia a camino y humedad; grupos intensivos sin encadenamiento; vegetación por cuantiles de humedad; suavizado de mayoría; validación y reintentos. API pública: `generate_map(seed) -> MapResult` (`grid`, `towns`, `proportions`, `attempts`), `validate_map`, `zone_proportions` y `MapGenerationError`. 57 pruebas nuevas (37 rápidas, 50 semillas `slow` y 3 de desempeño `slow`).
- Verificado: con Python 3.12, `ruff check .` sin errores; `pytest -m "not slow"` con 132 pruebas en verde; `pytest -m slow` con 57 pruebas en verde. Las 50 semillas (1000–1049) son válidas al primer intento.
- Desempeño (contenedor de 2 núcleos): ~0.13 s por mapa de media y 0.18 s el peor caso en 50 semillas (objetivo < 1 s). No hizo falta A* ponderado.
- Decisiones: D16 (detalles del generador). `02-tecnico.md` pasa a v1.3.
- Pendientes de sincronización: copiar `02-tecnico.md` v1.3 y `DECISIONS.md` (D13–D16) al repositorio del frontend y subir `02-tecnico.md` v1.3 al proyecto de Claude.
- Notas: en la revisión visual, la mancha urbana sale casi circular (el ruido de modulación usa la escala de 4–6 km, mucho mayor que el radio del poblado) y algunos poblados quedan junto al borde del mapa. Ambos son ajustes estéticos opcionales que requieren una decisión.
- Siguiente paso concreto: C1.3, `layers.py` (§5.3) y `GET /api/map` (§6.3) con generación < 1 s.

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
