import logging

from fastapi import FastAPI, Request

from fastapi.exceptions import RequestValidationError

from fastapi.responses import JSONResponse

from starlette.exceptions import HTTPException

from app.schemas.api import ErrorResponse

logger = logging.getLogger(__name__)


ERROR_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    422: "VALIDATION_ERROR",
    500: "INTERNAL_SERVER_ERROR",
    503: "SERVICE_UNAVAILABLE",
}


async def http_exception_handler(request: Request, exc: HTTPException):

    response = ErrorResponse(
        success=False,
        message=str(exc.detail),
        error_code=ERROR_CODES.get(exc.status_code, "HTTP_ERROR"),
    )

    return JSONResponse(
        status_code=exc.status_code,
        content=response.model_dump(mode="json"),
        headers=exc.headers,
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError):

    errors = []

    for error in exc.errors():

        field = ".".join(str(item) for item in error["loc"])

        errors.append({"field": field, "message": error["msg"], "type": error["type"]})

    response = ErrorResponse(
        success=False,
        message="Request validation failed",
        error_code="VALIDATION_ERROR",
    )

    content = response.model_dump(mode="json")

    content["errors"] = errors

    return JSONResponse(status_code=422, content=content)


async def unexpected_exception_handler(request: Request, exc: Exception):

    logger.error(
        "Unhandled exception at %s",
        request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )

    response = ErrorResponse(
        success=False,
        message="An unexpected server error occurred",
        error_code="INTERNAL_SERVER_ERROR",
    )

    return JSONResponse(status_code=500, content=response.model_dump(mode="json"))


def register_exception_handlers(app: FastAPI):

    app.add_exception_handler(HTTPException, http_exception_handler)

    app.add_exception_handler(RequestValidationError, validation_exception_handler)

    app.add_exception_handler(Exception, unexpected_exception_handler)
