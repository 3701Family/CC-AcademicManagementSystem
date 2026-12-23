"""HTTP 传输层错误与后端错误状态码映射。"""

from __future__ import annotations

from typing import Mapping

from academic_backend.interfaces.errors import (
    AppError,
    AuthenticationError,
    BusinessRuleError,
    ConflictError,
    DatabaseError,
    IdempotencyConflictError,
    InternalError,
    NotFoundError,
    PermissionDeniedError,
    ServiceUnavailableError,
    ValidationError,
)


class HttpRequestError(Exception):
    """发生在进入 Facade 之前的 HTTP 传输层错误。"""

    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        self.status = status
        self.code = code
        self.message = message
        self.headers = dict(headers or {})
        super().__init__(message)

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message, "details": {}}


def status_for_app_error(error: AppError) -> int:
    if isinstance(error, ValidationError):
        return 400
    if isinstance(error, AuthenticationError):
        return 401
    if isinstance(error, PermissionDeniedError):
        return 403
    if isinstance(error, NotFoundError):
        return 404
    if isinstance(error, (ConflictError, IdempotencyConflictError)):
        return 409
    if isinstance(error, BusinessRuleError):
        return 422
    if isinstance(error, ServiceUnavailableError):
        return 503
    if isinstance(error, (DatabaseError, InternalError)):
        return 500
    return 500
