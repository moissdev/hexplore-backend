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

## D25 · 2026-12-06 · Next.js 16.5 desde la plantilla oficial
- Contexto: `02-tecnico.md` §1 decía «Next.js (App Router)» sin versión; al iniciar el frontend, la estable vigente es 16.5.0 (la rama 15 llega a 15.5.29).
- Decisión: Next.js 16.5.0 + React 19.3.1, partiendo de la plantilla `create-next-app@16.5.0` tal cual (App Router, sin `src/`, alias `@/*`, `cacheComponents`, `partialPrefetching`, Tailwind con el *loader* de Turbopack), más los `rewrites` de §2. Versiones fijadas sin `^`.
- Alternativas: Next 15.5 (rama anterior); configuración mínima sin las opciones nuevas de la plantilla.
- Impacto: `package.json`, `next.config.ts`; `02-tecnico.md` §1 (v1.12).
- Aprobada por: Moisés.

## D26 · 2026-12-06 · TypeScript 5.9
- Contexto: la última versión publicada es 7.0 (compilador nuevo); la plantilla de Next 16.5 declara `^5`.
- Decisión: `typescript` 5.9.3 fijo.
- Alternativas: TypeScript 7.x (riesgo de incompatibilidad con el plugin de tipos de Next).
- Impacto: `package.json`; `02-tecnico.md` §1 (v1.12).
- Aprobada por: Moisés.

## D27 · 2026-12-06 · Fuentes locales con `next/font/local`
- Contexto: §10.3 pedía Inter y Space Grotesk «con `next/font`». `next/font/google` descarga las fuentes al compilar; el entorno de Claude no alcanza Google Fonts (403), así que no podría verificar `npm run build`.
- Decisión: `next/font/local` con los archivos `.woff2` variables (eje de peso, subconjunto latino, que cubre el español) tomados de `@fontsource-variable/inter` 5.3.0 y `@fontsource-variable/space-grotesk` 5.3.0, versionados en `app/fonts/` con su licencia OFL. Los paquetes no se instalan como dependencias.
- Alternativas: `next/font/google` (más directo, sin archivos binarios, pero el build depende de la red).
- Impacto: `app/fonts/`, `app/layout.tsx`; `02-tecnico.md` §3.2 y §10.3 (v1.12).
- Aprobada por: Moisés.

## D28 · 2026-12-06 · Node 24 por `.nvmrc` y `engines`
- Contexto: `03-flujo-de-trabajo.md` §2 fija Node 24.11.0, pero el proyecto de Vercel del frontend estaba configurado con Node 26.x.
- Decisión: `.nvmrc` = `24.11.0` y `"engines": { "node": "24.x" }` en `package.json`; Vercel respeta `engines` por encima de la configuración del proyecto.
- Alternativas: cambiar la versión de Node en el panel de Vercel (cambio de configuración).
- Impacto: `.nvmrc`, `package.json`; `02-tecnico.md` §1, §3.2 y §11 (v1.12).
- Aprobada por: Moisés.

## D29 · 2026-12-06 · Comportamiento sin `BACKEND_URL`
- Contexto: §11 no decía qué pasa si falta `BACKEND_URL`; además sugería que Preview apuntara a la vista previa del backend, que tiene Vercel Authentication y respondería con error de autenticación.
- Decisión: en Vercel (`VERCEL=1`), si falta `BACKEND_URL` el build falla con un mensaje claro; fuera de Vercel (desarrollo y pruebas) se usa `http://localhost:8000`. En Vercel, `BACKEND_URL=https://hexplore-backend.vercel.app` en Production y en Preview.
- Alternativas: exigirla siempre, también en local; usar el valor por defecto siempre (un despliegue mal configurado fallaría en silencio en cada petición).
- Impacto: `next.config.ts`, `lib/backend-url.ts`; `02-tecnico.md` §3.2 y §11 (v1.12).
- Aprobada por: Moisés.

## D30 · 2026-12-06 · Fuente única de la paleta
- Contexto: §10.3 define los colores, pero la interfaz los usa en CSS (Tailwind) y en canvas/SVG (JavaScript).
- Decisión: los colores de la interfaz son *tokens* de Tailwind en `@theme` de `app/globals.css` (`bg`, `panel`, `border`, `ink`, `ink-muted`, `accent`, `accent-dark`, `marker`, `marker-ink`); los de zonas y del marcador viven en `lib/palette.ts`. Una prueba verifica que `lib/palette.ts` coincide con §10.3.
- Alternativas: duplicar todos los colores en CSS y en TypeScript.
- Impacto: `app/globals.css`, `lib/palette.ts`, `tests/palette.test.ts`; `02-tecnico.md` §10.3 (v1.12).
- Aprobada por: Moisés.

## D31 · 2026-12-06 · Configuración de Vitest
- Contexto: §8.2 no fijaba el entorno ni la ubicación de las pruebas.
- Decisión: entorno `node`; pruebas en `tests/**/*.test.ts`; alias `@` con `resolve.alias` (sin `vite-tsconfig-paths`). jsdom y Testing Library se piden en C4.x, cuando haya componentes que probar.
- Alternativas: instalar jsdom y Testing Library desde C0.2.
- Impacto: `vitest.config.ts`; `02-tecnico.md` §3.2 y §8.2 (v1.12).
- Aprobada por: Moisés.

## D32 · 2026-12-06 · `AGENTS.md` generado por Next.js
- Contexto: Next.js 16 escribe `AGENTS.md` (reglas para agentes y avisos de actualización) en cada `npm run dev`; si no se versiona, el árbol queda con un archivo sin rastrear.
- Decisión: versionar `AGENTS.md` tal cual lo genera Next. `CLAUDE.md` sigue siendo el punto de entrada (§13.2 de `03-flujo-de-trabajo.md`, sin cambios).
- Alternativas: agregarlo a `.gitignore`.
- Impacto: `AGENTS.md`; `02-tecnico.md` §3.2 y §13 (v1.12).
- Aprobada por: Moisés.

## D33 · 2026-12-06 · Mapa inicial generado al cargar
- Contexto: §10.1 pedía al cargar solo `/api/parameters` y una semilla aleatoria, con el mapa vacío hasta pulsar «Generar mapa».
- Decisión: al cargar, además, se pide `/api/map` de la semilla sorteada. «Generar mapa» sirve para cualquier otra semilla.
- Alternativas: seguir §10.1 al pie de la letra (mapa vacío al inicio).
- Impacto: `components/HexploreApp.tsx`; `02-tecnico.md` §10.1 (v1.13).
- Aprobada por: Moisés.

## D34 · 2026-12-06 · Semilla aleatoria en 0–999 999
- Contexto: §10.1 no fijaba el rango de la semilla aleatoria; el dominio válido es `[0, 2^31 − 1]`.
- Decisión: la semilla aleatoria se sortea en el cliente con `crypto.getRandomValues` en 0–999 999 (fácil de leer y dictar al presentar; sin diferencias de hidratación entre servidor y cliente). El campo acepta todo el dominio.
- Alternativas: sortear en todo el dominio de 31 bits.
- Impacto: `lib/seed.ts`; `02-tecnico.md` §10.1 (v1.13).
- Aprobada por: Moisés.

## D35 · 2026-12-06 · Dibujo del mapa
- Contexto: §10.2 decía «canvas de zonas + capa SVG» sin resolución ni escalado.
- Decisión: canvas de 200 × 200 px (un píxel por celda fina) escalado por CSS con `image-rendering: pixelated` y lado responsivo; encima, un SVG con `viewBox="0 0 20000 20000"` (metros del contrato) para los apiarios de C4.2. Sin marcadores de poblado: la mancha urbana ya los muestra.
- Alternativas: canvas a resolución de pantalla con suavizado.
- Impacto: `components/MapCanvas.tsx`, `lib/raster.ts`; `02-tecnico.md` §10.2 (v1.13).
- Aprobada por: Moisés.

## D36 · 2026-12-06 · Leyenda del mapa (`MapLegend`)
- Contexto: §10.2 no incluía una leyenda de zonas.
- Decisión: componente `MapLegend` con muestra de color, etiqueta de §10.4 y porcentaje del mapa (`stats.proportions`).
- Alternativas: leyenda dentro de `MapCanvas`.
- Impacto: `components/MapLegend.tsx`; `02-tecnico.md` §10.2 (v1.13).
- Aprobada por: Moisés.

## D37 · 2026-12-06 · Parámetros de solo lectura
- Contexto: §10.2 pedía «parámetros de solo lectura» sin decir cuáles ni cómo.
- Decisión: se muestran los 7 de `visible` con etiqueta, valor en formato es-MX y texto de ayuda visible (no *tooltip*, por accesibilidad); los `internal` no se muestran en C4.1.
- Alternativas: sección plegable «Parámetros internos».
- Impacto: `components/ConfigPanel.tsx`, `lib/labels.ts`, `lib/format.ts`; `02-tecnico.md` §10.2 (v1.13).
- Aprobada por: Moisés.

## D38 · 2026-12-06 · Módulos adicionales de `lib/`
- Contexto: §3.2 listaba los módulos de `lib/`; la validación de semillas, el *raster* de zonas y el formato de números no tenían lugar.
- Decisión: `lib/seed.ts`, `lib/raster.ts` y `lib/format.ts`, como funciones puras probadas sin DOM.
- Alternativas: esa lógica dentro de los componentes.
- Impacto: `lib/`; `02-tecnico.md` §3.2 (v1.13).
- Aprobada por: Moisés.

## D39 · 2026-12-06 · Componentes sin pruebas de DOM por ahora
- Contexto: D31 dejó jsdom y Testing Library para cuando hubiera componentes.
- Decisión: en C4.1 toda la lógica se prueba en `lib/` con Vitest en Node; los componentes se verifican en el navegador con capturas. Se reevalúa en C4.2–C4.3.
- Alternativas: autorizar `jsdom` y `@testing-library/react`.
- Impacto: ninguno en dependencias; `02-tecnico.md` §8.2 (v1.13).
- Aprobada por: Moisés.

## D40 · 2026-12-06 · *Fixtures* generadas con el backend local
- Contexto: §3.3 y la nota de traspaso proponían respuestas reales de la semilla 4821 como *fixtures*.
- Decisión: `tests/fixtures/parameters.json` y `tests/fixtures/map-4821.json` se generan con `TestClient` del backend en `main` (`0b41c6b`, motor 1.0.0), sin red; el backend es determinista, así que coinciden con producción. `run-4821.json` se agrega en C4.2.
- Alternativas: descargarlas de producción.
- Impacto: `tests/fixtures/`; `02-tecnico.md` §8.2 (v1.13).
- Aprobada por: Moisés.

## D41 · 2026-12-06 · `/run` usa la semilla del mapa visible
- Contexto: §10.1 no decía qué semilla se ejecuta si el campo cambió después de generar el mapa.
- Decisión: «Ejecutar algoritmo» se activa cuando hay un mapa y corre la semilla de ese mapa. Generar otro mapa descarta la corrida anterior.
- Alternativas: correr la semilla escrita en el campo.
- Impacto: `components/HexploreApp.tsx`, `components/ConfigPanel.tsx`; `02-tecnico.md` §10.1 (v1.14).
- Aprobada por: Moisés.

## D42 · 2026-12-06 · Espera de `/run`
- Contexto: en producción, la primera corrida de cada semilla tarda 8–12.5 s (después queda en la caché del CDN); el backend corta a los 25 s.
- Decisión: panel de espera con contador de segundos, el texto «La primera ejecución de cada semilla tarda de 5 a 15 s; después queda en caché» y botón «Cancelar». Límite en el cliente de 60 s con mensaje propio.
- Alternativas: sin límite en el cliente.
- Impacto: `lib/api.ts`, `components/EvolutionPanel.tsx`; `02-tecnico.md` §10.1 (v1.14).
- Aprobada por: Moisés.

## D43 · 2026-12-06 · Velocidad de la reproducción
- Contexto: §10.2 fijaba velocidades 1×/2×/4× sin decir cuánto es 1×.
- Decisión: 1× = 20 generaciones/s (≈10 s para 201 entradas), 2× = 40, 4× = 80. La reproducción arranca sola al llegar la respuesta y se detiene al final; «Reproducir» desde el final vuelve a la generación 0.
- Alternativas: 1× = 10 generaciones/s (≈20 s).
- Impacto: `lib/playback.ts`; `02-tecnico.md` §10.1 (v1.14).
- Aprobada por: Moisés.

## D44 · 2026-12-06 · Apiarios durante la reproducción
- Contexto: el historial solo trae los apiarios del mejor cuando cambia (`best_changes`).
- Decisión: en la generación g se dibuja el mejor vigente (último `best_changes` con `generation ≤ g`). Marcador `#F2B544` con borde `#1F1D18` y área proporcional a las colmenas (radio de 150 a 300 m en el mapa), más un círculo punteado de radio `lambda_km` tomado de `/api/parameters`.
- Alternativas: marcador de tamaño fijo; radio de 2 km escrito en el código.
- Impacto: `lib/playback.ts`, `components/ApiaryMarkers.tsx`; `02-tecnico.md` §10.2 (v1.14).
- Aprobada por: Moisés.

## D45 · 2026-12-06 · Gráficas de evolución
- Contexto: la aptitud no está acotada a 1 (D22) y la curva del mejor puede bajar una vez (D20); issue moissdev/hexplore-frontend#1.
- Decisión: dos gráficas SVG con el mismo eje X. Aptitud: mejor (acento, sólida), promedio (texto principal) y peor (texto secundario, discontinua), con eje Y de `min(worst)` a `max(best)` redondeado a marcas legibles. Proporción de factibles: 0–100 %, más baja. Ejes fijos para toda la corrida; las curvas avanzan hasta la generación actual, con una línea vertical que la marca. Nota visible sobre la posible bajada del mejor.
- Alternativas: una sola gráfica; curvas completas desde el inicio con solo el marcador.
- Impacto: `lib/chart.ts`, `components/EvolutionChart.tsx`; `02-tecnico.md` §10.2 (v1.14).
- Aprobada por: Moisés.

## D46 · 2026-12-06 · Tres columnas en pantallas anchas
- Contexto: con la evolución bajo el mapa, mapa y gráficas no caben a la vez en pantalla durante la reproducción.
- Decisión: contenedor `max-w-7xl`; desde 1280 px, tres columnas: configuración (18 rem), mapa y evolución (24 rem). Por debajo de 1280 px, la evolución va bajo el mapa.
- Alternativas: evolución siempre bajo el mapa.
- Impacto: `components/HexploreApp.tsx`, `components/Header.tsx`; `02-tecnico.md` §10.2 (v1.14).
- Aprobada por: Moisés.

## D47 · 2026-12-06 · `lib/playback.ts` y `lib/chart.ts`
- Contexto: D38 dejó la lógica en funciones puras de `lib/`.
- Decisión: `playback.ts` (reductor de reproducción y mejor vigente por generación) y `chart.ts` (escalas, marcas y trazos SVG).
- Alternativas: lógica dentro de los componentes.
- Impacto: `lib/`; `02-tecnico.md` §3.2 (v1.14).
- Aprobada por: Moisés.

## D48 · 2026-12-06 · *Fixture* `run-4821.json`
- Contexto: D40 dejó `/run` para C4.2.
- Decisión: `tests/fixtures/run-4821.json` (70 KB) generado con `TestClient` del backend en `main` (`0b41c6b`, motor 1.0.0).
- Alternativas: ninguna relevante.
- Impacto: `tests/fixtures/`.
- Aprobada por: Moisés.

## D49 · 2026-12-06 · jsdom sigue diferido
- Contexto: D39 pidió reevaluar las pruebas de DOM en C4.2–C4.3.
- Decisión: sin `jsdom` ni Testing Library en C4.2; la lógica nueva vive en `lib/` y se prueba en Node; los componentes se verifican en el navegador.
- Alternativas: autorizar `jsdom` y `@testing-library/react`.
- Impacto: ninguno en dependencias.
- Aprobada por: Moisés.

## D50 · 2026-12-06 · Pestañas de la solución mostrada
- Contexto: §10.1 pedía pestañas *Mejor 1/2/3* al terminar o pausar la reproducción; al pausar a mitad, el mapa saltaría a la solución final y se perdería la generación que se explica.
- Decisión: pestañas «Gen. *g*» (mejor vigente de la generación actual) + *Mejor 1/2/3*, visibles cuando la reproducción está en pausa o terminada. Al terminar se selecciona *Mejor 1*; al pausar a mitad sigue «Gen. *g*»; «Reproducir» vuelve a «Gen. *g*».
- Alternativas: solo *Mejor 1/2/3*.
- Impacto: `components/SolutionTabs.tsx`, `components/HexploreApp.tsx`; `02-tecnico.md` §10.1 y §10.2 (v1.15).
- Aprobada por: Moisés.

## D51 · 2026-12-06 · Capa de calor de pecoreo
- Contexto: §10.3 no definía colores para el mapa de calor; `scale_max` = 2.0 y 128 ≈ intensidad 1 (D23, issue moissdev/hexplore-frontend#1).
- Decisión: interruptor «Zonas / Calor de pecoreo», activo solo con *Mejor 1/2/3*. Rampa en tonos de miel con interpolación lineal: 0 `#F7F5EF` (sin demanda), 128 `#F2B544` (demanda = floración), 192 `#B45309`, 255 `#5C2604` (≥ 2, saturada). La rejilla de 100 × 100 se dibuja sobre la fina de 200 × 200 (2 × 2 celdas finas por celda) y las celdas finas de zona urbana, agua y camino conservan su color de zona. Leyenda con barra de degradado.
- Alternativas: escala divergente azul–rojo (el azul se confunde con el agua).
- Impacto: `lib/heat.ts`, `components/MapCanvas.tsx`, `components/HeatLegend.tsx`; `02-tecnico.md` §10.3 (v1.15).
- Aprobada por: Moisés.

## D52 · 2026-12-06 · Ubicación de `ResultsPanel`
- Contexto: §10.2 no ubicaba el panel de resultados en la distribución de tres columnas (D46).
- Decisión: bajo el mapa, en la columna central; en móvil, configuración → mapa → evolución → resultados.
- Alternativas: dentro del panel de evolución.
- Impacto: `components/HexploreApp.tsx`, `components/ResultsPanel.tsx`; `02-tecnico.md` §10.2 (v1.15).
- Aprobada por: Moisés.

## D53 · 2026-12-06 · Precisión al mostrar
- Contexto: D23 fija la precisión del API; la interfaz no tenía regla propia.
- Decisión: aptitud y violación con 4 decimales; MXN sin decimales; kg con 1 decimal; fracciones como porcentaje con 1 decimal; distancias y posición en km con 1 decimal.
- Alternativas: mostrar la precisión exacta del API.
- Impacto: `lib/results.ts`; `02-tecnico.md` §10.4 (v1.15).
- Aprobada por: Moisés.

## D54 · 2026-12-06 · Etiquetas de indicadores y de la tabla
- Contexto: §10.4 no incluía las etiquetas de los indicadores ni de la ficha por apiario.
- Decisión: tabla de etiquetas y textos de ayuda en `02-tecnico.md` §10.4 (Aptitud, Factible, Beneficio neto, Miel total, Apiarios activos, Colmenas, Exposición, Distancia de acceso, Competencia, Sobrecarga con su límite `s_max`) y columnas de `ApiaryTable` (Apiario, Posición, Colmenas, Miel, Exposición, Distancia a camino, Miel compartida).
- Alternativas: otras redacciones.
- Impacto: `lib/labels.ts`, `lib/results.ts`; `02-tecnico.md` §10.4 (v1.15).
- Aprobada por: Moisés.

## D55 · 2026-12-06 · IDs de apiario en el mapa
- Contexto: la tabla identifica los apiarios por ID (D23), pero el mapa no.
- Decisión: los marcadores de la solución elegida muestran su ID con un halo claro; la tabla sigue el orden de IDs del backend.
- Alternativas: sin IDs en el mapa.
- Impacto: `components/ApiaryMarkers.tsx`; `02-tecnico.md` §10.4 (v1.15).
- Aprobada por: Moisés.

## D56 · 2026-12-06 · Movimiento reducido
- Contexto: la auditoría de C4.4 mostró que la reproducción arranca sola aunque el sistema pida reducir el movimiento.
- Decisión: con `prefers-reduced-motion: reduce`, la corrida no se reproduce sola; llega a la última generación con *Mejor 1* seleccionada. «Reproducir» sigue disponible.
- Alternativas: llegar en pausa en la generación 0.
- Impacto: `lib/playback.ts`, `components/HexploreApp.tsx`; `02-tecnico.md` §10.1 y §10.5 (v1.16).
- Aprobada por: Moisés.

## D57 · 2026-12-06 · Semillas de demostración
- Contexto: §11 pide precargar las semillas de demostración antes de presentar, sin decir cuáles.
- Decisión: 4821, 1001 y 1007 (dos llegan al tope de 200 generaciones y 1001 se detiene por paciencia). Botones «Semillas de ejemplo» en `ConfigPanel` y comandos de precarga en el README.
- Alternativas: solo los comandos del README.
- Impacto: `components/ConfigPanel.tsx`, `lib/seed.ts`, `README.md`; `02-tecnico.md` §10.2 y §11 (v1.16).
- Aprobada por: Moisés.

## D58 · 2026-12-06 · Ícono de la pestaña
- Contexto: la app no tenía ícono y el navegador recibía 404 al pedir `/favicon.ico`.
- Decisión: `app/icon.svg` propio: hexágono `#F2B544` con borde `#8A3F06`.
- Alternativas: sin ícono.
- Impacto: `app/icon.svg`; `02-tecnico.md` §3.2 (v1.16).
- Aprobada por: Moisés.

## D59 · 2026-12-06 · `vitest.config.mts`
- Contexto: Vite avisa que `vitest.config.ts` usa ESM en un paquete CommonJS.
- Decisión: renombrar el archivo a `vitest.config.mts`, sin cambiar su contenido.
- Alternativas: dejar el aviso.
- Impacto: `vitest.config.mts`; `02-tecnico.md` §3.2 (v1.16).
- Aprobada por: Moisés.

## D60 · 2026-12-06 · Detalles de la evaluación experimental (C5.1)
- Contexto: §5.8, §9 y `01-propuesta.md` §11 no definen cómo se detiene el AG en los experimentos, qué hacer con el límite de 25 s, cuántas veces corre la voraz (que es determinista), cómo se mide la «generación al 95 %», qué significa «supera» ni el formato de las salidas.
- Decisión:
  1. El AG conserva los criterios de paro de producción (200 generaciones o paciencia) más un tope de `EVAL_BUDGET` evaluaciones, con `ga_rng(seed, k)` y k = 0…29. Así se evalúa el algoritmo desplegado: usa a lo sumo ~19 700 evaluaciones, frente a las 30 000 de la búsqueda aleatoria.
  2. En los experimentos, el AG corre sin el límite de 25 s: `run_ga` recibe `timeout_s` (por defecto `TIMEOUT_S`, sin cambio para la API) y el script pasa `None`, para que la carga de la máquina no corte corridas.
  3. La heurística voraz es determinista: se ejecuta una vez por mapa y se reporta con n = 1 y desviación 0.
  4. La búsqueda aleatoria usa `random_individual_genes` del AG con `baseline_rng(seed, k)` y conserva el mejor según Deb (en empate, el primero).
  5. Generación al 95 % (solo AG): primera generación en la que el mejor es factible (`feasible_ratio > 0`) y `best ≥ 0.95 · best final`; vacía si el mejor final es infactible. Para las referencias, «—».
  6. Criterio de éxito por mapa: el AG supera a la aleatoria si su media es mayor y la prueba de Mann–Whitney unilateral da p < 0.05 (`scipy.stats`, sin dependencias nuevas); iguala o supera a la voraz si su media es ≥ al valor de la voraz (también se reporta el % de corridas que la igualan o superan). Éxito global: aleatoria en todos los mapas y voraz en más de la mitad.
  7. Media y desviación de la aptitud sobre todas las corridas, junto con el % de factibles; el resumen señala cualquier corrida infactible.
  8. `results/experiments.csv`: una fila por corrida con `map_seed, method, run, feasible, violation, fitness, net_profit_mxn, honey_kg, active_apiaries, total_hives, exposure, access_distance_m, competition, overload, evaluations, generations_run, stop_reason, gen_95, elapsed_ms`; solo `elapsed_ms` varía entre ejecuciones.
  9. Los resultados versionados se generan en el contenedor de Claude; `summary.md` registra la fecha, `ENGINE_VERSION`, la máquina y el tiempo total.
  Además, los perfiles de pesos («análisis adicional» de `01-propuesta.md` §11) quedan fuera de C5.1, porque los documentos no definen sus valores; se tratarían en un checkpoint opcional (C5.2) con pesos aprobados; Moisés decidió omitirlo por ahora.
- Alternativas: quitar paciencia y tope de generaciones para que el AG gaste las 30 000 evaluaciones; mantener los 25 s; desplazar al azar la submalla de la voraz en cada corrida; «evaluaciones hasta el 95 %» para los tres métodos; comparar solo medias; calcular la aptitud solo sobre corridas factibles; omitir `elapsed_ms`; incluir ya los perfiles de pesos.
- Impacto: `hexplore_engine/ga.py` (parámetro `timeout_s`), `hexplore_engine/baselines.py`, `scripts/run_experiments.py`, `results/`; `02-tecnico.md` §5.6, §5.8, §9 y §13 (v1.17). `/api/run` no cambia (mismo JSON para 4821 y 1001) y `ENGINE_VERSION` sigue en 1.0.0.
- Aprobada por: Moisés.

## D61 · 2026-12-06 · Cierre de la versión 1.0.0 (C6.1)
- Contexto: al abrir M6, `02-tecnico.md` conservaba estimaciones de diseño que ya no coincidían con lo medido (§5.4: ~0.16 ms por evaluación; §7: peor caso de `/api/run` estimado en ~8.6 s frente a 7.9–13.3 s medidos en producción). Además, C6.1 incluía README, reporte y material de presentación sin definir su formato.
- Decisión:
  1. `02-tecnico.md` v1.18: §5.4 con el costo medido (~0.15 ms con 4 apiarios y ~0.25 ms con 8) y §7 con los tiempos de producción, sin cambiar presupuestos, constantes ni código.
  2. Si en el futuro se versionan fuentes o figuras del reporte, viven en `docs/` del backend (donde están los resultados) y el frontend las enlaza; no se crea un quinto documento sincronizado.
  3. Al fusionar M6 en `main`, cada repositorio recibe la etiqueta `v1.0.0` y un GitHub Release con notas.
  4. El reporte se redacta en la plantilla de Overleaf que compartió el profesor y la presentación con diapositivas no se requiere por ahora: ambos quedan fuera de C6.1, que cierra con README, sincronización y bitácoras.
- Alternativas: dejar §5.4 y §7 como registro histórico; copia del reporte en ambos repositorios; no etiquetar la versión; reporte en Markdown o .docx y presentación generados en C6.1.
- Impacto: `02-tecnico.md` §5.4, §7 y §13 (v1.18); README de ambos repositorios; etiquetas y Releases `v1.0.0`. Sin cambios de código, contrato ni `ENGINE_VERSION`.
- Aprobada por: Moisés.
