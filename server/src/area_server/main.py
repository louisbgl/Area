import asyncio
import math
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from area_server import errors
from area_server.auth.router import router as auth_router
from area_server.catalogue.registry import create_registry
from area_server.catalogue.router import router as catalogue_router
from area_server.connections.crypto import token_cipher
from area_server.connections.router import router as connections_router
from area_server.db import session_factory
from area_server.health.router import router as health_router
from area_server.hooks.runner import Heartbeat, run_hooks
from area_server.runs.router import router as runs_router
from area_server.workflows.router import router as workflows_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    token_cipher()  # Fail at startup rather than on the first token write.
    app.state.node_registry = create_registry()
    task = None
    heartbeat = None
    if os.getenv("HOOK_RUNNER_ENABLED", "true").lower() == "true":
        interval = float(os.getenv("HOOK_POLL_INTERVAL", "30"))
        if not math.isfinite(interval) or interval <= 0:
            raise ValueError("HOOK_POLL_INTERVAL must be a positive, finite number")
        heartbeat = Heartbeat(interval)
        task = asyncio.create_task(
            run_hooks(session_factory(), app.state.node_registry, interval, heartbeat),
            name="hook-runner",
        )
    app.state.hook_runner = task
    app.state.hook_heartbeat = heartbeat
    try:
        yield
    finally:
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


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
    # The web client's refresh cookie: only for the origins above, never `*`
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
errors.install(app)

for router in (
    auth_router,
    catalogue_router,
    health_router,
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
