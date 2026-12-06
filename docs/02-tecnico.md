# Hexplore — Especificación técnica (documento canónico)

> **Para Claude:** este documento define **cómo** se construye Hexplore: stack, arquitectura, algoritmos, contrato de la API, frontend, pruebas y despliegue. El modelo del problema (qué se optimiza y por qué) está en `01-propuesta.md`; las reglas de trabajo, en `03-flujo-de-trabajo.md`.
> - El **contrato de la API (sección 6)** es compartido por las sesiones de backend y frontend. No lo cambies por tu cuenta: propón el cambio, registra la decisión en `docs/DECISIONS.md` y actualiza este documento antes de tocar código. Como backend y frontend viven en **repositorios distintos**, un cambio de contrato se coordina con un *issue* en el otro repositorio (ver `03-flujo-de-trabajo.md` §6).
> - Todas las constantes numéricas viven en `hexplore_engine/config.py` (repositorio `hexplore-backend`) y deben coincidir con la sección 4 de este documento.
> - Lo marcado como **[DECIDIR]** aún no está resuelto: pregunta antes de implementarlo.

**Versión del documento:** 1.18 · **Versión del motor al iniciar:** `ENGINE_VERSION = "1.0.0"`

---

## 1. Stack

| Capa | Tecnología | Notas |
|---|---|---|
| Motor | Python 3.12, NumPy, SciPy | Paquete puro `hexplore_engine`, sin dependencias web |
| API | FastAPI + Pydantic v2 | Capa delgada sobre el motor |
| Frontend | Next.js 16 (App Router) + TypeScript 5.9 + Tailwind CSS 4 | Una sola página; Node 24 (D25, D26, D28) |
| Despliegue | Vercel (dos proyectos: frontend y backend) | Backend con el runtime de Python de Vercel |
| Pruebas | pytest (backend), Vitest (frontend) | Ver sección 8 |
| Calidad | ruff (Python), ESLint + `tsc --noEmit` (TS) | |

**Dependencias del backend (producción):** `fastapi`, `numpy`, `scipy`, `pydantic`. Nada más sin autorización.
**Dependencias de desarrollo:** `pytest`, `httpx` (cliente de pruebas), `ruff`, `uvicorn` (servidor local, D13).
**No usar:** bibliotecas de ruido (se implementa Perlin propio), bibliotecas de grafos o pathfinding (A* propio, adaptado de *Astarito*), bibliotecas de AG (DEAP, pymoo).

### 1.1 Límites de Vercel relevantes (verificados en dic. 2026)

- Python: paquete de hasta 500 MB sin comprimir (NumPy + SciPy caben).
- Duración máxima de función en Hobby: 300 s (Hexplore apunta a ≤ 10 s).
- Respuesta máxima: 4.5 MB (Hexplore envía decenas de KB).

## 2. Arquitectura

```
Navegador ──► Next.js (Vercel, proyecto frontend)
                 │  rewrites /api/* ──► FastAPI (Vercel, proyecto backend)
                 │                          │
                 │                          └─► hexplore_engine (motor puro)
                 └─ dibuja mapa (canvas), anima la evolución, muestra resultados
```

- **Sin estado y sin base de datos.** Todo resultado depende solo de `(seed, ENGINE_VERSION)`.
- **Ejecución completa + reproducción:** el backend ejecuta el AG entero y devuelve el historial; el frontend lo anima. No hay streaming.
- **Caché:** como la respuesta es determinista, los endpoints `GET` envían `Cache-Control: public, s-maxage=31536000, immutable`. El frontend incluye `v=<ENGINE_VERSION>` en la URL para invalidar la caché al cambiar el motor.
- **Mismo origen:** Next.js redirige `/api/:path*` a `BACKEND_URL/api/:path*` (rewrites), así el navegador no necesita CORS.
- **Versión del motor desde la API:** el frontend **no** escribe `ENGINE_VERSION` a mano; la obtiene de `GET /api/parameters` al cargar y la usa en el parámetro `v`. Así, actualizar el motor no obliga a tocar el repositorio del frontend.
- **Dos repositorios independientes:** `hexplore-backend` y `hexplore-frontend`, cada uno con su proyecto de Vercel, sus ramas y su bitácora. Lo único que los une es el contrato de la sección 6.

## 3. Estructura de los repositorios

Dos repositorios. Ambos incluyen una copia **idéntica** de los documentos canónicos en `docs/` y su propia bitácora.

### 3.1 `hexplore-backend`

```
hexplore-backend/
├── CLAUDE.md                      # Punto de entrada para Claude Code (versión backend)
├── README.md
├── docs/
│   ├── 01-propuesta.md            # Copia canónica (idéntica en ambos repos)
│   ├── 02-tecnico.md              # Copia canónica
│   ├── 03-flujo-de-trabajo.md     # Copia canónica
│   ├── DECISIONS.md               # Registro de decisiones (idéntico en ambos repos)
│   └── PROGRESS.md                # Bitácora de ESTE repositorio
├── app.py                         # Entrada FastAPI para Vercel (expone `app`)
├── requirements.txt               # Dependencias de producción (instalación local; idénticas a pyproject.toml)
├── requirements-dev.txt
├── pyproject.toml                 # Dependencias de producción que instala Vercel (D18) y config de ruff y pytest
├── .python-version                # 3.12
├── hexplore_api/
│   ├── __init__.py
│   ├── routes.py                  # Endpoints
│   └── schemas.py                 # Modelos Pydantic = contrato de la sección 6
├── hexplore_engine/
│   ├── __init__.py                # Expone ENGINE_VERSION y funciones públicas
│   ├── config.py                  # TODAS las constantes (sección 4)
│   ├── rng.py                     # Derivación de semillas (5.1)
│   ├── noise.py                   # Ruido Perlin fractal vectorizado
│   ├── pathfinding.py             # A* sobre cuadrícula con costo
│   ├── mapgen.py                  # Generador del mapa fino (5.2)
│   ├── layers.py                  # Cuadrícula de evaluación y capas derivadas (5.3)
│   ├── model.py                   # Modelo de producción y métricas (5.4)
│   ├── fitness.py                 # Violación, aptitud, comparador de Deb (5.5)
│   ├── ga.py                      # Algoritmo genético (5.6)
│   ├── selection.py               # Top 3 distintos (5.7)
│   ├── baselines.py               # Búsqueda aleatoria y heurística voraz (5.8)
│   └── serialize.py               # Conversión a dicts del contrato + base64
├── scripts/
│   ├── benchmark.py               # Mide tiempos contra la sección 7
│   └── run_experiments.py         # Evaluación experimental (sección 9)
├── results/                       # Salidas de los experimentos (versionadas)
└── tests/
```

### 3.2 `hexplore-frontend`

```
hexplore-frontend/
├── CLAUDE.md                      # Punto de entrada para Claude Code (versión frontend)
├── AGENTS.md                      # Generado por `next dev`; se versiona tal cual (D32)
├── README.md
├── docs/                          # Mismas copias canónicas + PROGRESS.md propio
├── .env.example                   # BACKEND_URL=http://localhost:8000
├── .nvmrc                         # 24.11.0 (y "engines": "24.x" en package.json, D28)
├── next.config.ts                 # rewrites /api/* -> BACKEND_URL (D29)
├── vitest.config.mts              # Entorno node, pruebas en tests/ (D31, D59)
├── app/ (layout.tsx, page.tsx, error.tsx, icon.svg, globals.css, fonts/)   # Ícono propio (D58)
├── components/                    # Ver sección 10.2
├── lib/ (api.ts, types.ts, decode.ts, palette.ts, labels.ts, playback.ts,
│         seed.ts, raster.ts, format.ts, chart.ts, heat.ts, results.ts)   # Lógica pura (D38, D47)
└── tests/
```

### 3.3 Desarrollo local

- Backend: `uvicorn app:app --reload --port 8000` desde la raíz de `hexplore-backend`.
- Frontend: `.env.local` con `BACKEND_URL=http://localhost:8000` y `npm run dev` desde la raíz de `hexplore-frontend`.
- Mientras el backend no exista, el frontend puede trabajar con **respuestas de ejemplo** guardadas en `tests/fixtures/` que siguen exactamente la sección 6.

## 4. Constantes canónicas (`config.py`)

```python
ENGINE_VERSION = "1.0.0"

# Semillas (5.1)
SEED_MIN = 0;  SEED_MAX = 2**31 - 1

# Mapa
MAP_SIZE_M = 20_000
FINE_CELL_M = 100;  FINE_N = 200          # cuadrícula fina (visual)
EVAL_CELL_M = 200;  EVAL_N = 100          # cuadrícula de evaluación
EVAL_FACTOR = 2                           # 2x2 celdas finas por celda de evaluación
N_TOWNS = 3

# Zonas: código -> (clave, potencial, riesgo, prohibida)
ZONES = {
    0: ("selva",        1.0, 0.0, False),
    1: ("matorral",     0.6, 0.0, False),
    2: ("cultivo_bajo", 0.5, 0.0, False),
    3: ("intensiva",    0.7, 1.0, False),
    4: ("pastizal",     0.2, 0.0, False),
    5: ("urbana",       0.1, 0.0, True),
    6: ("agua",         0.0, 0.0, True),
    7: ("camino",       0.0, 0.0, True),
}
RISK_BUFFER_M = 1_000;  RISK_BUFFER_VALUE = 0.5
URBAN_SAFETY_M = 500

# Objetivos de proporción del generador (fracción del mapa) y rangos válidos
TARGETS = {"agua": 0.03, "urbana": 0.035, "cultivos": 0.20, "intensiva_de_cultivos": 0.40}
VEG_SPLIT = {"selva": 40, "matorral": 15, "pastizal": 15}   # reparto del resto, proporcional
VALID_RANGES = {"selva": (0.35, 0.45), "matorral": (0.10, 0.20), "pastizal": (0.10, 0.20),
                "cultivos": (0.15, 0.25), "agua": (0.02, 0.05), "urbana": (0.02, 0.05),
                "intensiva_de_cultivos": (0.30, 0.50)}
MAX_MAP_ATTEMPTS = 20

# Detalles del generador (5.2, D16)
NOISE_SCALE_RANGE_M = (4_000.0, 6_000.0)
RIVER_SOURCE_QUANTILE = 0.90
TOWN_ELEVATION_QUANTILES = (0.30, 0.70);  TOWN_MIN_SEPARATION_M = 6_000
TOWN_RADIUS_RANGE_M = (1_000.0, 1_500.0);  URBAN_NOISE_AMPLITUDE = 0.5
ROAD_SLOPE_WEIGHT = 4.0;  ROAD_WATER_COST = 20.0;  ROAD_EXISTING_COST = 0.3
EDGE_ROADS_RANGE = (1, 2)
PARCEL_SIDE_RANGE = (3, 8);  PARCEL_ROAD_DECAY_M = 1_500;  INTENSIVE_GROUP_RADIUS_M = 1_000
SELVA_NEAR_INTENSIVE_M = 2_000;  SELVA_FAR_FROM_ROAD_M = 3_000

# Ruido (5.2, paso 1)
NOISE_OCTAVES = 4;  NOISE_PERSISTENCE = 0.5;  NOISE_LACUNARITY = 2.0

# Modelo
Q_KG = 30.0
K_MAX_KG_PER_EVAL_CELL = 0.6              # = 0.15 kg/ha
LAMBDA_M = 2_000;  R_M = 6_000
PRICE_MXN_KG = 50.0
COST_HIVE_MXN = 850.0
COST_APIARY_MXN = 5_000.0

# Objetivos y restricciones
S_MAX = 0.20
D_REF_M = 2_000
W_PROFIT, W_EXPOSURE, W_ACCESS, W_COMPETITION = 0.55, 0.20, 0.15, 0.10

# AG
N_MAX = 12;  C_MAX = 60
POP_SIZE = 100;  MAX_GENERATIONS = 200;  PATIENCE = 50;  IMPROVEMENT_EPS = 1e-6
P_CROSSOVER = 0.9;  BLX_ALPHA = 0.5
SIGMA_XY_M = 500.0;  SIGMA_HIVES = 3.0     # prob. de mutación por gen = 1/36
P_SWITCH_OFF = 0.05;  P_SWITCH_ON = 0.05
INIT_ACTIVE_RANGE = (2, 8);  INIT_HIVES_RANGE = (10, 40)
TOURNAMENT_K = 3;  ELITE = 2
TIMEOUT_S = 25.0
EVAL_BUDGET = 30_000                       # para experimentos y referencias

# Búsqueda voraz (5.8; también estima B_alc, D22)
GREEDY_GRID_STEP = 4;  GREEDY_START_HIVES = 20;  GREEDY_HIVES_STEP = 5

# Selección de los tres mejores
TOP_K = 3;  DUPLICATE_DISTANCE_M = 1_000

# Respuesta de /api/run (D23)
HEATMAP_SCALE_MAX = 2.0
```

## 5. Algoritmos del motor

### 5.1 Semillas y reproducibilidad (`rng.py`)

- Dominio de la semilla: entero en `[0, 2^31 − 1]`.
- Generador del mapa, intento `a` (0, 1, 2…): `np.random.default_rng(np.random.SeedSequence([seed, 0, a]))`.
- AG en uso normal: `np.random.default_rng(np.random.SeedSequence([seed, 1]))`.
- AG en modo experimental, corrida `k`: `SeedSequence([seed, 1, k])`.
- Referencias (aleatoria, voraz): `SeedSequence([seed, 2, k])`.
- **Prohibido** usar `np.random` global, `random` de la biblioteca estándar u horas del sistema dentro del motor.

### 5.2 Generador del mapa fino (`mapgen.py`)

Trabaja sobre 200 × 200 celdas. Las proporciones se fijan por **cuantiles** (p. ej., «el 3 % de celdas más bajas es agua»), nunca por umbrales fijos.

1. **Campos base:** elevación y humedad con ruido Perlin fractal (`NOISE_OCTAVES` = 4 octavas, persistencia 0.5, lacunaridad 2.0). Cada campo sortea con el RNG su propia escala base en `NOISE_SCALE_RANGE_M` (4–6 km). Normalizados a [0, 1].
2. **Agua:** el `TARGETS["agua"]` de celdas más bajas (lagos). Más un cauce: nace en una celda al azar con elevación ≥ cuantil `RIVER_SOURCE_QUANTILE` (0.90) y avanza siempre a la vecina (8 vecinos) más baja aún no visitada, aunque esté más arriba, para no atorarse en mínimos locales; se detiene al llegar al borde o junto a un lago; ancho 1 celda.
3. **Poblados:** `N_TOWNS` centros elegidos al azar, uno tras otro, entre las celdas del cuantil 30–70 de elevación, fuera del agua y a ≥ 6 km de los ya elegidos (si no hay candidatos, el intento falla). Mancha urbana: cada poblado sortea un radio en 1–1.5 km; cada celda recibe el puntaje `min_i(d_i / r_i) · (1 + URBAN_NOISE_AMPLITUDE · (ruido − 0.5))` y se marcan como urbanas, fuera del agua, las celdas de menor puntaje hasta llegar exactamente a `TARGETS["urbana"]` (cuantiles, D3).
4. **Caminos (A*):** búsqueda con 8 vecinos; el costo de un paso es el costo de la celda destino por la longitud del paso (1 en ortogonal, √2 en diagonal). Costo por celda = 1 + 4·pendiente, donde la pendiente es la magnitud del gradiente de la elevación normalizada a [0, 1] (dividida entre su máximo); agua = 20; celda que ya es camino = 0.3. Se unen los poblados (de centro a centro) con un árbol de expansión mínima (distancia euclidiana) más una arista extra (la siguiente más corta), y 1–2 caminos (`EDGE_ROADS_RANGE`) desde el poblado más cercano a un borde: el primero a su borde más cercano y, si hay segundo, a su segundo borde más cercano. Ancho 1 celda. Sobre el agua el camino se pinta como `camino` (puente); dentro de la mancha urbana la celda conserva su zona `urbana`.
5. **Cultivos:** parcelas rectangulares de 3–8 × 3–8 celdas (300–800 m) centradas en una celda libre elegida con probabilidad ∝ `exp(−dist_camino / 1500 m) · humedad`; cada parcela pinta solo sus celdas libres, hasta alcanzar `TARGETS["cultivos"]`. La agricultura intensiva se asigna **por grupos sin encadenamiento**: se elige al azar una parcela sin asignar y su grupo son las parcelas sin asignar cuyo centro está a ≤ `INTENSIVE_GROUP_RADIUS_M` (1 km) del suyo; se marcan grupos completos hasta llegar a `intensiva_de_cultivos` del total cultivado (D16: el agrupamiento encadenado formaba un grupo con 34–51 % de los cultivos).
6. **Vegetación restante:** por cuantiles de humedad sobre las celdas libres, según `VEG_SPLIT` (más húmedo → selva, intermedio → matorral, más seco → pastizal).
7. **Suavizado:** una pasada de filtro de mayoría 3 × 3 solo sobre vegetación (no altera agua, urbana, caminos ni cultivos); solo cuentan las vecinas de vegetación y, en empate, la celda conserva su clase.
8. **Validación** (si falla cualquiera, se reintenta con el intento siguiente; tras `MAX_MAP_ATTEMPTS` se lanza error):
   - todos los poblados conectados por caminos (8 vecinos; las celdas urbanas cuentan como parte de la red);
   - proporciones dentro de `VALID_RANGES`, incluida la fracción intensiva de los cultivos (30–50 %, `01-propuesta.md` §4.2);
   - existe al menos una celda de selva a ≤ 2 km de agricultura intensiva;
   - existe al menos una celda de selva a ≥ 3 km de cualquier camino.

Salida: matriz `uint8` 200 × 200 con códigos de zona, lista de poblados, proporciones e intentos usados.

### 5.3 Cuadrícula de evaluación y capas (`layers.py`)

Calculadas una vez por mapa, sobre 100 × 100 celdas de 200 m:

| Capa | Cálculo |
|---|---|
| `potential` | Promedio del potencial de las 2 × 2 celdas finas |
| `risk` | Riesgo por celda fina (1 intensiva; 0.5 si está a ≤ 1 km de intensiva; 0 si no), luego promedio 2 × 2 |
| `prohibited` | Verdadero si **alguna** celda fina es prohibida o está a < 500 m de zona urbana |
| `capacity` | `potential · K_MAX_KG_PER_EVAL_CELL` |
| `road_dist_m` | Distancia euclidiana exacta, en metros, del centro de la celda de evaluación al centro de la celda fina de camino más cercana (`cKDTree` de SciPy; D17) |
| `kernel` | Matriz 61 × 61: `w(d) = exp(−d/λ)` si `d ≤ R`, si no 0; `d` entre centros de celda |
| `denominator` | `fftconvolve(potential, kernel, mode="same")`: `Σ w·p` para un apiario en cada celda (relleno con ceros = no se pecorea fuera del mapa); los negativos minúsculos por redondeo de la FFT se recortan a 0 |
| `b_ref` | `capacity.sum() · (PRICE − COST_HIVE / Q)` (solo respaldo de `b_alc`) |
| `b_alc` | Beneficio alcanzable estimado (D22), calculado una vez por mapa y de forma diferida (ver 5.5) |

### 5.4 Modelo de producción (`model.py`)

Para cada apiario activo `i` en la celda `(ci, cj)` con `n_i` colmenas (redondeadas):

1. Ventana del kernel recortada a los bordes del mapa.
2. `D_i = n_i · Q · kernel_ventana · potential_ventana / denominator[ci, cj]` (si el denominador es 0, el apiario no produce).
3. Acumular `T += D_i` y el conteo `k_c += (D_i > 0)`.
4. `f = min(1, capacity / T)` (con `f = 1` donde `T = 0`).
5. `P_i = D_i · f`; miel del apiario = `P_i.sum()`.

Métricas según `01-propuesta.md`, sección 7. La posición continua se reporta tal cual; para la producción se usa el centro de la celda de evaluación.

Desempeño de referencia: ~0.15 ms por evaluación con 4 apiarios y ~0.25 ms con 8 (medido en dic. 2026; el primer estimado de diseño era ~0.16 ms con 8) (D61). **No** recalcular capas ni kernel por evaluación.

### 5.5 Aptitud y comparador (`fitness.py`)

- `decode(chromosome) -> list[Apiary]` (solo activos: `round(hives) ≥ 1`). El redondeo de colmenas es «mitad hacia arriba», `floor(h + 0.5)`, no el redondeo al par de Python/NumPy (D19); la celda de evaluación es `floor(coord / 200)`.
- `violation` y `fitness` según `01-propuesta.md`, sección 8. Sin apiarios activos: `fitness = 0`, `violation = 0`.
- **`B_alc` (D22):** búsqueda voraz de solo beneficio. Candidatos = celdas de evaluación no prohibidas en una submalla cada `GREEDY_GRID_STEP` celdas. En cada ronda se agrega, con `GREEDY_START_HIVES` colmenas, el candidato con mayor beneficio neto entre las configuraciones factibles; después se ajustan sus colmenas en {5, 10, …, `C_MAX`} (paso `GREEDY_HIVES_STEP`). Se detiene cuando agregar un apiario no aumenta el beneficio o al llegar a `N_MAX`. Si el resultado no es positivo, `B_alc = b_ref`. El término de beneficio `w_b · max(0, beneficio) / B_alc` no se recorta, así que la aptitud puede superar 1 en teoría (en 11 mapas medidos quedó entre 0.80 y 0.93). Costo: ~0.3–0.6 s por mapa.
- `deb_better(a, b) -> bool` con las tres reglas de Deb.
- Clave de orden total: `(feasible, −violation, fitness)` descendente.

### 5.6 Algoritmo genético (`ga.py`)

- **Inicialización:** cada individuo activa un número uniforme de ranuras en `INIT_ACTIVE_RANGE`; posiciones en celdas de evaluación **no prohibidas** elegidas al azar, más un desplazamiento uniforme dentro de la celda; colmenas uniformes en `INIT_HIVES_RANGE`. Ranuras inactivas: posición al azar y colmenas uniformes en [0, 0.49].
- **Selección:** torneo de tamaño 3 con `deb_better`.
- **Cruce** (prob. 0.9): primero se **alinean** las ranuras del segundo padre con las del primero por cercanía (emparejamiento voraz por distancia, activas primero); luego BLX-α (α = 0.5) gen a gen.
- **Mutación:** por gen con prob. 1/36: gaussiana (σ = 500 m en coordenadas, σ = 3 en colmenas). Por individuo: con prob. 0.05 se *apaga* una ranura activa al azar (colmenas → 0); con prob. 0.05 se *enciende* una inactiva en una celda no prohibida al azar con colmenas en `INIT_HIVES_RANGE`.
- **Reparación:** recortar `x, y` a `[0, MAP_SIZE_M − 1e-6]` y colmenas a `[0, C_MAX]`.
- **Reemplazo:** generacional con élite de 2.
- **Paro:** `MAX_GENERATIONS`, o `PATIENCE` generaciones sin que el mejor (según Deb) mejore más de `IMPROVEMENT_EPS`, o `TIMEOUT_S` (se devuelve lo mejor encontrado con `stop_reason = "timeout"`).
- **Historial por generación:** aptitud mejor/promedio/peor, proporción de factibles y, **solo cuando cambia el mejor**, sus apiarios.
- **Archivo:** se conservan **todos** los individuos únicos (por configuración decodificada) vistos en la corrida, para el top 3 (D21: con solo los 50 mejores, al converger la población casi siempre quedaba una sola configuración distinta).
- **Detalles (D20):** ranuras inactivas iniciales en cualquier punto del mapa; torneo sin repetición; alineación voraz (pares activos primero) y 2 hijos BLX-α por cruce; mejora = pasar a factible, o bajar la violación o subir la aptitud más de `IMPROVEMENT_EPS`; `best` del historial = aptitud del mejor según Deb, `mean` y `worst` sobre toda la población; `generations_run` sin contar la generación 0; `evaluations` sin reevaluar élites; unicidad por configuración decodificada (sin límite de tamaño, D21); reloj monotónico solo para `elapsed_ms` y el *timeout*. Para experimentos, `max_evaluations` puede cortar la corrida con `stop_reason = "budget"` y `timeout_s=None` desactiva el límite de `TIMEOUT_S` (D60); la API usa los valores por defecto.

### 5.7 Tres mejores distintos (`selection.py`)

De todos los individuos únicos de la corrida, ordenados por Deb (D21), se toma el primero y luego cada siguiente que **no** sea duplicado de uno ya elegido. Duplicado = mismo número de apiarios activos y, tras emparejar por cercanía (emparejamiento voraz por distancia, D20), cada apiario a < 1 000 m de su equivalente. Si no hay 3 distintos, se devuelven los que haya.

### 5.8 Referencias (`baselines.py`, solo para experimentos)

- **Búsqueda aleatoria:** genera `EVAL_BUDGET` individuos con la misma distribución de inicialización (`random_individual_genes` del AG) y el RNG `baseline_rng(seed, k)`, y conserva el mejor según Deb (en empate, el primero) (D60).
- **Heurística voraz:** candidatos = celdas no prohibidas en una submalla cada `GREEDY_GRID_STEP` (4) celdas. En cada paso evalúa agregar un apiario de `GREEDY_START_HIVES` (20) colmenas en cada candidato, conserva el mejor, luego ajusta sus colmenas en {5, 10, …, 60}. Se detiene cuando agregar un apiario no mejora (según Deb), al llegar a `N_MAX` o al agotar `EVAL_BUDGET` evaluaciones. Es determinista: se ejecuta una vez por mapa (D60).

## 6. Contrato de la API (compartido backend ↔ frontend)

Base: `/api`. Todas las respuestas son JSON en UTF-8. Las claves van en `snake_case`. Las coordenadas están en metros con el sistema de `01-propuesta.md`, sección 4.

**Codificación de rejillas:** `{"width", "height", "encoding": "base64-uint8-rowmajor", "data": "<base64>"}`. Fila 0 = norte (arriba). Índice = `fila * width + columna`.

### 6.1 `GET /api/health`

```json
{ "status": "ok", "engine_version": "1.0.0" }
```

### 6.2 `GET /api/parameters`

Valores que la interfaz muestra en modo de solo lectura. Salen de `config.py`: `k_max_kg_ha = K_MAX_KG_PER_EVAL_CELL / 4 ha`, `lambda_km` y `r_km` = metros / 1000. Sin `Cache-Control` inmutable (D23). Las **etiquetas y textos de ayuda los define el frontend** (sección 10.4); el backend solo entrega claves y valores.

```json
{
  "engine_version": "1.0.0",
  "visible": {
    "price_mxn_kg": 50, "cost_hive_mxn": 850, "cost_apiary_mxn": 5000,
    "q_kg": 30, "k_max_kg_ha": 0.15, "lambda_km": 2, "r_km": 6
  },
  "internal": {
    "map_size_m": 20000, "fine_cell_m": 100, "eval_cell_m": 200,
    "s_max": 0.2, "urban_safety_m": 500, "risk_buffer_m": 1000,
    "weights": { "profit": 0.55, "exposure": 0.2, "access": 0.15, "competition": 0.1 },
    "n_max": 12, "c_max": 60, "pop_size": 100, "max_generations": 200, "patience": 50
  }
}
```

### 6.3 `GET /api/map?seed={int}&v={engine_version}`

`v` es opcional y el backend no lo valida: solo sirve para que la URL cambie (y la caché se invalide) cuando cambia el motor (D17). Lo mismo aplica a `/api/run`.

```json
{
  "seed": 4821,
  "engine_version": "1.0.0",
  "grid": { "width": 200, "height": 200, "cell_m": 100,
            "encoding": "base64-uint8-rowmajor", "data": "<base64>" },
  "zones": [ { "code": 0, "key": "selva" }, { "code": 1, "key": "matorral" } ],
  "towns": [ { "x_m": 4100.0, "y_m": 15100.0 } ],
  "stats": { "proportions": { "selva": 0.41, "matorral": 0.14, "pastizal": 0.15,
                              "cultivo_bajo": 0.12, "intensiva": 0.08,
                              "agua": 0.03, "urbana": 0.035, "camino": 0.015 },
             "attempts": 1 }
}
```

### 6.4 `GET /api/run?seed={int}&v={engine_version}`

Genera (o reutiliza) el mapa de la semilla y ejecuta el AG. No devuelve el mapa (el frontend ya lo pidió).

```json
{
  "seed": 4821,
  "engine_version": "1.0.0",
  "summary": { "generations_run": 187, "stop_reason": "patience",
               "elapsed_ms": 4870, "evaluations": 18800 },
  "history": {
    "generation":     [0, 1, 2],
    "best":           [0.31, 0.35, 0.36],
    "mean":           [0.12, 0.16, 0.19],
    "worst":          [0.00, 0.01, 0.03],
    "feasible_ratio": [0.22, 0.31, 0.38],
    "best_changes": [
      { "generation": 0, "apiaries": [ { "x_m": 8400.0, "y_m": 12600.0, "hives": 24 } ] }
    ]
  },
  "top": [
    {
      "rank": 1,
      "feasible": true,
      "fitness": 0.781,
      "violation": 0.0,
      "metrics": {
        "net_profit_mxn": 26200.0, "honey_kg": 3200.0,
        "active_apiaries": 5, "total_hives": 128,
        "exposure": 0.06, "access_distance_m": 460.0,
        "competition": 0.05, "overload": 0.14
      },
      "apiaries": [
        { "id": "A1", "x_m": 15000.0, "y_m": 1500.0, "eval_cell": { "row": 7, "col": 75 },
          "hives": 34, "honey_kg": 850.0, "exposure": 0.02,
          "road_distance_m": 300.0, "shared_ratio": 0.12 }
      ],
      "heatmap": { "width": 100, "height": 100, "encoding": "base64-uint8-rowmajor",
                   "data": "<base64>", "scale_max": 1.8 }
    }
  ]
}
```

- `stop_reason ∈ {"patience", "max_generations", "timeout"}`.
- `elapsed_ms`: tiempo total del motor en la petición (mapa, capas, `B_alc` y AG) (D23).
- `fitness` no está acotada a 1 (D22); la curva `best` puede bajar una vez, cuando el mejor pasa de infactible a factible (D20).
- `heatmap`: intensidad `T_c / K_c` cuantizada a 0–255 entre 0 y `scale_max` (celdas con `K_c = 0` valen 0). `scale_max = HEATMAP_SCALE_MAX` (2.0) en todas las soluciones: los valores mayores se saturan y 1.0 (demanda = floración) queda en 127–128 (D23).
- `shared_ratio`: fracción de la miel del apiario que proviene de celdas con `k_c ≥ 2`.
- Los IDs de apiario (`A1`, `A2`…) se asignan en orden de mayor a menor número de colmenas; en empate, por miel de mayor a menor y después por posición (`x_m`, `y_m`) (D23).
- Precisión (D23): aptitud, violación, fracciones e historial con 4 decimales; metros, kg y MXN con 1 decimal.
- El backend reutiliza en memoria el mapa, las capas y `B_alc` de las últimas 16 semillas (parámetro de operación de la API, D23).

### 6.5 Errores y encabezados

- Semilla fuera de rango o no entera → `422` (validación estándar de FastAPI).
- Mapa imposible tras `MAX_MAP_ATTEMPTS` → `500` con `{"error": {"code": "MAP_GENERATION_FAILED", "message": "..."}}`.
- Cualquier otro error → `500` con `{"error": {"code": "INTERNAL_ERROR", "message": "..."}}`; nunca se envían trazas al cliente.
- Respuestas `200` de `/map` y `/run`: `Cache-Control: public, s-maxage=31536000, immutable`.

## 7. Presupuestos de desempeño

| Etapa | Objetivo | Límite |
|---|---|---|
| `GET /api/map` (generación) | < 1 s | 3 s |
| `GET /api/run` (AG completo) | ~5 s | 10 s objetivo; 25 s corte (devuelve lo mejor) |
| Dibujo del mapa (frontend) | < 100 ms | — |
| Animación de la evolución | 60 cuadros/s | Solo se redibujan marcadores y gráficas |

Si el despliegue no cumple, primer ajuste: `POP_SIZE = 80` (registrar en `DECISIONS.md`). **Aplicado en su lugar (D24):** `MAX_GENERATIONS = 200`. En Vercel, `/api/run` resultó ~1.3 veces más lento que en local y llegó a 10.9 s; con el tope, el peor caso estimado baja a ~8.6 s sin pérdida de aptitud (≤ 0.0003 en 1 de 11 mapas). `POP_SIZE = 80` bajaba el tiempo medio pero no el peor caso. Medición: `python scripts/benchmark.py --base-url <URL>`.

**Medido en producción (dic. 2026, D61):** la instancia de producción resultó ~1.35 veces más lenta que la vista previa con el mismo código, y `/api/run` tarda de 7.9 a 13.3 s la primera vez que se pide cada semilla (1001: 7.9 s por paciencia; 4821: 10.5–11.7 s y 1007: 11.9–13.3 s, ambas en 200 generaciones). Las semillas que llegan al tope de generaciones superan el objetivo de 10 s, pero quedan lejos del corte de 25 s; desde la segunda petición responde la caché del CDN en menos de 1 s. Por eso se precargan las semillas de demostración antes de presentar (D57). Ajustes posibles no aplicados: `MAX_GENERATIONS = 150` (cambiaría resultados y `ENGINE_VERSION`) o más CPU en Vercel.

## 8. Estrategia de pruebas

### 8.1 Backend (pytest)

| Tipo | Qué verifica |
|---|---|
| Unitarias | Ruido determinista por semilla; A* encuentra camino y evita agua cuando hay alternativa; cuantiles producen las proporciones objetivo; agregación 2 × 2 correcta; kernel con `w(0) = 1` y `0` más allá de R |
| Invariantes del modelo | `M ≤ Σ K_c`; `M ≤ Q · Σ n_i`; `competencia ≤ sobrecarga`; sobrecarga 0 con un apiario pequeño; sin apiarios → aptitud 0 |
| Comparador de Deb | Las tres reglas, con casos construidos a mano |
| Operadores del AG | Cruce, mutación y reparación mantienen los dominios; alineación de ranuras empareja por cercanía |
| **Calibración** | Mapa homogéneo de selva (p = 1): óptimo de un apiario aislado = 34 ± 2 colmenas, ~25 kg/colmena, sobrecarga ~0.16 (tabla de `01-propuesta.md` §9.3). Pastizal (p = 0.2): ningún tamaño es rentable |
| **Determinismo** | Misma semilla → mismo mapa (hash de bytes) y mismo `/run` (hash del JSON sin `elapsed_ms`); semillas distintas → mapas distintos |
| Validación del generador | 50 semillas: todas pasan la validación en ≤ `MAX_MAP_ATTEMPTS` |
| Contrato de la API | `TestClient`: formas de respuesta = sección 6, códigos 200/422, encabezado `Cache-Control` |
| Desempeño (marcadas `slow`) | `/run` completo dentro del presupuesto en la máquina local |

Regla: ningún commit del motor sin `pytest -m "not slow"` en verde.

### 8.2 Frontend (Vitest)

- Configuración (D31): entorno `node`, pruebas en `tests/**/*.test.ts`; jsdom y Testing Library se agregan (con autorización) cuando haya componentes que probar. Mientras tanto, la lógica vive en `lib/` y los componentes se verifican en el navegador (D39).
- *Fixtures* (D40): respuestas reales de la semilla 4821 en `tests/fixtures/`, generadas con el backend (`TestClient`) en la versión del motor indicada en cada archivo; las pruebas verifican que cumplen la forma de la sección 6.
- `palette.ts`: los colores coinciden con la sección 10.3.
- `decode.ts`: base64 → `Uint8Array` con forma correcta.
- `playback.ts`: el reductor de reproducción (play, pausa, ir a generación, velocidad) respeta los límites.
- Tipos de `lib/types.ts` alineados con la sección 6 (revisión manual al cambiar el contrato).
- `tsc --noEmit` y ESLint sin errores antes de cada commit.

## 9. Evaluación experimental (`scripts/run_experiments.py`)

Se ejecuta **localmente**. Semillas de mapa 1001–1010; 30 corridas por método y mapa; métodos: AG, aleatoria y voraz, con presupuesto `EVAL_BUDGET`. Salidas: `results/experiments.csv` (una fila por corrida) y `results/summary.md` (tabla por mapa y global con las métricas de `01-propuesta.md` §11).

Detalles (D60):
- Los tres métodos comparten las capas y `B_alc` de cada mapa.
- AG: corrida `k` con `ga_rng(seed, k)`, criterios de paro de producción más `max_evaluations = EVAL_BUDGET` y sin límite de tiempo (`timeout_s=None`). Aleatoria: 30 corridas con `baseline_rng(seed, k)`. Voraz: una corrida por mapa (determinista).
- Generación al 95 % (solo AG): primera generación con el mejor factible y `best ≥ 0.95 · best final`.
- Criterio: el AG supera a la aleatoria con media mayor y Mann–Whitney unilateral p < 0.05; iguala o supera a la voraz si su media es ≥ al valor de la voraz. Éxito: aleatoria en todos los mapas y voraz en más de la mitad.
- Uso: `python scripts/run_experiments.py [--seeds 1001-1010] [--runs 30] [--budget 30000] [--workers N] [--out results]`; `--summary-only` reconstruye `summary.md` desde el CSV. Los procesos se crean con `spawn` (mismo comportamiento en Windows y Linux).

## 10. Frontend

### 10.1 Flujo de la página

1. Al cargar: `GET /api/parameters` (guarda `engine_version` para el parámetro `v`) y una semilla aleatoria en 0–999 999, sorteada en el cliente (D34); su mapa se genera automáticamente (D33).
2. **Generar mapa:** `GET /api/map` → dibuja zonas en el canvas. El campo de semilla acepta todo el dominio `[0, 2^31 − 1]` y se valida antes de pedir el mapa.
3. **Ejecutar algoritmo:** `GET /api/run` con la semilla del mapa visible (D41) → indicador de carga con contador de segundos, «Cancelar» y límite de 60 s en el cliente (D42) → reproducción animada desde la generación 0, a 20 generaciones/s en 1× (D43). Generar otro mapa descarta la corrida.
4. Pestañas «Gen. *g*» + *Mejor 1/2/3* y capas *Zonas / Calor de pecoreo* una vez terminada (o pausada) la reproducción. Al terminar se selecciona *Mejor 1*; al pausar a mitad, sigue «Gen. *g*»; «Reproducir» vuelve a «Gen. *g*». La capa de calor solo existe para *Mejor 1/2/3* (D50, D51). Con `prefers-reduced-motion: reduce`, la corrida no se reproduce sola: llega a la última generación con *Mejor 1* seleccionada (D56).

### 10.2 Componentes

`Header` (wordmark Hexplore en dos tonos) · `ConfigPanel` (semilla + botón aleatorio + semillas de ejemplo 4821, 1001 y 1007, D57 + parámetros de solo lectura: los 7 de `visible` con etiqueta, valor y texto de ayuda visible, D37) · `MapCanvas` (canvas de zonas o calor + capa SVG de apiarios con radio de 2 km; canvas de 200 × 200 px escalado con `image-rendering: pixelated` y SVG con `viewBox` en metros, D35) · `MapLegend` (zonas con color, etiqueta y % del mapa, D36) · `SolutionTabs` (Gen. *g* + Mejor 1/2/3, D50) · `ResultsPanel` (indicadores + `ApiaryTable`; bajo el mapa, D52) · `HeatLegend` (barra de la rampa de calor, D51) · `EvolutionChart` (SVG propio: mejor, promedio, peor y marcador de generación; eje Y según los datos, no [0, 1]; segunda gráfica con la proporción de factibles, D45) · `PlaybackControls` (reproducir/pausar, avanzar/retroceder una generación, barra de generación, velocidad 1×/2×/4×) · `ApiaryMarkers` (mejor vigente en la generación actual, con área ∝ colmenas y círculo de radio `lambda_km`, D44) · `EvolutionPanel` (espera, error, gráficas, controles y resumen de la corrida). Desde 1280 px, tres columnas: configuración, mapa y evolución (D46).

### 10.3 Paleta y tipografía

| Uso | Color |
|---|---|
| Fondo | `#F7F5EF` |
| Paneles / borde | `#FFFFFF` / `#E4E0D6` |
| Texto principal / secundario | `#1F1D18` / `#5E5A50` |
| Acento (botón principal, línea «mejor», «plore») | `#B45309` |
| «Hex» del wordmark | `#8A3F06` |
| Marcador de apiario | `#F2B544` sobre `#1F1D18` |

Zonas (código → color): 0 `#2F6B3A` · 1 `#7E9B4E` · 2 `#C9D88A` · 3 `#E0913A` · 4 `#E9DFB8` · 5 `#9A968C` · 6 `#5B9BD5` · 7 `#4A4740`.
Calor de pecoreo (D51): rampa sobre el valor cuantizado de `heatmap` — 0 `#F7F5EF` (sin demanda) · 128 `#F2B544` (demanda = floración) · 192 `#B45309` · 255 `#5C2604` (≥ 2, saturada), con interpolación lineal entre paradas; encima, las celdas finas de zona urbana, agua y camino conservan su color de zona.
Tipografía: Inter (texto) y Space Grotesk (títulos y cifras), con `next/font/local` y los archivos `.woff2` variables (subconjunto latino, licencia OFL) versionados en `app/fonts/` (D27).

Fuente única de los colores (D30): los de la interfaz son *tokens* de Tailwind en `@theme` de `app/globals.css` (`bg`, `panel`, `border`, `ink`, `ink-muted`, `accent`, `accent-dark`, `marker`, `marker-ink`); los de zonas y del marcador, para canvas y SVG, viven en `lib/palette.ts`.

### 10.4 Etiquetas (interfaz en español)

| Clave | Etiqueta | Texto de ayuda |
|---|---|---|
| `seed` | Semilla del mapa | Mismo número, mismo mapa y mismo resultado |
| `price_mxn_kg` | Precio de la miel (MXN/kg) | Precio de venta a granel |
| `cost_hive_mxn` | Costo por colmena (MXN/temporada) | Manejo, alimentación y medicamentos |
| `cost_apiary_mxn` | Costo por apiario (MXN/temporada) | Terreno, instalación y traslados |
| `q_kg` | Producción máxima por colmena (kg) | Si la floración no la limita |
| `k_max_kg_ha` | Miel disponible por hectárea (kg) | En vegetación de máximo potencial |
| `lambda_km` | Distancia típica de pecoreo (km) | Donde ocurre la mayoría de los vuelos |
| `r_km` | Distancia máxima de pecoreo (km) | Más allá, no se cuenta aporte |

Zonas: Vegetación nativa · Matorral · Cultivo de bajo insumo · Agricultura intensiva · Pastizal · Zona urbana · Agua · Camino.

Indicadores de la solución (D54; precisión al mostrar según D53: aptitud y violación con 4 decimales, MXN sin decimales, kg con 1 decimal, fracciones en % con 1 decimal, distancias y posición en km con 1 decimal):

| Clave | Etiqueta | Texto de ayuda |
|---|---|---|
| `fitness` | Aptitud | Sin tope en 1 (D22) |
| `feasible` / `violation` | Factible | Sí / No (violación) |
| `net_profit_mxn` | Beneficio neto (MXN/temporada) | Venta de miel menos costos de colmenas y apiarios |
| `honey_kg` | Miel total (kg) | Por temporada |
| `active_apiaries` | Apiarios activos | |
| `total_hives` | Colmenas | |
| `exposure` | Exposición | Miel de zonas con agroquímicos |
| `access_distance_m` | Distancia de acceso | Promedio al camino más cercano |
| `competition` | Competencia | Sobrecarga en celdas compartidas por 2 o más apiarios |
| `overload` | Sobrecarga | Límite: `s_max` de `/api/parameters` |

Columnas de `ApiaryTable`: Apiario · Posición (km, bajo el ID para que la tabla quepa sin desplazamiento) · Colmenas · Miel (kg) · Exposición · Distancia a camino · Miel compartida (proviene de celdas con 2 o más apiarios). En el mapa, cada apiario de la solución elegida lleva su ID (D55).

### 10.5 Accesibilidad y estilo

Contraste ≥ 4.5:1 en texto; botones reales (`<button>`), objetivos táctiles ≥ 44 px; el mapa con `role="img"` y descripción; la página funciona en móvil (paneles apilados). Sin emojis, sin degradados decorativos. Una región `aria-live` anuncia los cambios de estado (mapa listo, corrida lista, reproducción terminada); se respeta `prefers-reduced-motion` (D56). Verificación con axe-core (WCAG 2.2 AA) sin violaciones.

## 11. Despliegue

- **Backend (`hexplore-backend` → https://hexplore-backend.vercel.app):** Framework Preset de Vercel = FastAPI, que sirve el objeto `app` de `app.py`; Python 3.12 (`.python-version`). Vercel instala las dependencias desde `[project].dependencies` de `pyproject.toml` (si existe, ignora `requirements.txt`), así que ahí van fijadas las de producción, idénticas a `requirements.txt` (D18; lo verifica `tests/test_dependencies.py`).
- **Frontend (`hexplore-frontend` → https://hexplore-frontend.vercel.app):** Framework Preset = Next.js; variable de entorno `BACKEND_URL=https://hexplore-backend.vercel.app` en Production y Preview (las vistas previas del backend tienen Vercel Authentication, así que Preview también apunta a producción); `next.config.ts` con `rewrites` de `/api/:path*` a `${BACKEND_URL}/api/:path*`. Si `BACKEND_URL` falta en Vercel, el build falla con un mensaje claro; en local y en pruebas se usa `http://localhost:8000` (D29). Node 24 por `engines` de `package.json` (D28).
- **Orden de despliegue ante un cambio de contrato:** primero el backend, con cambios compatibles hacia atrás (campos nuevos, nunca quitar ni renombrar); después el frontend.
- Ramas en cada repositorio: `main` = producción; `develop` = vista previa. Ver `03-flujo-de-trabajo.md`.
- Antes de una presentación: abrir la app una vez para evitar el arranque en frío y precargar las semillas de demostración **4821, 1001 y 1007** (D57) pidiendo una vez `/api/run` de cada una (comandos en el README del frontend).

## 12. Convenciones de código

- Identificadores, nombres de archivos y mensajes de commit **en inglés**; textos de la interfaz y documentación **en español**.
- Python: tipado con anotaciones, docstrings breves, funciones puras en el motor (sin E/S ni variables globales mutables).
- Todas las cantidades con unidad en el nombre cuando no sea obvia (`road_distance_m`, `honey_kg`).
- TypeScript estricto (`"strict": true`).

## 13. Registro de decisiones técnicas (resumen)

| # | Decisión | Razón |
|---|---|---|
| D1 | Ejecución completa + reproducción (sin streaming) | Corrida corta; permite pausar y retroceder al presentar; funciona en cualquier hosting; habilita caché |
| D2 | Doble resolución (100 m visual, 200 m evaluación) | Contornos detallados sin cuadruplicar el costo (≈5 s frente a ≈18 s medidos) |
| D3 | Proporciones por cuantiles | Cualquier semilla respeta exactamente las proporciones |
| D4 | Semilla única deriva mapa y AG | Reproducibilidad total; facilita demostración y pruebas |
| D5 | Reglas de Deb + aptitud ponderada | La prioridad de la factibilidad no depende de los pesos |
| D6 | `B_ref` = beneficio potencial del mapa (sustituida por D22) | Escala el beneficio a un rango comparable con los demás términos (con `v·ΣK` el beneficio quedaba en ~0.16 y los términos secundarios dominaban) |
| D7 | Aptitud 0 sin apiarios activos | Evita premiar la solución vacía |
| D8 | Motor puro separado de la API | Pruebas sencillas y experimentos locales |
| D9 | Dos proyectos Vercel + rewrites | Mismo origen sin CORS |
| D10 | Sin base de datos | El resultado depende solo de la semilla |
| D11 | Dos repositorios (backend y frontend) | Separación clara de sesiones y despliegues; el contrato de la API es la única dependencia entre ambos |
| D12 | El frontend obtiene `ENGINE_VERSION` de la API | Actualizar el motor no exige cambios en el frontend |
| D13 | `uvicorn` como dependencia de desarrollo | El servidor local documentado lo requiere |
| D14 | Dominio de semilla y parámetros del ruido en `config.py` (lacunaridad 2.0) | Todas las constantes en un solo lugar; la lacunaridad no estaba definida |
| D15 | A* con 8 vecinos | Caminos más cortos y naturales; menos celdas de camino que con 4 vecinos |
| D16 | Detalles del generador de §5.2 en `config.py`; grupos intensivos sin encadenamiento; validación de la fracción intensiva | Resolver ambigüedades de §5.2 y evitar un grupo intensivo gigante |
| D17 | `v` opcional y sin validar; `road_dist_m` exacta al centro de la celda fina de camino | Una pestaña con versión vieja no falla; la distancia no se exagera hasta 100 m |
| D18 | Dependencias de producción también en `pyproject.toml` | Vercel instala desde `pyproject.toml` e ignora `requirements.txt` |
| D19 | Colmenas redondeadas con `floor(h + 0.5)` | El redondeo al par de Python/NumPy no es monótono (2.5 → 2, 3.5 → 4) |
| D20 | Detalles de operadores, historial, conteos y top 3 del AG | Resolver ambigüedades de §5.6–5.7 |
| D21 | Top 3 elegido entre todos los individuos únicos; se elimina `ARCHIVE_SIZE` | Con 50 entradas, la población convergida dejaba una sola configuración distinta |
| D22 | La aptitud normaliza el beneficio con `B_alc` (beneficio alcanzable estimado), sin tope | `B_ref` era ~5 veces lo alcanzable y la aptitud premiaba soluciones diminutas; con `B_alc` el AG supera a la aleatoria y a la voraz en 11 de 11 mapas |
| D23 | Detalles de `/api/run` y `/api/parameters`: `elapsed_ms` total, desempate de IDs, `scale_max` fijo 2.0, precisión, caché de 16 mapas | Resolver ambigüedades de §6.2 y §6.4 |
| D24 | `MAX_GENERATIONS = 200` (antes 300) | Acota el peor caso de `/api/run` en Vercel (~8.6 s) sin pérdida medible de aptitud |
| D25 | Next.js 16.5 + React 19.3 desde la plantilla oficial | Versión estable vigente; menos divergencia con la documentación de Next |
| D26 | TypeScript 5.9 (no 7.x) | Compatibilidad con el plugin de tipos de Next |
| D27 | Fuentes con `next/font/local` y archivos versionados | El build no depende de Google Fonts y es reproducible |
| D28 | Node 24 por `.nvmrc` y `engines` | Vercel usa la misma versión que local sin cambiar su configuración |
| D29 | `BACKEND_URL` obligatoria en Vercel; `localhost:8000` en local | Un despliegue sin backend falla al compilar, no en silencio |
| D30 | Colores de la interfaz en `@theme`; zonas y marcador en `lib/palette.ts` | Una sola fuente por uso (CSS o canvas) |
| D31 | Vitest en entorno `node`, pruebas en `tests/` | Sin dependencias de DOM hasta que haya componentes |
| D32 | `AGENTS.md` de Next.js versionado tal cual | `next dev` lo regenera; versionarlo deja el árbol limpio |
| D33 | El mapa de la semilla inicial se genera al cargar | La página nunca muestra un mapa vacío; `/api/map` es rápido y queda en caché |
| D34 | Semilla aleatoria en 0–999 999, sorteada en el cliente | Fácil de leer y dictar; sin diferencias de hidratación |
| D35 | Canvas de 200 × 200 px pixelado + SVG en metros | Celdas nítidas a cualquier tamaño; coordenadas del contrato sin conversión |
| D36 | Componente `MapLegend` | El mapa no se entiende sin leyenda |
| D37 | Parámetros `visible` con ayuda visible; `internal` ocultos | Accesible en móvil y sin saturar el panel |
| D38 | `seed.ts`, `raster.ts` y `format.ts` en `lib/` | Lógica pura probada sin DOM |
| D39 | Componentes sin pruebas de DOM por ahora | Sin dependencias nuevas; verificación en el navegador |
| D40 | *Fixtures* generadas con el backend local | Deterministas e idénticas a producción, sin red |
| D41 | `/run` usa la semilla del mapa visible | El resultado siempre corresponde al mapa que se ve |
| D42 | Espera de `/run` con contador, «Cancelar» y límite de 60 s | La primera corrida tarda 8–12.5 s en producción |
| D43 | Reproducción a 20 generaciones/s en 1× | Una corrida completa dura ≈10 s |
| D44 | Mejor vigente por generación, área ∝ colmenas, radio `lambda_km` | Muestra cómo cambia la mejor solución sin valores fijos en el código |
| D45 | Aptitud con eje según los datos + gráfica de factibles | La aptitud no está acotada a 1 (D22) y la factibilidad explica la curva del mejor (D20) |
| D46 | Tres columnas desde 1280 px | Mapa y gráficas visibles a la vez durante la reproducción |
| D47 | `playback.ts` y `chart.ts` como lógica pura | Probadas sin DOM |
| D48 | *Fixture* `run-4821.json` | Mismo método que D40 |
| D49 | jsdom sigue diferido | Sin dependencias nuevas |
| D50 | Pestañas «Gen. *g*» + Mejor 1/2/3 | Pausar a mitad no salta a la solución final |
| D51 | Rampa de calor en tonos de miel + urbana, agua y caminos encima | Se lee como intensidad sin confundirse con el agua; conserva la referencia del mapa |
| D52 | `ResultsPanel` bajo el mapa | La tabla necesita ancho; la evolución sigue visible a un lado |
| D53 | Precisión al mostrar | Cifras legibles; el API conserva la precisión de D23 |
| D54 | Etiquetas de indicadores y tabla | Faltaban en §10.4 |
| D55 | IDs de apiario en el mapa | Relaciona la tabla con el mapa |
| D56 | Con movimiento reducido, la corrida llega al final con Mejor 1 | Respeta la preferencia del sistema sin ocultar resultados |
| D57 | Semillas de demostración 4821, 1001 y 1007 | Precargables y accesibles con un clic al presentar |
| D58 | Ícono propio `app/icon.svg` | Identidad en la pestaña; evita el 404 de `/favicon.ico` |
| D59 | `vitest.config.mts` | Quita el aviso de Vite sobre ESM en un paquete CommonJS |
| D60 | Detalles de la evaluación experimental: AG con paro de producción + tope de evaluaciones y sin límite de tiempo, voraz una vez por mapa, generación al 95 %, Mann–Whitney | Resolver ambigüedades de §5.8, §9 y `01-propuesta.md` §11 sin cambiar `/api/run` |
| D61 | Cierre de la versión 1.0.0: tiempos medidos en §5.4 y §7, etiqueta `v1.0.0` y Release en ambos repositorios; reporte y presentación fuera de C6.1 | Documentar lo medido y marcar una versión estable sin cambiar el código |
