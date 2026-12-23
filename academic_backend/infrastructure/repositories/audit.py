"""审计日志 Repository。"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from academic_backend.domain.identity.entities import AuditLog
from academic_backend.infrastructure.repositories.base import BaseRepository
from academic_backend.infrastructure.repositories.mapping import to_datetime
from academic_backend.interfaces.dto.common import PageRequest


class AuditRepository(BaseRepository):
    def insert(
        self,
        *,
        actor_account_id: int | None,
        actor_username: str,
        action: str,
        target_type: str | None,
        target_id: str | None,
        detail: str | None,
        result: str,
        ip_address: str | None,
        client_name: str | None,
        correlation_id: str | None,
    ) -> int:
        audit_id = self._uow.scalar(
            "INSERT INTO audit_log "
            "(actor_account_id, actor_username, action, target_type, target_id, detail, "
            "result, ip_address, client_name, correlation_id) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10) RETURNING audit_id",
            (
                actor_account_id,
                actor_username,
                action,
                target_type,
                target_id,
                detail,
                result,
                ip_address,
                client_name,
                correlation_id,
            ),
        )
        return int(audit_id)

    def list(
        self,
        page: PageRequest,
        *,
        actor_username: str | None = None,
        action: str | None = None,
        target_type: str | None = None,
        result: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> tuple[list[AuditLog], int]:
        conditions: list[str] = []
        params: list[Any] = []
        if actor_username:
            params.append(actor_username)
            conditions.append(f"actor_username = ${len(params)}")
        if action:
            params.append(action)
            conditions.append(f"action = ${len(params)}")
        if target_type:
            params.append(target_type)
            conditions.append(f"target_type = ${len(params)}")
        if result:
            params.append(result)
            conditions.append(f"result = ${len(params)}")
        if date_from:
            params.append(date_from)
            conditions.append(f"created_at >= ${len(params)}")
        if date_to:
            params.append(date_to + timedelta(days=1))
            conditions.append(f"created_at < ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(self._scalar(f"SELECT COUNT(*) FROM audit_log{where}", tuple(params), 0))
        rows = self._query(
            f"SELECT * FROM audit_log{where} ORDER BY audit_id DESC "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return [self._audit(row) for row in rows], total

    @staticmethod
    def _audit(row: dict[str, Any]) -> AuditLog:
        return AuditLog(
            audit_id=int(row["audit_id"]),
            actor_account_id=(
                int(row["actor_account_id"])
                if row.get("actor_account_id") is not None
                else None
            ),
            actor_username=str(row["actor_username"]),
            action=str(row["action"]),
            target_type=row.get("target_type"),
            target_id=row.get("target_id"),
            detail=row.get("detail"),
            result=str(row["result"]),
            ip_address=row.get("ip_address"),
            client_name=row.get("client_name"),
            correlation_id=row.get("correlation_id"),
            created_at=to_datetime(row.get("created_at")),
        )
