"""Consistent API error responses."""
from fastapi import FastAPI, Request
from starlette.exceptions import HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DisconnectionError, InterfaceError, OperationalError

from backend.tactiq_explanations.contracts import ExplanationError
from .dependencies import DatabaseUnavailable
from .read_service import ResourceNotFound


def error_response(status, code, message, details=None):
    return JSONResponse(status_code=status, content={
        "error": {"code": code, "message": message, "details": details}
    })


def register_handlers(app: FastAPI):
    @app.exception_handler(ExplanationError)
    async def explanation_error(request: Request, exc: ExplanationError):
        return error_response(exc.status, exc.code, exc.message)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return error_response(exc.status_code, "not_found" if exc.status_code == 404 else "request_error",
                              str(exc.detail))

    @app.exception_handler(ResourceNotFound)
    async def missing_resource(request: Request, exc: ResourceNotFound):
        return error_response(404, "not_found", str(exc))

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        details = [{"location": list(e["loc"]), "message": e["msg"]} for e in exc.errors()]
        return error_response(422, "validation_error", "Invalid request parameters.", details)

    async def database_error(request: Request, exc: Exception):
        return error_response(503, "database_unavailable", "Database service unavailable.")

    for kind in (DatabaseUnavailable, OperationalError, InterfaceError, DisconnectionError):
        app.add_exception_handler(kind, database_error)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        return error_response(500, "internal_error", "An unexpected error occurred.")
