"""Canonical constants of the Hexplore engine.

Every numeric constant of the engine lives here and must match docs/02-tecnico.md §4.
Changing a value is a model change: register it in docs/DECISIONS.md first.
"""

ENGINE_VERSION = "1.0.0"

# --- Seeds (§5.1, D14) --------------------------------------------------------
SEED_MIN = 0
SEED_MAX = 2**31 - 1

# --- Map ----------------------------------------------------------------------
MAP_SIZE_M = 20_000
FINE_CELL_M = 100
FINE_N = 200  # fine grid (visual)
EVAL_CELL_M = 200
EVAL_N = 100  # evaluation grid
EVAL_FACTOR = 2  # 2x2 fine cells per evaluation cell
N_TOWNS = 3

# Zones: code -> (key, potential, risk, prohibited)
ZONES: dict[int, tuple[str, float, float, bool]] = {
    0: ("selva", 1.0, 0.0, False),
    1: ("matorral", 0.6, 0.0, False),
    2: ("cultivo_bajo", 0.5, 0.0, False),
    3: ("intensiva", 0.7, 1.0, False),
    4: ("pastizal", 0.2, 0.0, False),
    5: ("urbana", 0.1, 0.0, True),
    6: ("agua", 0.0, 0.0, True),
    7: ("camino", 0.0, 0.0, True),
}
RISK_BUFFER_M = 1_000
RISK_BUFFER_VALUE = 0.5
URBAN_SAFETY_M = 500

# Generator proportion targets (fraction of the map) and valid ranges
TARGETS = {"agua": 0.03, "urbana": 0.035, "cultivos": 0.20, "intensiva_de_cultivos": 0.40}
VEG_SPLIT = {"selva": 40, "matorral": 15, "pastizal": 15}  # split of the rest, proportional
VALID_RANGES = {
    "selva": (0.35, 0.45),
    "matorral": (0.10, 0.20),
    "pastizal": (0.10, 0.20),
    "cultivos": (0.15, 0.25),
    "agua": (0.02, 0.05),
    "urbana": (0.02, 0.05),
    "intensiva_de_cultivos": (0.30, 0.50),  # D16, from 01-propuesta.md §4.2
}
MAX_MAP_ATTEMPTS = 20

# --- Map generator details (§5.2, D16) ----------------------------------------
NOISE_SCALE_RANGE_M = (4_000.0, 6_000.0)  # base scale, drawn per field
RIVER_SOURCE_QUANTILE = 0.90  # river starts in the highest 10 % of elevation
TOWN_ELEVATION_QUANTILES = (0.30, 0.70)
TOWN_MIN_SEPARATION_M = 6_000
TOWN_RADIUS_RANGE_M = (1_000.0, 1_500.0)
URBAN_NOISE_AMPLITUDE = 0.5  # urban score factor: 1 + amplitude * (noise - 0.5)
ROAD_SLOPE_WEIGHT = 4.0  # road cost = 1 + weight * normalized slope
ROAD_WATER_COST = 20.0
ROAD_EXISTING_COST = 0.3
EDGE_ROADS_RANGE = (1, 2)
PARCEL_SIDE_RANGE = (3, 8)  # cells per side
PARCEL_ROAD_DECAY_M = 1_500
INTENSIVE_GROUP_RADIUS_M = 1_000
SELVA_NEAR_INTENSIVE_M = 2_000  # validation: some selva within this distance of intensiva
SELVA_FAR_FROM_ROAD_M = 3_000  # validation: some selva at least this far from any road

# --- Noise (§5.2 step 1, D14) -------------------------------------------------
NOISE_OCTAVES = 4
NOISE_PERSISTENCE = 0.5  # amplitude multiplier per octave
NOISE_LACUNARITY = 2.0  # frequency multiplier per octave

# --- Production model ---------------------------------------------------------
Q_KG = 30.0
K_MAX_KG_PER_EVAL_CELL = 0.6  # = 0.15 kg/ha
LAMBDA_M = 2_000
R_M = 6_000
PRICE_MXN_KG = 50.0
COST_HIVE_MXN = 850.0
COST_APIARY_MXN = 5_000.0

# --- Objectives and constraints -----------------------------------------------
S_MAX = 0.20
D_REF_M = 2_000
W_PROFIT = 0.55
W_EXPOSURE = 0.20
W_ACCESS = 0.15
W_COMPETITION = 0.10

# --- Genetic algorithm --------------------------------------------------------
N_MAX = 12
C_MAX = 60
POP_SIZE = 100
MAX_GENERATIONS = 200  # D24 (was 300): bounds the worst case within the /api/run target
PATIENCE = 50
IMPROVEMENT_EPS = 1e-6
P_CROSSOVER = 0.9
BLX_ALPHA = 0.5
SIGMA_XY_M = 500.0
SIGMA_HIVES = 3.0  # per-gene mutation probability = 1/36
P_SWITCH_OFF = 0.05
P_SWITCH_ON = 0.05
INIT_ACTIVE_RANGE = (2, 8)
INIT_HIVES_RANGE = (10, 40)
TOURNAMENT_K = 3
ELITE = 2
TIMEOUT_S = 25.0
EVAL_BUDGET = 30_000  # for experiments and baselines

# --- Greedy search (§5.8; also estimates B_alc, D22) ---------------------------
GREEDY_GRID_STEP = 4  # candidate evaluation cells: one of every 4 per axis
GREEDY_START_HIVES = 20  # hives of a newly added apiary
GREEDY_HIVES_STEP = 5  # hive tuning in {5, 10, ..., C_MAX}

# --- Top-3 selection ----------------------------------------------------------
HEATMAP_SCALE_MAX = 2.0  # T/K mapped to 0-255 over [0, 2]; 1 = demand equals flowering (D23)

TOP_K = 3
DUPLICATE_DISTANCE_M = 1_000  # chosen among every unique individual of the run (D21)
