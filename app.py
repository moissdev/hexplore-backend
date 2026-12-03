"""FastAPI entry point. Vercel detects and serves the `app` object defined here."""

from fastapi import FastAPI

from hexplore_api.routes import router
from hexplore_engine import ENGINE_VERSION

app = FastAPI(
    title="Hexplore API",
    description="Evolutionary apiary placement with a genetic algorithm.",
    version=ENGINE_VERSION,
)
app.include_router(router)
