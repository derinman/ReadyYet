"""The one error shape every response uses: a stable code and a plain message.

Routers raise `ApiError(status, code, message)`. Nothing else reaches the client:
no stack traces, no SQL, no exception text.
"""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException


class ErrorResponse(BaseModel):
    code: str
    message: str
    field: str | None = None


class ApiError(Exception):
    def __init__(
        self, status_code: int, code: str, message: str, field: str | None = None
    ) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.error = ErrorResponse(code=code, message=message, field=field)


def error_response(
    status_code: int, code: str, message: str, field: str | None = None
) -> JSONResponse:
    body = ErrorResponse(code=code, message=message, field=field)
    return JSONResponse(status_code=status_code, content=body.model_dump())


logger = logging.getLogger("readyyet.errors")

_LOCATIONS = {"body", "query", "path", "header", "cookie"}


def _field_name(loc: tuple) -> str:
    parts = [str(p) for p in loc]
    if parts and parts[0] in _LOCATIONS:
        parts = parts[1:]
    return ".".join(parts) or "body"


_HTTP_CODES = {
    404: ("not_found", "Not found."),
    405: ("method_not_allowed", "Method not allowed."),
}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=exc.error.model_dump())

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        code, message = _HTTP_CODES.get(exc.status_code, ("http_error", "Request failed."))
        return error_response(exc.status_code, code, message)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        first = exc.errors()[0]
        field = _field_name(tuple(first.get("loc", ())))
        # Pydantic's message only, never the rejected input.
        return error_response(
            422, "validation_error", f"{field}: {first.get('msg', 'invalid')}", field
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled error on %s %s", request.method, _route(request))
        return error_response(
            500, "internal_error", "Something went wrong. Please try again."
        )


def _route(request: Request) -> str:
    """The route template (e.g. /api/tickets/{id}), never the raw path, which may
    carry a Claim code."""
    route = request.scope.get("route")
    return getattr(route, "path", "<unmatched>")


_ERROR_REF = {"$ref": "#/components/schemas/ErrorResponse"}


def install_error_schema(app: FastAPI) -> None:
    """Document the error shape in OpenAPI: every operation lists 422 and 500 with
    ErrorResponse, replacing FastAPI's own validation schema. Routers add their
    other error statuses with `responses=error_responses(401, 404, ...)`."""
    from fastapi.openapi.utils import get_openapi

    def openapi() -> dict:
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
        schemas = schema.setdefault("components", {}).setdefault("schemas", {})
        schemas.pop("HTTPValidationError", None)
        schemas.pop("ValidationError", None)
        schemas["ErrorResponse"] = ErrorResponse.model_json_schema()
        for operations in schema.get("paths", {}).values():
            for operation in operations.values():
                responses = operation.setdefault("responses", {})
                responses["422"] = _error_doc("Malformed input; `field` names it.")
                responses["500"] = _error_doc("Unexpected failure; no details are shown.")
        app.openapi_schema = schema
        return schema

    app.openapi = openapi  # type: ignore[method-assign]


def _error_doc(description: str) -> dict:
    return {"description": description, "content": {"application/json": {"schema": _ERROR_REF}}}


def error_responses(*statuses: int) -> dict:
    """`responses=` entry for a route: these statuses return ErrorResponse."""
    return {status: {"model": ErrorResponse} for status in statuses}
