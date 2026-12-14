"""Every error leaves the API as RFC 9457 `application/problem+json`.

Clients switch on `code` (stable, snake_case), never on `title` or `detail`.
"""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

PROBLEM_MEDIA_TYPE = "application/problem+json"


class FieldError(BaseModel):
    loc: str
    """Where the error is, e.g. `steps.1.params.message`."""
    code: str
    message: str


class Problem(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    code: str
    detail: str | None = None
    errors: list[FieldError] = []


class ApiError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        title: str,
        detail: str | None = None,
        errors: list[FieldError] | None = None,
    ) -> None:
        self.problem = Problem(
            title=title, status=status, code=code, detail=detail, errors=errors or []
        )


def not_implemented() -> ApiError:
    return ApiError(501, "not_implemented", "Not implemented yet")


_DESCRIPTIONS = {
    400: "Bad request",
    401: "Missing, invalid or expired access token",
    403: "Forbidden",
    404: "Not found",
    409: "Conflict with the current state",
    422: "Body or parameters are invalid",
    502: "A third-party service failed",
    503: "A dependency is unavailable",
}


def problems(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """OpenAPI `responses` entries for the given error statuses."""
    return {
        status: {
            "description": _DESCRIPTIONS[status],
            "content": {PROBLEM_MEDIA_TYPE: {"schema": {"$ref": "#/components/schemas/Problem"}}},
        }
        for status in statuses
    }


def _response(problem: Problem) -> JSONResponse:
    return JSONResponse(
        problem.model_dump(), status_code=problem.status, media_type=PROBLEM_MEDIA_TYPE
    )


async def _api_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ApiError)  # noqa: S101 - type narrowing only
    return _response(exc.problem)


async def _validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101 - type narrowing only
    errors = [
        FieldError(
            loc=".".join(str(part) for part in err["loc"][1:]),
            code=err["type"],
            message=err["msg"],
        )
        for err in exc.errors()
    ]
    return _response(
        Problem(title="Validation failed", status=422, code="validation_failed", errors=errors)
    )


async def _http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101 - type narrowing only
    title = _DESCRIPTIONS.get(exc.status_code, str(exc.detail))
    code = title.lower().replace(" ", "_")
    return _response(Problem(title=title, status=exc.status_code, code=code))


def install(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
