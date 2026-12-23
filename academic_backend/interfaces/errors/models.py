"""统一错误模型。

对外只暴露错误分类、消息与可选细节；不包含异常堆栈、数据库原始路径或口令。
"""

from __future__ import annotations

from enum import Enum
from typing import Any


class ErrorCode(str, Enum):
    INVALID_ARGUMENT = "INVALID_ARGUMENT"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    BUSINESS_RULE = "BUSINESS_RULE"
    IDEMPOTENCY_CONFLICT = "IDEMPOTENCY_CONFLICT"
    DATABASE_ERROR = "DATABASE_ERROR"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class AppError(Exception):
    """应用错误基类。"""

    code: ErrorCode = ErrorCode.INTERNAL_ERROR
    default_message = "internal error"

    def __init__(self, message: str | None = None, details: dict[str, Any] | None = None) -> None:
        self.message = message or self.default_message
        self.details = dict(details or {})
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "code": self.code.value,
            "message": self.message,
            "details": self.details,
        }
        return payload


class ValidationError(AppError):
    code = ErrorCode.INVALID_ARGUMENT
    default_message = "invalid argument"


class AuthenticationError(AppError):
    code = ErrorCode.UNAUTHENTICATED
    default_message = "authentication required"


class PermissionDeniedError(AppError):
    code = ErrorCode.PERMISSION_DENIED
    default_message = "permission denied"


class NotFoundError(AppError):
    code = ErrorCode.NOT_FOUND
    default_message = "resource not found"


class ConflictError(AppError):
    code = ErrorCode.CONFLICT
    default_message = "conflict"


class BusinessRuleError(AppError):
    code = ErrorCode.BUSINESS_RULE
    default_message = "business rule rejected"


class IdempotencyConflictError(AppError):
    code = ErrorCode.IDEMPOTENCY_CONFLICT
    default_message = "idempotency key reused with different request"


class DatabaseError(AppError):
    code = ErrorCode.DATABASE_ERROR
    default_message = "database error"


class ServiceUnavailableError(AppError):
    code = ErrorCode.SERVICE_UNAVAILABLE
    default_message = "service unavailable"


class InternalError(AppError):
    code = ErrorCode.INTERNAL_ERROR
    default_message = "internal error"
