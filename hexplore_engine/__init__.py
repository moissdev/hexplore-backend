"""Hexplore engine: pure Python package with no web dependencies."""

from hexplore_engine.config import ENGINE_VERSION
from hexplore_engine.layers import EvalLayers, build_layers
from hexplore_engine.mapgen import MapGenerationError, MapResult, generate_map

__all__ = [
    "ENGINE_VERSION",
    "EvalLayers",
    "MapGenerationError",
    "MapResult",
    "build_layers",
    "generate_map",
]
