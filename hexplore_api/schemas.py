"""Pydantic models that mirror the API contract (docs/02-tecnico.md §6)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """Response of GET /api/health (contract §6.1)."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"]
    engine_version: str
