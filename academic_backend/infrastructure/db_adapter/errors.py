"""WKGDB HTTP/JSON 错误与统一错误翻译。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from academic_backend.interfaces.errors import (
    AppError,
    BusinessRuleError,
    ConflictError,
    DatabaseError,
    InternalError,
    PermissionDeniedError,
    ServiceUnavailableError,
    ValidationError,
)


@dataclass
class DbHttpError(Exception):
    """协议层原始错误（不含请求体，避免把敏感参数带入日志）。"""

    http_status: int
    code: str
    sqlstate: str | None
    message: str
    tx_state: str | None = None
    statement_index: int | None = None

    def __str__(self) -> str:  # pragma: no cover - 仅用于诊断
        return f"HTTP {self.http_status} {self.code}: {self.message}"


class DbSessionExpiredError(ServiceUnavailableError):
    """WKGDB 会话失效（服务重启、会话被删除或引擎终态关闭）。"""


def _details(error: DbHttpError) -> dict[str, Any]:
    details: dict[str, Any] = {"http_status": error.http_status, "database_code": error.code}
    if error.sqlstate:
        details["sqlstate"] = error.sqlstate
    if error.tx_state:
        details["tx_state"] = error.tx_state
    if error.statement_index is not None:
        details["statement_index"] = error.statement_index
    return details


def translate_db_error(error: DbHttpError) -> AppError:
    """把 WKGDB 协议错误翻译为统一错误模型的错误。

    数据库唯一/外键/检查约束错误在应用层分别体现为冲突或业务规则拒绝；
    认证、会话失效和引擎终态错误体现为服务不可用/内部错误。
    """

    sqlstate = error.sqlstate or ""
    details = _details(error)

    if error.code == "SESSION_NOT_FOUND":
        return DbSessionExpiredError("database session expired", details)
    if error.http_status == 503 or error.code == "SERVICE_UNAVAILABLE":
        return ServiceUnavailableError("database service is not ready", details)
    if error.http_status == 500 or error.code == "INTERNAL_ERROR":
        return InternalError("database internal error", details)
    if error.http_status == 401 or error.code == "AUTH_FAILED":
        return ServiceUnavailableError("database authentication failed", details)
    if error.code in {"DB_BUSY", "SESSION_BUSY"}:
        return ConflictError("database is busy", details)
    if error.http_status == 400 and error.code == "INVALID_REQUEST":
        return DatabaseError("invalid database request", details)
    if error.http_status == 400 and error.code == "SQL_ERROR":
        if sqlstate == "23505":
            return ConflictError("database unique constraint violated", details)
        if sqlstate in {"23503", "23514"}:
            return BusinessRuleError("database constraint rejected the operation", details)
        if sqlstate == "23502":
            return ValidationError("required database value is missing", details)
        if sqlstate == "42501":
            return PermissionDeniedError("database permission denied", details)
        if sqlstate in {"08P01", "42P02"}:
            return ValidationError("invalid database parameters", details)
        return DatabaseError("database rejected the SQL statement", details)
    return DatabaseError("database request failed", details)
