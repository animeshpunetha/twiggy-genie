"""Turns business errors into HTTP responses."""

from fastapi import Request
from fastapi.responses import JSONResponse

from app.errors import AppError, ErrorCode

STATUS_CODES = {
    ErrorCode.INVALID_CREDENTIALS: 401,
    ErrorCode.INVALID_TOKEN: 401,
    ErrorCode.RESTAURANT_NOT_FOUND: 404,
    ErrorCode.DISH_NOT_FOUND: 404,
    ErrorCode.ORDER_NOT_FOUND: 404,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.GENIE_UNAVAILABLE: 503,
}
DEFAULT_STATUS = 409  # valid request, but a business rule says no


def handle_app_error(_: Request, error: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=STATUS_CODES.get(error.code, DEFAULT_STATUS),
        content={"error": {"code": error.code, "message": error.message}},
    )
