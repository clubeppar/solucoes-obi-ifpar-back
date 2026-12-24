"""
Errors of the API and how they become HTTP responses.

Every error answer has the same shape, ``{"message": "..."}`` (plus extra
fields given in ``payload``), which is what the frontend reads.

Raise one of the ``ApiError`` subclasses anywhere (routes, services, DTOs) and
the handlers registered by ``register_error_handlers`` turn it into the
response. The services don't depend on FastAPI because of this.
"""
import logging
import traceback

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("solucoes_obi")

class ApiError(Exception):
    status_code = 500

    def __init__(self, message: str, status_code: int | None = None, payload: dict | None = None):
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        self.payload = payload

    def to_dict(self) -> dict:
        body = dict(self.payload or {})
        body["message"] = self.message
        return body

class MissingField(ApiError):
    status_code = 400

class InvalidField(ApiError):
    status_code = 400

class Unauthorized(ApiError):
    status_code = 401

class Forbidden(ApiError):
    status_code = 403

class ContentNotFound(ApiError):
    status_code = 404

class Conflict(ApiError):
    status_code = 409

class ServiceUnavailable(ApiError):
    status_code = 503

def _field_name(loc: tuple) -> str:
    # ("body", "year") -> "year" | ("query", "level") -> "level" | ("body",) -> ""
    parts = [str(part) for part in loc if part not in ("body", "query", "path", "header")]
    return ".".join(parts)

def validation_message(exc: RequestValidationError) -> str:
    """One readable sentence for the first validation error, in the format the API always used."""
    errors = exc.errors()
    if not errors:
        return "Invalid request"

    error = errors[0]
    kind = error.get("type", "")
    field = _field_name(tuple(error.get("loc", ())))

    if kind == "json_invalid":
        return "Invalid JSON body"
    if not field:
        if kind == "missing":
            return "Missing JSON body"
        return f"Invalid JSON body: {error.get('msg', '')}"
    if kind == "missing":
        return f'Missing field "{field}"'

    # messages raised by our validators come as "Value error, <text>"
    message = str(error.get("msg", "")).removeprefix("Value error, ")
    return f'Invalid field "{field}": {message}'

async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(exc.to_dict(), status_code=exc.status_code)

async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    # 400 (not FastAPI's default 422): the frontend uses 422 for "compilation error".
    # "input" is left out: it would echo back the whole body (e.g. the user's code)
    errors = [
        {"type": error.get("type"), "loc": error.get("loc"), "msg": error.get("msg")}
        for error in exc.errors()
    ]
    return JSONResponse(
        {"message": validation_message(exc), "errors": jsonable_encoder(errors)},
        status_code=400,
    )

async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    # e.g. 404 for an unknown route or 405 for a wrong method
    return JSONResponse(
        {"message": str(exc.detail)},
        status_code=exc.status_code,
        headers=getattr(exc, "headers", None),
    )

def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)

    @app.middleware("http")
    async def unexpected_error_middleware(request: Request, call_next):
        # Unexpected errors would otherwise become a plain text 500 created
        # outside of the CORS middleware, which the browser reports as a CORS
        # error instead of showing the message. This middleware is added
        # before CORS, so CORS wraps it and adds its headers to this answer.
        try:
            return await call_next(request)
        except Exception:
            logger.error("Unexpected error on %s %s\n%s", request.method, request.url.path, traceback.format_exc())
            return JSONResponse({"message": "Internal server error"}, status_code=500)
