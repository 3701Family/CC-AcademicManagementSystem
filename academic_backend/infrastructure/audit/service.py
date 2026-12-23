"""审计记录服务。"""

from __future__ import annotations

import json
from typing import Any

from academic_backend.infrastructure.repositories.audit import AuditRepository
from academic_backend.infrastructure.security.rbac import AuthPrincipal
from academic_backend.infrastructure.unit_of_work import UnitOfWork
from academic_backend.interfaces.dto.serialize import to_primitive

_SENSITIVE_FRAGMENTS = ("password", "passwd", "secret", "token", "hash", "key")


def _sanitize(value: Any) -> Any:
    primitive = to_primitive(value)
    if isinstance(primitive, dict):
        cleaned: dict[str, Any] = {}
        for key, item in primitive.items():
            if any(fragment in str(key).lower() for fragment in _SENSITIVE_FRAGMENTS):
                cleaned[key] = "[REDACTED]"
            else:
                cleaned[key] = _sanitize(item)
        return cleaned
    if isinstance(primitive, list):
        return [_sanitize(item) for item in primitive]
    return primitive


class AuditService:
    """写用例在同一事务中记录审计，失败时与业务修改一起回滚。"""

    def record(
        self,
        uow: UnitOfWork,
        *,
        action: str,
        result: str = "success",
        actor: AuthPrincipal | None = None,
        actor_username: str | None = None,
        target_type: str | None = None,
        target_id: str | int | None = None,
        detail: Any = None,
        ip_address: str | None = None,
        client_name: str | None = None,
        correlation_id: str | None = None,
    ) -> int:
        username = actor_username or (actor.username if actor else "system")
        detail_json = None
        if detail is not None:
            detail_json = json.dumps(_sanitize(detail), ensure_ascii=False, sort_keys=True)
        repository = AuditRepository(uow)
        return repository.insert(
            actor_account_id=actor.account_id if actor else None,
            actor_username=username,
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id is not None else None,
            detail=detail_json,
            result=result,
            ip_address=ip_address,
            client_name=client_name,
            correlation_id=correlation_id,
        )
