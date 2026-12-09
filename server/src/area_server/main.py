import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from area_server import errors
from area_server.auth.router import router as auth_router
from area_server.catalogue.registry import create_registry
from area_server.catalogue.router import router as catalogue_router
from area_server.connections.router import router as connections_router
from area_server.runs.router import router as runs_router
from area_server.workflows.router import router as workflows_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.node_registry = create_registry()
    yield


app = FastAPI(title="AREA API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:8081,http://127.0.0.1:8081"
        ).split(",")
        if origin.strip()
    ],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
errors.install(app)

for router in (
    auth_router,
    catalogue_router,
    connections_router,
    workflows_router,
    runs_router,
):
    app.include_router(router)


def _openapi() -> dict[str, Any]:
    """Generated spec, plus the shared `Problem` schema every error response points to."""
    if app.openapi_schema is None:
        spec = get_openapi(title=app.title, version=app.version, routes=app.routes)
        schemas = spec.setdefault("components", {}).setdefault("schemas", {})
        problem = errors.Problem.model_json_schema(ref_template="#/components/schemas/{model}")
        schemas.update(problem.pop("$defs", {}))
        schemas["Problem"] = problem
        app.openapi_schema = spec
    return app.openapi_schema


app.openapi = _openapi  # type: ignore[method-assign]
