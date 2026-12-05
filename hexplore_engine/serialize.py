"""Conversion of engine results into dicts that follow the API contract (§6).

Grids use ``{"width", "height", "encoding": "base64-uint8-rowmajor", "data"}``:
row 0 is north and the index is ``row * width + column``.
"""

import base64

import numpy as np

from hexplore_engine.config import ENGINE_VERSION, FINE_CELL_M, ZONES
from hexplore_engine.mapgen import MapResult

GRID_ENCODING = "base64-uint8-rowmajor"


def encode_grid(values: np.ndarray) -> dict:
    """Encode a 2-D uint8 array as a contract grid (without ``cell_m``)."""
    array = np.asarray(values)
    if array.ndim != 2 or array.dtype != np.uint8:
        raise ValueError(f"expected a 2-D uint8 array, got {array.dtype} {array.shape}")
    height, width = array.shape
    data = base64.b64encode(np.ascontiguousarray(array).tobytes()).decode("ascii")
    return {"width": width, "height": height, "encoding": GRID_ENCODING, "data": data}


def decode_grid(payload: dict) -> np.ndarray:
    """Inverse of :func:`encode_grid` (used by tests and tools)."""
    if payload["encoding"] != GRID_ENCODING:
        raise ValueError(f"unsupported encoding {payload['encoding']!r}")
    raw = np.frombuffer(base64.b64decode(payload["data"]), dtype=np.uint8)
    return raw.reshape(payload["height"], payload["width"])


def map_to_dict(result: MapResult) -> dict:
    """Body of ``GET /api/map`` (§6.3)."""
    grid = encode_grid(result.grid)
    return {
        "seed": result.seed,
        "engine_version": ENGINE_VERSION,
        "grid": {
            "width": grid["width"],
            "height": grid["height"],
            "cell_m": FINE_CELL_M,
            "encoding": grid["encoding"],
            "data": grid["data"],
        },
        "zones": [{"code": code, "key": ZONES[code][0]} for code in sorted(ZONES)],
        "towns": [{"x_m": town.x_m, "y_m": town.y_m} for town in result.towns],
        "stats": {"proportions": dict(result.proportions), "attempts": result.attempts},
    }
