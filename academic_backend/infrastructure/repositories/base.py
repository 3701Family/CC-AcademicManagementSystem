"""Repository 基类。"""

from __future__ import annotations

from typing import Any, Sequence

from academic_backend.infrastructure.db_adapter.client import DbResult
from academic_backend.infrastructure.unit_of_work import UnitOfWork


class BaseRepository:
    """Repository 只负责取/存记录，不承载业务规则。"""

    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def _query(self, sql: str, params: Sequence[Any] = (), max_rows: int | None = None) -> list[dict[str, Any]]:
        return self._uow.query(sql, params=params, max_rows=max_rows)

    def _query_one(self, sql: str, params: Sequence[Any] = ()) -> dict[str, Any] | None:
        return self._uow.query_one(sql, params=params)

    def _execute(self, sql: str, params: Sequence[Any] = ()) -> DbResult:
        return self._uow.execute(sql, params=params)

    def _scalar(self, sql: str, params: Sequence[Any] = (), default: Any = None) -> Any:
        return self._uow.scalar(sql, params=params, default=default)
