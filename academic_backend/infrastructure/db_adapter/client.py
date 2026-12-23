"""WKGDB HTTP/JSON v2 客户端。

只使用标准库 ``urllib``，不直接访问数据库文件。
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, time as dt_time
from decimal import Decimal
from typing import Any, Iterator, Mapping, Sequence
from urllib.parse import quote

from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.db_adapter.errors import (
    DbHttpError,
    DbSessionExpiredError,
    translate_db_error,
)
from academic_backend.interfaces.errors import AppError, ServiceUnavailableError, ValidationError


@dataclass(frozen=True)
class DbHealth:
    status: str
    protocol_version: int
    recovery_status: str | None
    limits: dict[str, int]
    capabilities: dict[str, bool]
    raw: dict[str, Any]


@dataclass(frozen=True)
class DbSessionInfo:
    session_id: str
    current_user: str
    roles: tuple[str, ...]
    tx_state: str
    protocol_version: int


@dataclass(frozen=True)
class DbColumn:
    name: str
    type_code: str
    type_name: str


@dataclass(frozen=True)
class DbResult:
    kind: str
    columns: tuple[DbColumn, ...]
    rows: tuple[tuple[Any, ...], ...]
    affected_rows: int | None
    truncated: bool
    tx_state: str | None

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> "DbResult":
        columns = tuple(
            DbColumn(
                name=str(column.get("name", "")),
                type_code=str(column.get("type_code", "")),
                type_name=str(column.get("type_name", "")),
            )
            for column in (payload.get("columns") or [])
        )
        rows = tuple(tuple(row) for row in (payload.get("rows") or []))
        affected = payload.get("affected_rows")
        return cls(
            kind=str(payload.get("kind", "command")),
            columns=columns,
            rows=rows,
            affected_rows=int(affected) if affected is not None else None,
            truncated=bool(payload.get("truncated", False)),
            tx_state=payload.get("tx_state"),
        )

    def as_dicts(self) -> list[dict[str, Any]]:
        names = [column.name for column in self.columns]
        return [dict(zip(names, row)) for row in self.rows]


def encode_param(value: Any) -> Any:
    """把 Python 值转换为协议允许的 SQL 标量。"""

    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, (datetime, date, dt_time)):
        return value.isoformat()
    raise ValidationError("unsupported SQL parameter type", {"type": type(value).__name__})


def _encode_params(params: Sequence[Any]) -> list[Any]:
    return [encode_param(param) for param in params]


class WkgDbClient:
    """面向 WKGDB v2 的服务账号会话客户端。

    同一时刻只保留一个服务会话；应用层通过 ``locked()`` / UnitOfWork 串行访问，
    避免多个用例共享同一显式事务。网络错误不自动重试写操作，尤其是 COMMIT。
    """

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        base = config.db_url.rstrip("/")
        if base.endswith("/api/v2"):
            base = base[: -len("/api/v2")]
        self._base_url = base
        self._lock = threading.RLock()
        self._session: DbSessionInfo | None = None
        self._in_transaction = False
        # 数据库是与后端直连的基础设施，不使用系统 HTTP 代理。
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    @property
    def in_transaction(self) -> bool:
        return self._in_transaction

    @property
    def session_id(self) -> str | None:
        return self._session.session_id if self._session else None

    @contextmanager
    def locked(self) -> Iterator[None]:
        with self._lock:
            yield

    @contextmanager
    def transaction(self) -> Iterator["WkgDbClient"]:
        with self._lock:
            self.begin()
            try:
                yield self
            except BaseException:
                try:
                    self.rollback()
                except AppError:
                    self.invalidate_session()
                raise
            else:
                self.commit()

    # ------------------------------------------------------------------ HTTP
    def _url(self, path: str) -> str:
        return f"{self._base_url}/api/v2{path}"

    def _http(
        self,
        method: str,
        path: str,
        payload: Mapping[str, Any] | None = None,
        retry_connection: bool = False,
    ) -> dict[str, Any] | None:
        data = None
        headers = {"Accept": "application/json"}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            self._url(path),
            data=data,
            headers=headers,
            method=method,
        )
        attempts = self._config.db_max_retries + 1 if retry_connection else 1
        last_error: Exception | None = None
        for attempt in range(attempts):
            try:
                with self._opener.open(
                    request, timeout=self._config.db_timeout_seconds
                ) as response:
                    raw = response.read()
                    if response.status == 204 or not raw:
                        return None
                    return json.loads(raw.decode("utf-8"))
            except urllib.error.HTTPError as error:
                body = error.read()
                parsed: dict[str, Any] = {}
                if body:
                    try:
                        parsed = json.loads(body.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        parsed = {}
                error_payload = parsed.get("error") if isinstance(parsed, dict) else None
                error_payload = error_payload if isinstance(error_payload, dict) else {}
                raise DbHttpError(
                    http_status=int(error.code),
                    code=str(error_payload.get("code", "HTTP_ERROR")),
                    sqlstate=error_payload.get("sqlstate"),
                    message=str(error_payload.get("message", "database request failed")),
                    tx_state=error_payload.get("tx_state"),
                    statement_index=error_payload.get("statement_index"),
                ) from None
            except (urllib.error.URLError, TimeoutError, OSError) as error:
                last_error = error
                if attempt + 1 < attempts:
                    time.sleep(0.2 * (2**attempt))
                    continue
                raise ServiceUnavailableError(
                    "database connection failed", {"reason": type(error).__name__}
                ) from None
        raise ServiceUnavailableError(
            "database connection failed",
            {"reason": type(last_error).__name__ if last_error else "unknown"},
        )

    def _call(self, method: str, path: str, payload: Mapping[str, Any] | None = None) -> Any:
        try:
            return self._http(method, path, payload)
        except DbHttpError as error:
            raise translate_db_error(error) from None

    # ----------------------------------------------------------------- health
    def health(self) -> DbHealth:
        payload = self._http("GET", "/health", retry_connection=True)
        if not isinstance(payload, dict):
            raise ServiceUnavailableError("database health response is invalid")
        if payload.get("status") != "ok" or payload.get("protocol_version") != 2:
            raise ServiceUnavailableError("database is not ready")
        capabilities = {
            str(key): bool(value)
            for key, value in (payload.get("capabilities") or {}).items()
        }
        if not capabilities.get("crash_recovery", False):
            raise ServiceUnavailableError("database lacks crash recovery capability")
        limits = {
            str(key): int(value)
            for key, value in (payload.get("limits") or {}).items()
            if isinstance(value, (int, float))
        }
        return DbHealth(
            status=str(payload.get("status")),
            protocol_version=int(payload.get("protocol_version")),
            recovery_status=payload.get("recovery_status"),
            limits=limits,
            capabilities=capabilities,
            raw=dict(payload),
        )

    # ---------------------------------------------------------------- session
    def login(self) -> DbSessionInfo:
        if not self._config.db_username or not self._config.db_password:
            raise ValidationError("database service credentials are not configured")
        payload = self._call(
            "POST",
            "/sessions",
            {
                "username": self._config.db_username,
                "password": self._config.db_password,
                "client_name": "academic_backend",
            },
        )
        if not isinstance(payload, dict):
            raise ServiceUnavailableError("database session response is invalid")
        session = DbSessionInfo(
            session_id=str(payload["session_id"]),
            current_user=str(payload.get("current_user", "")),
            roles=tuple(payload.get("roles") or ()),
            tx_state=str(payload.get("tx_state", "none")),
            protocol_version=int(payload.get("protocol_version", 0)),
        )
        self._session = session
        self._in_transaction = False
        return session

    def ensure_session(self) -> DbSessionInfo:
        if self._session is None:
            return self.login()
        return self._session

    def logout(self) -> None:
        session = self._session
        if session is None:
            return
        try:
            self._http("DELETE", f"/sessions/{quote(session.session_id)}")
        except DbHttpError as error:
            if error.code != "SESSION_NOT_FOUND":
                raise translate_db_error(error) from None
        finally:
            self._session = None
            self._in_transaction = False

    def invalidate_session(self) -> None:
        self._session = None
        self._in_transaction = False

    # -------------------------------------------------------------- execution
    def execute(
        self,
        sql: str,
        params: Sequence[Any] = (),
        max_rows: int | None = None,
    ) -> DbResult:
        payload = {
            "sql": sql,
            "params": _encode_params(params),
            "max_rows": self._config.db_default_max_rows if max_rows is None else int(max_rows),
        }
        return self._execute_with_session(payload)

    def script(self, sql: str, max_rows: int | None = None) -> dict[str, Any]:
        payload = {
            "sql": sql,
            "max_rows": self._config.db_default_max_rows if max_rows is None else int(max_rows),
        }
        return self._execute_with_session(payload, path_suffix="/script", raw=True)

    def _execute_with_session(
        self,
        payload: Mapping[str, Any],
        path_suffix: str = "/execute",
        raw: bool = False,
    ) -> Any:
        with self._lock:
            for attempt in range(2):
                session = self.ensure_session()
                try:
                    response = self._call(
                        "POST",
                        f"/sessions/{quote(session.session_id)}{path_suffix}",
                        payload,
                    )
                    return response if raw else DbResult.from_payload(response or {})
                except DbSessionExpiredError:
                    self.invalidate_session()
                    if self._in_transaction or attempt == 1:
                        raise
                    # 会话在请求前失效时，请求未被数据库执行，可安全重新登录后重试一次。
                    continue
            raise ServiceUnavailableError("database session expired")

    # ---------------------------------------------------------- transactions
    def begin(self, read_only: bool = False) -> None:
        with self._lock:
            if self._in_transaction:
                return
            self.execute("BEGIN")
            self._in_transaction = True
            if read_only:
                try:
                    # WKGDB v2 在显式事务内通过 SET TRANSACTION 声明只读。
                    self.execute("SET TRANSACTION READ ONLY")
                except AppError:
                    try:
                        self.rollback()
                    except AppError:
                        self.invalidate_session()
                    raise

    def commit(self) -> None:
        with self._lock:
            if not self._in_transaction:
                return
            try:
                self.execute("COMMIT")
            except AppError:
                # COMMIT 结果未知时不重试；使本地会话失效，由调用方/上层显式报错。
                self.invalidate_session()
                raise
            self._in_transaction = False

    def rollback(self) -> None:
        with self._lock:
            if not self._in_transaction:
                return
            try:
                self.execute("ROLLBACK")
            except AppError:
                self.invalidate_session()
                raise
            self._in_transaction = False

    def close(self) -> None:
        with self._lock:
            try:
                self.logout()
            except AppError:
                self.invalidate_session()
