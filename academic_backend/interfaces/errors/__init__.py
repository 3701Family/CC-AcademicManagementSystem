"""统一错误类型。"""

from academic_backend.interfaces.errors.models import (
    AppError,
    AuthenticationError,
    BusinessRuleError,
    ConflictError,
    DatabaseError,
    ErrorCode,
    IdempotencyConflictError,
    InternalError,
    NotFoundError,
    PermissionDeniedError,
    ServiceUnavailableError,
    ValidationError,
)

__all__ = [
    "AppError",
    "AuthenticationError",
    "BusinessRuleError",
    "ConflictError",
    "DatabaseError",
    "ErrorCode",
    "IdempotencyConflictError",
    "InternalError",
    "NotFoundError",
    "PermissionDeniedError",
    "ServiceUnavailableError",
    "ValidationError",
]
