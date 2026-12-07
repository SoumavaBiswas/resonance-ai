"""Domain and API exception hierarchy."""

from typing import Any


class AppError(Exception):
    """Base application exception."""

    status_code: int = 500
    error_code: str = "INTERNAL_ERROR"

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.details = details or {}


class NotFoundError(AppError):
    status_code = 404
    error_code = "NOT_FOUND"


class ValidationError(AppError):
    status_code = 422
    error_code = "VALIDATION_ERROR"


class ConflictError(AppError):
    status_code = 409
    error_code = "CONFLICT"


class ConsentRequiredError(AppError):
    status_code = 400
    error_code = "CONSENT_REQUIRED"


class DoNotCallError(AppError):
    status_code = 403
    error_code = "DO_NOT_CALL"


class UnauthorizedError(AppError):
    status_code = 401
    error_code = "UNAUTHORIZED"


class ForbiddenError(AppError):
    status_code = 403
    error_code = "FORBIDDEN"


class RateLimitExceededError(AppError):
    status_code = 429
    error_code = "RATE_LIMIT_EXCEEDED"


class ExternalIntegrationError(AppError):
    status_code = 502
    error_code = "EXTERNAL_INTEGRATION_ERROR"
