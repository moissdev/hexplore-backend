# Registro de decisiones

Copia idéntica en `docs/` de ambos repositorios. D1–D12 provienen de `02-tecnico.md` §13.

## D1 · Ejecución completa + reproducción (sin streaming)
- Razón: corrida corta; permite pausar y retroceder al presentar; funciona en cualquier hosting; habilita caché.

## D2 · Doble resolución (100 m visual, 200 m evaluación)
- Razón: contornos detallados sin cuadruplicar el costo (≈5 s frente a ≈18 s medidos).

## D3 · Proporciones por cuantiles
- Razón: cualquier semilla respeta exactamente las proporciones.

## D4 · Semilla única deriva mapa y AG
- Razón: reproducibilidad total; facilita demostración y pruebas.

## D5 · Reglas de Deb + aptitud ponderada
- Razón: la prioridad de la factibilidad no depende de los pesos.

## D6 · `B_ref` = beneficio potencial del mapa
- Razón: escala el beneficio a un rango comparable con los demás términos (con `v·ΣK` el beneficio quedaba en ~0.16 y los términos secundarios dominaban).

## D7 · Aptitud 0 sin apiarios activos
- Razón: evita premiar la solución vacía.

## D8 · Motor puro separado de la API
- Razón: pruebas sencillas y experimentos locales.

## D9 · Dos proyectos Vercel + rewrites
- Razón: mismo origen sin CORS.

## D10 · Sin base de datos
- Razón: el resultado depende solo de la semilla.

## D11 · Dos repositorios (backend y frontend)
- Razón: separación clara de sesiones y despliegues; el contrato de la API es la única dependencia entre ambos.

## D12 · El frontend obtiene `ENGINE_VERSION` de la API
- Razón: actualizar el motor no exige cambios en el frontend.

## D13 · 2026-12-03 · `uvicorn` como dependencia de desarrollo
- Contexto: `02-tecnico.md` §3.3 y `CLAUDE.md` usan `uvicorn app:app --reload --port 8000` para el servidor local, pero §1 no lista `uvicorn` entre las dependencias de desarrollo.
- Decisión: agregar `uvicorn` a `requirements-dev.txt` (solo desarrollo; Vercel no lo necesita).
- Alternativas: `fastapi[standard]` (arrastra más paquetes de los necesarios); no incluirlo (el comando documentado no funcionaría tras `pip install -r requirements-dev.txt`).
- Impacto: `requirements-dev.txt`; `02-tecnico.md` §1 debe agregar `uvicorn` a «Dependencias de desarrollo» (v1.1). Sin cambios de contrato ni de constantes.
- Aprobada por: Moisés.

## D14 · 2026-12-03 · Dominio de la semilla y parámetros del ruido en `config.py`
- Contexto: `02-tecnico.md` exige que toda constante numérica viva en `config.py` (§4), pero el dominio de la semilla (§5.1) y los parámetros del ruido (§5.2, paso 1) solo aparecían en el texto. La lacunaridad (multiplicador de frecuencia entre octavas) no estaba definida.
- Decisión: agregar `SEED_MIN = 0`, `SEED_MAX = 2**31 - 1`, `NOISE_OCTAVES = 4`, `NOISE_PERSISTENCE = 0.5` y `NOISE_LACUNARITY = 2.0` a `config.py` y a §4. Las demás constantes del generador (escala de 4–6 km, costos de caminos) se agregarán en C1.2, donde se usan.
- Alternativas: dejarlas como literales en `rng.py` y `noise.py` (rompe la regla de un solo lugar para las constantes); otra lacunaridad (2.0 es el valor estándar del ruido fractal).
- Impacto: `hexplore_engine/config.py`; `02-tecnico.md` §4 y §5.2 (v1.2). Sin cambios de contrato.
- Aprobada por: Moisés.

## D15 · 2026-12-03 · A* con 8 vecinos
- Contexto: `02-tecnico.md` §5.2 no definía la conectividad del A* que traza los caminos; afecta su forma y la validación de conectividad entre poblados.
- Decisión: 8 vecinos. El costo de un paso es el costo de la celda destino por la longitud del paso (1 ortogonal, √2 diagonal). La heurística es la distancia octil por el costo mínimo de la matriz, que es admisible.
- Alternativas: 4 vecinos (caminos en escalera, más largos y con más celdas de camino, lo que eleva la proporción de `camino`).
- Impacto: `hexplore_engine/pathfinding.py`; `02-tecnico.md` §5.2 (v1.2). La validación de conectividad de C1.2 debe usar la misma vecindad de 8.
- Aprobada por: Moisés.

## D16 · 2026-12-05 · Detalles del generador del mapa (§5.2)
- Contexto: §5.2 dejaba sin definir varios detalles del generador y sus valores numéricos no estaban en `config.py`. Un prototipo mostró que agrupar parcelas de forma encadenada (≤ 1 km entre parcelas vecinas) forma un grupo con el 34–51 % de los cultivos, lo que hace incontrolable la fracción intensiva.
- Decisión:
  1. Pasar a `config.py` (y a §4) todos los valores de §5.2: escala del ruido, cuantiles y separación de poblados, radio urbano, costos de caminos, caminos al borde, tamaño de parcelas, decaimiento por distancia a camino, radio de grupos intensivos y distancias de validación.
  2. Elevación y humedad sortean cada una su escala en [4, 6] km.
  3. Pendiente = magnitud del gradiente de la elevación normalizada a [0, 1] (dividida entre su máximo).
  4. Cauce: nace en una celda al azar con elevación ≥ cuantil 0.90 y avanza a la vecina más baja no visitada (aunque suba) hasta el borde o un lago.
  5. Mancha urbana por puntaje `min_i(d_i/r_i)·(1 + 0.5·(ruido − 0.5))`, tomando las celdas de menor puntaje hasta `TARGETS["urbana"]`.
  6. Caminos: puente sobre el agua (se pinta `camino`); dentro de la mancha urbana la celda sigue `urbana` y cuenta como red para la validación; el segundo camino al borde va al segundo borde más cercano del mismo poblado.
  7. Parcelas centradas en la celda sorteada; solo pintan celdas libres; se detiene al alcanzar el objetivo.
  8. Grupos intensivos sin encadenamiento (parcelas a ≤ 1 km del centro de una parcela semilla) y nueva validación `intensiva_de_cultivos` ∈ [0.30, 0.50] (`01-propuesta.md` §4.2).
  9. Suavizado: una pasada; solo cuentan las vecinas de vegetación; en empate se conserva la clase.
- Valores nuevos: `RIVER_SOURCE_QUANTILE = 0.90` y `URBAN_NOISE_AMPLITUDE = 0.5`.
- Alternativas: agrupamiento encadenado (descartado por el grupo gigante); pendiente sin normalizar (≈ 0.01, el término 4·pendiente no pesaría).
- Impacto: `hexplore_engine/config.py`, `hexplore_engine/mapgen.py`; `02-tecnico.md` §4 y §5.2 (v1.3). Sin cambios de contrato.
- Aprobada por: Moisés.

## D17 · 2026-12-05 · Parámetro `v` y definición de `road_dist_m`
- Contexto: §6.3 no definía qué hace el backend si `v` no coincide con `ENGINE_VERSION`; §5.3 pedía la distancia «a la celda de camino más cercana» sobre la cuadrícula de evaluación, cuyas celdas (200 m) no son camino o no camino.
- Decisión: `v` es opcional y no se valida (solo cambia la URL para invalidar la caché); vale para `/api/map` y `/api/run`. `road_dist_m` es la distancia euclidiana exacta del centro de cada celda de evaluación al centro de la celda fina de camino más cercana, calculada con `scipy.spatial.cKDTree`.
- Alternativas: responder 422 si `v` no coincide (frágil durante un despliegue); marcar como camino toda celda de evaluación con alguna celda fina de camino y aplicar la transformada de distancia (exagera la cercanía hasta 100 m).
- Impacto: `hexplore_engine/layers.py`, `hexplore_api/routes.py`; `02-tecnico.md` §5.3 y §6.3 (v1.4). Sin cambios en la forma de las respuestas.
- Aprobada por: Moisés.

## D18 · 2026-12-05 · Dependencias de producción también en `pyproject.toml`
- Contexto: al desplegar M1, la función de Vercel fallaba con `ModuleNotFoundError: No module named 'fastapi'`. Cuando existe `pyproject.toml`, Vercel instala las dependencias de su sección `[project]` e ignora `requirements.txt`; el `pyproject.toml` (creado para configurar ruff y pytest) no las declaraba.
- Decisión: declarar en `[project].dependencies` de `pyproject.toml` las mismas dependencias fijadas de `requirements.txt` (`fastapi`, `numpy`, `scipy`, `pydantic`) y agregar `tests/test_dependencies.py`, que falla si ambos archivos difieren. La instalación local no cambia (`pip install -r requirements-dev.txt`).
- Alternativas: usar `pyproject.toml` como única fuente y eliminar `requirements*.txt` (cambia comandos de instalación, README y flujo documentado); quitar la sección `[project]` para que Vercel use `requirements.txt` (depende de un comportamiento no documentado).
- Impacto: `pyproject.toml`, `tests/test_dependencies.py`; `02-tecnico.md` §3.1, §11 y §13 (v1.5). Sin cambios de contrato ni de constantes. El Framework Preset del proyecto de Vercel quedó en «FastAPI» (cambio hecho por Moisés).
- Aprobada por: Moisés.

## D19 · 2026-12-05 · Redondeo de colmenas
- Contexto: `01-propuesta.md` §5 define una ranura activa si `round(colmenas) ≥ 1`. En Python y NumPy, `round` redondea al par (`round(0.5) = 0`, `round(2.5) = 2`, `round(3.5) = 4`), así que el número de colmenas no crece de forma pareja con el gen.
- Decisión: redondear «mitad hacia arriba», `floor(h + 0.5)`, en todo el motor (decodificación, colmenas evaluadas y activación de ranuras). Es coherente con §5.6: las ranuras inactivas sortean colmenas en [0, 0.49], que siempre redondean a 0.
- Alternativas: redondeo al par de Python/NumPy (no monótono).
- Impacto: `hexplore_engine/model.py`, `hexplore_engine/fitness.py`; `02-tecnico.md` §5.5 (v1.6). `01-propuesta.md` no cambia: «round» se interpreta según esta decisión.
- Aprobada por: Moisés.

## D20 · 2026-12-05 · Detalles del algoritmo genético y del top 3 (§5.6–5.7)
- Contexto: §5.6 y §5.7 dejaban sin definir varios detalles de los operadores, del historial y de los conteos.
- Decisión:
  1. Ranuras inactivas al inicializar: posición uniforme en todo el mapa; colmenas uniformes en [0, 0.49].
  2. Torneo: 3 participantes sin repetición.
  3. Alineación: emparejamiento voraz por distancia, primero pares con ambas ranuras activas y después el resto; las ranuras del segundo padre se reordenan según el emparejamiento.
  4. Cada cruce produce 2 hijos BLX-α independientes; sin cruce, los hijos son copias de los padres.
  5. Mejora (paciencia): el nuevo mejor pasa de infactible a factible, su violación baja más de `IMPROVEMENT_EPS` o su aptitud sube más de `IMPROVEMENT_EPS`.
  6. Historial: `best` = aptitud del mejor según Deb; `mean` y `worst` = promedio y mínimo de la aptitud de toda la población (incluidos infactibles).
  7. `best_changes` se registra cuando cambia la configuración decodificada del mejor.
  8. `generations_run` no cuenta la generación 0 (el historial tiene `generations_run + 1` entradas); `evaluations` cuenta evaluaciones reales (las élites no se reevalúan).
  9. Archivo: individuos únicos por configuración decodificada, ordenados por Deb, máximo `ARCHIVE_SIZE`.
  10. Duplicados del top 3: mismo emparejamiento voraz por distancia.
  11. `elapsed_ms` y el *timeout* usan el reloj monotónico; el azar sale solo de la semilla. Una corrida cortada por *timeout* no es reproducible entre máquinas. El reloj es inyectable en las pruebas.
- Además: `run_ga` acepta `max_evaluations` para los experimentos de C5.1 (`EVAL_BUDGET`); solo en ese modo puede terminar con `stop_reason = "budget"`, que la API nunca usa.
- Alternativas: torneo con repetición; contar las élites como evaluaciones; `best` como máximo de aptitud de la población (puede ser un infactible distinto del individuo reportado).
- Impacto: `hexplore_engine/ga.py`, `hexplore_engine/selection.py`; `02-tecnico.md` §5.6–5.7 (v1.7). Sin cambios de contrato.
- Aprobada por: Moisés.

## D21 · 2026-12-05 · Top 3 elegido entre todos los individuos únicos
- Contexto: con `ARCHIVE_SIZE = 50`, al converger la población los 50 mejores individuos únicos eran variantes del mejor a menos de 1 km; el top 3 de §5.7 casi siempre tenía una sola configuración. En 4 semillas, la segunda configuración distinta aparecía en la posición ~3 000–7 400 del orden.
- Decisión: guardar todos los individuos únicos de la corrida (por configuración decodificada) y elegir el top 3 sobre todos ellos; se elimina la constante `ARCHIVE_SIZE`. Sustituye el punto 9 de D20 en cuanto al límite de tamaño.
- Medición: 10 000–22 000 individuos únicos por corrida, ~30–40 MB de memoria y ~0.1 s para elegir el top 3; las corridas siguen en 2.7–6 s.
- Alternativas: archivo de 50 entradas que excluya duplicados durante la corrida (comparar cada hijo contra el archivo en cada generación: más lento y más complejo).
- Impacto: `hexplore_engine/config.py`, `hexplore_engine/ga.py`; `02-tecnico.md` §4, §5.6, §5.7 y §13 (v1.8). Sin cambios de contrato.
- Aprobada por: Moisés.

## D22 · 2026-12-05 · La aptitud normaliza el beneficio con el beneficio alcanzable (`B_alc`)
- Contexto: con `B_ref` (D6, toda la floración del mapa) el término de beneficio aportaba ≤ 0.11 de sus 0.55, porque `B_ref` es ~5 veces el beneficio alcanzable (semilla 4821: B_ref 85 594 MXN, máximo factible ~16 900). Dominaban exposición, acceso y competencia: un solo apiario pequeño junto a un camino superaba a soluciones con 3–5 veces más beneficio. En 6 semillas, la búsqueda aleatoria superó al AG en 1 y la voraz en 4; no se cumplía el criterio de éxito de `01-propuesta.md` §11.
- Decisión: `fitness = w_b · max(0, beneficio) / B_alc + w_e (1 − exposición) + w_a (1 − min(1, acceso / d_ref)) + w_c (1 − competencia)`, **sin tope** en el término de beneficio. `B_alc` = beneficio de una búsqueda voraz de solo beneficio sobre configuraciones factibles (candidatos cada `GREEDY_GRID_STEP` = 4 celdas de evaluación no prohibidas, `GREEDY_START_HIVES` = 20 colmenas, ajuste de colmenas en pasos de `GREEDY_HIVES_STEP` = 5; hasta `N_MAX` apiarios o hasta que el beneficio deje de subir). Se calcula una vez por mapa, de forma diferida. Si no es positivo, `B_alc = B_ref`. Sustituye a D6.
- Validación (semillas 1001–1010 y 4821): el AG supera a la búsqueda aleatoria con las mismas evaluaciones en 11/11 y a la heurística voraz en 11/11; aptitud del mejor entre 0.80 y 0.93 (nunca > 1 aunque el beneficio superó a `B_alc` hasta 23 %); todas las soluciones factibles, con 4–6 apiarios y 18 000–21 000 MXN. `B_alc` cuesta 0.3–0.6 s por mapa.
- Alternativas: condicionar los términos secundarios a la producción (aptitud ~0.18, poco intuitiva); subir el peso del beneficio a 0.85 (cambia los pesos justificados); `B_alc` con tope en 1 (el AG dejaba de buscar más beneficio al alcanzar la estimación).
- Impacto: `hexplore_engine/config.py` (constantes de búsqueda voraz, compartidas con §5.8), `hexplore_engine/fitness.py`, `hexplore_engine/layers.py`; `01-propuesta.md` §8.3 (v1.1); `02-tecnico.md` §4, §5.3, §5.5, §5.8 y §13 (v1.9). La aptitud puede superar 1 en teoría: el frontend no debe asumir un máximo de 1 (issue `cross-repo` en C3.2). La calibración de §9.3 no cambia.
- Aprobada por: Moisés.

## D23 · 2026-12-05 · Detalles de `/api/run` y `/api/parameters`
- Contexto: §6.2 y §6.4 dejaban sin definir el alcance de `elapsed_ms`, el desempate de IDs, la escala del mapa de calor, la precisión de los números y cómo «reutilizar» el mapa.
- Decisión:
  1. `elapsed_ms` = tiempo total del motor en la petición (mapa, capas, `B_alc` y AG).
  2. IDs `A1`, `A2`…: colmenas de mayor a menor; en empate, miel de mayor a menor y luego posición.
  3. `scale_max` fijo `HEATMAP_SCALE_MAX = 2.0`: la intensidad T/K del top 3 llega a 3.5–4.8 solo en unas celdas pobres junto al apiario; con el máximo como escala, casi todo el mapa se vería pálido. Con 2.0, el valor 1 (demanda = floración) queda a la mitad y las tres soluciones comparten escala.
  4. Precisión: aptitud, violación, fracciones e historial con 4 decimales; metros, kg y MXN con 1 decimal (respuesta de ~55–70 KB).
  5. Caché en memoria de mapa, capas y `B_alc` para las últimas 16 semillas (parámetro de operación de la API, no del modelo).
  6. `/api/parameters` toma sus valores de `config.py` (`k_max_kg_ha` = 0.6 / 4 ha; km = m / 1000) y no lleva `Cache-Control` inmutable.
- Alternativas: `elapsed_ms` solo del AG; `scale_max` = máximo de cada solución; números sin redondear.
- Impacto: `hexplore_engine/config.py`, `hexplore_engine/serialize.py`, `hexplore_api/`; `02-tecnico.md` §4, §6.2 y §6.4 (v1.10). La forma del contrato no cambia.
- Aprobada por: Moisés.

## D24 · 2026-12-05 · `MAX_GENERATIONS = 200` (antes 300)
- Contexto: en la vista previa de Vercel, `/api/run` fue ~1.3 veces más lento que en local (semillas 1001 / 4821 / 1007: 5.1 / 9.1 / 10.9 s) y superó el objetivo de 10 s de §7. Las optimizaciones que no cambian resultados (caché de evaluaciones repetidas, emparejamiento más rápido) no dieron mejoras medibles: el 63 % del tiempo es la evaluación del modelo.
- Decisión: bajar `MAX_GENERATIONS` de 300 a 200. En 11 mapas (1001–1010 y 4821), solo 4 pasan de la generación 200 y el mejor ya no mejora salvo 0.0003 en uno (1006). Peor caso local del AG: 7.2 → ~5.8 s; estimado en Vercel con mapa y capas: ~10.9 → ~8.6 s. Se conserva el determinismo.
- Alternativas: `POP_SIZE = 80` (primer ajuste sugerido en §7): el tiempo medio bajó de 4.7 a 3.9 s, pero el peor caso no (la semilla 1008 llegó a 300 generaciones, 7.9 s) y perdió frente a la voraz en 1 mapa; reducir `TIMEOUT_S` (el resultado dependería de la velocidad de la máquina).
- Impacto: `hexplore_engine/config.py`; `/api/parameters` publica `max_generations: 200` (sin cambio de forma); `02-tecnico.md` §4, §6.2, §7 y §13 (v1.11). No se sube `ENGINE_VERSION` porque `/api/run` aún no se había publicado en producción; desde el cierre de M3, todo cambio que altere resultados sube la versión.
- Aprobada por: Moisés.
