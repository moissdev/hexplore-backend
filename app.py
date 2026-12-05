"""FastAPI entry point. Vercel detects and serves the `app` object defined here."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from hexplore_api.routes import router
from hexplore_engine import ENGINE_VERSION
from hexplore_engine.mapgen import MapGenerationError

app = FastAPI(
    title="Hexplore API",
    description="Evolutionary apiary placement with a genetic algorithm.",
    version=ENGINE_VERSION,
)
app.include_router(router)


@app.exception_handler(MapGenerationError)
async def map_generation_failed(_request: Request, _exc: MapGenerationError) -> JSONResponse:
    """Contract §6.5: no valid map after MAX_MAP_ATTEMPTS. Never expose internals."""
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "MAP_GENERATION_FAILED",
                "message": "No valid map could be generated for this seed.",
            }
        },
    )
