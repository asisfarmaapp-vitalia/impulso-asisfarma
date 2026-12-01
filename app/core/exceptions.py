"""Application domain exceptions and safe HTTP exception handlers."""

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base domain exception with user-friendly message and HTTP status."""

    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST, code: str = "app_error"):
        self.message = message
        self.status_code = status_code
        self.code = code
        super().__init__(message)


class NotFoundError(AppError):
    def __init__(self, message: str = "Recurso no encontrado.", code: str = "not_found"):
        super().__init__(message, status.HTTP_404_NOT_FOUND, code)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Sesión no válida o expirada.", code: str = "unauthorized"):
        super().__init__(message, status.HTTP_401_UNAUTHORIZED, code)


class ForbiddenError(AppError):
    def __init__(self, message: str = "No tienes permisos para realizar esta acción.", code: str = "forbidden"):
        super().__init__(message, status.HTTP_403_FORBIDDEN, code)


class ConflictError(AppError):
    def __init__(self, message: str = "Conflicto de integridad en la operación.", code: str = "conflict"):
        super().__init__(message, status.HTTP_409_CONFLICT, code)


class StorageFullError(AppError):
    def __init__(self, message: str = "Espacio de almacenamiento insuficiente.", code: str = "storage_full"):
        super().__init__(message, status.HTTP_507_INSUFFICIENT_STORAGE, code)


class RateLimitError(AppError):
    def __init__(self, message: str = "Demasiadas solicitudes. Intenta de nuevo en un momento.", code: str = "rate_limit"):
        super().__init__(message, status.HTTP_429_TOO_MANY_REQUESTS, code)


async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "code": exc.code},
    )


async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail, "code": "http_error"},
    )


async def unhandled_exception_handler(_: Request, __: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Ocurrió un error interno inesperado. Por favor intenta nuevamente.", "code": "internal_error"},
    )
