"""受控清理：白名单、留存期、引用门与批次审计。"""

from __future__ import annotations

import json
from datetime import datetime, timedelta

from academic_backend.config.dictionaries import CLEANUP_TARGETS, CLEANUP_WHITELIST
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.security.rbac import AuthPrincipal
from academic_backend.infrastructure.unit_of_work import UnitOfWork
from academic_backend.interfaces.dto.system import CleanupRequest, CleanupResultDTO
from academic_backend.interfaces.errors import BusinessRuleError, ValidationError

_CONDITIONS = {
    "idempotency_record": "created_at < $1",
    "export_task": "created_at < $1 AND status IN ('completed', 'failed', 'cancelled')",
    "registration_request": "submitted_at < $1 AND status IN ('pending', 'rejected')",
    "role_request": "submitted_at < $1 AND status IN ('pending', 'rejected')",
}


class RetentionService:
    def __init__(self, audit_service: AuditService) -> None:
        self._audit = audit_service

    def execute(
        self, uow: UnitOfWork, request: CleanupRequest, actor: AuthPrincipal
    ) -> CleanupResultDTO:
        target = request.target.strip()
        if target not in CLEANUP_WHITELIST:
            raise BusinessRuleError("该数据表不在清理白名单内")
        if target not in CLEANUP_TARGETS or _CONDITIONS.get(target) is None:
            raise BusinessRuleError("该数据表没有清理规则")
        if request.retention_days < 1 or request.retention_days > 3650:
            raise ValidationError("retention_days 必须在 1-3650 之间")
        reason = request.reason.strip()
        if not request.dry_run and not reason:
            raise ValidationError("实际清理必须填写原因")
        cutoff = datetime.now() - timedelta(days=request.retention_days)
        condition = _CONDITIONS[target]
        # 引用门：白名单表均为过程/临时数据，结构上无被其它业务表引用；
        # 申请类只允许处理 pending/rejected，已批准申请保留。
        scanned_count = int(
            uow.scalar(f"SELECT COUNT(*) FROM {target} WHERE {condition}", (cutoff,), 0)
        )
        deleted_count = 0
        status = "completed"
        if not request.dry_run:
            result = uow.execute(f"DELETE FROM {target} WHERE {condition}", (cutoff,))
            deleted_count = int(result.affected_rows or 0)
            status = "completed"
        criteria = json.dumps(
            {
                "retention_days": request.retention_days,
                "cutoff": cutoff.isoformat(),
                "condition": condition,
                "whitelist": True,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
        batch_id = int(
            uow.scalar(
                "INSERT INTO cleanup_batch (target_table, criteria_json, dry_run, "
                "scanned_count, deleted_count, status, reason, executed_by) "
                "VALUES ($1, $2, $3, $4, $5, $6, $7, $8) RETURNING batch_id",
                (
                    target,
                    criteria,
                    request.dry_run,
                    scanned_count,
                    deleted_count,
                    status,
                    reason or None,
                    actor.account_id,
                ),
            )
        )
        audit_id = self._audit.record(
            uow,
            action="system.cleanup.execute",
            actor=actor,
            target_type="cleanup_batch",
            target_id=batch_id,
            detail={
                "target": target,
                "retention_days": request.retention_days,
                "dry_run": request.dry_run,
                "scanned_count": scanned_count,
                "deleted_count": deleted_count,
                "reason": reason,
            },
        )
        return CleanupResultDTO(
            batch_id=batch_id,
            target_table=target,
            dry_run=request.dry_run,
            scanned_count=scanned_count,
            deleted_count=deleted_count,
            status=status,
            reason=reason or None,
            audit_id=audit_id,
        )
