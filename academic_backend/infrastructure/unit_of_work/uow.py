"""UnitOfWork：一次数据库事务会话。"""

from __future__ import annotations

from contextlib import ExitStack
from typing import Any, Sequence

from academic_backend.infrastructure.db_adapter.client import DbResult, WkgDbClient
from academic_backend.interfaces.errors import InternalError


class UnitOfWork:
    """绑定一次 WKGDB 会话事务的执行单元。

    写用例在应用服务层开启并提交/回滚；事务内所有 Repository/QueryService
    共享同一会话，禁止把多个 HTTP 请求拼成伪事务。
    """

    def __init__(self, db: WkgDbClient, read_only: bool = False) -> None:
        self._db = db
        self._read_only = read_only
        self._stack = ExitStack()
        self._entered = False
        self._finished = False

    def __enter__(self) -> "UnitOfWork":
        if self._entered:
            raise RuntimeError("UnitOfWork 不可重复进入")
        self._entered = True
        self._stack.enter_context(self._db.locked())
        self._db.begin(read_only=self._read_only)
        return self

    def __exit__(self, exc_type: Any, exc: Any, traceback: Any) -> bool:
        if self._finished:
            self._stack.close()
            return False
        self._finished = True
        try:
            if exc_type is None:
                self._db.commit()
            else:
                try:
                    self._db.rollback()
                except Exception:
                    self._db.invalidate_session()
                    raise InternalError("transaction rollback failed") from None
        finally:
            self._stack.close()
        return False

    def query(
        self,
        sql: str,
        params: Sequence[Any] = (),
        max_rows: int | None = None,
    ) -> list[dict[str, Any]]:
        return self._db.execute(sql, params, max_rows=max_rows).as_dicts()

    def query_one(
        self,
        sql: str,
        params: Sequence[Any] = (),
    ) -> dict[str, Any] | None:
        rows = self.query(sql, params=params, max_rows=1)
        return rows[0] if rows else None

    def scalar(
        self,
        sql: str,
        params: Sequence[Any] = (),
        default: Any = None,
    ) -> Any:
        row = self.query_one(sql, params=params)
        if not row:
            return default
        return next(iter(row.values()))

    def execute(
        self,
        sql: str,
        params: Sequence[Any] = (),
        max_rows: int | None = None,
    ) -> DbResult:
        return self._db.execute(sql, params, max_rows=max_rows)

    def script(self, sql: str, max_rows: int | None = None) -> dict[str, Any]:
        return self._db.script(sql, max_rows=max_rows)


class UnitOfWorkFactory:
    def __init__(self, db: WkgDbClient) -> None:
        self._db = db

    def write(self) -> UnitOfWork:
        return UnitOfWork(self._db, read_only=False)

    def read(self) -> UnitOfWork:
        return UnitOfWork(self._db, read_only=True)
