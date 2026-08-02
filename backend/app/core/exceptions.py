"""
Custom exceptions and error response handling.
"""
from fastapi import HTTPException, status
from typing import Optional, Any


class APIError(HTTPException):
    """
    Base API exception with consistent error response format.
    """
    def __init__(
        self,
        status_code: int,
        detail: str,
        error_code: Optional[str] = None,
        context: Optional[dict] = None
    ):
        self.error_code = error_code or "UNKNOWN_ERROR"
        self.context = context or {}
        super().__init__(status_code=status_code, detail=detail)


class AuthenticationError(APIError):
    """Authentication related errors."""
    def __init__(self, detail: str = "Authentication failed", context: Optional[dict] = None):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            error_code="AUTHENTICATION_ERROR",
            context=context
        )


class AuthorizationError(APIError):
    """Authorization related errors."""
    def __init__(self, detail: str = "Insufficient permissions", context: Optional[dict] = None):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
            error_code="AUTHORIZATION_ERROR",
            context=context
        )


class NotFoundError(APIError):
    """Resource not found errors."""
    def __init__(self, detail: str = "Resource not found", context: Optional[dict] = None):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail,
            error_code="NOT_FOUND",
            context=context
        )


class ValidationError(APIError):
    """Validation errors."""
    def __init__(self, detail: str = "Validation failed", context: Optional[dict] = None):
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=detail,
            error_code="VALIDATION_ERROR",
            context=context
        )


class ServiceUnavailableError(APIError):
    """External service unavailable errors."""
    def __init__(self, detail: str = "Service unavailable", context: Optional[dict] = None):
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=detail,
            error_code="SERVICE_UNAVAILABLE",
            context=context
        )


class ExternalServiceError(APIError):
    """External service integration errors."""
    def __init__(self, service: str, detail: str = "External service error", context: Optional[dict] = None):
        super().__init__(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=detail,
            error_code=f"{service.upper()}_SERVICE_ERROR",
            context=context
        )
