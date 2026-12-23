"""系统与运维只读查询服务。"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from academic_backend.infrastructure.query_services.base import BaseQueryService
from academic_backend.infrastructure.repositories.mapping import to_datetime
from academic_backend.infrastructure.repositories.system import SystemRepository
from academic_backend.interfaces.dto.common import PageResult
from academic_backend.interfaces.dto.system import (
    CleanupBatchDTO,
    CleanupBatchQueryRequest,
    ExportTaskDTO,
    ExportTaskQueryRequest,
    RuleThresholdDTO,
    SystemConfigDTO,
)


class SystemQueryService(BaseQueryService):
    def list_configs(self) -> list[SystemConfigDTO]:
        rows = SystemRepository(self._uow).list_configs()
        return [
            SystemConfigDTO(
                config_key=str(row["config_key"]),
                config_value=row.get("config_value"),
                value_type=str(row["value_type"]),
                description=row.get("description"),
                updated_by=(
                    int(row["updated_by"]) if row.get("updated_by") is not None else None
                ),
                updated_at=to_datetime(row.get("updated_at")),
            )
            for row in rows
        ]

    def list_thresholds(self) -> list[RuleThresholdDTO]:
        rows = SystemRepository(self._uow).list_thresholds()
        return [
            RuleThresholdDTO(
                rule_key=str(row["rule_key"]),
                numeric_value=Decimal(str(row["numeric_value"])),
                description=row.get("description"),
                updated_by=(
                    int(row["updated_by"]) if row.get("updated_by") is not None else None
                ),
                updated_at=to_datetime(row.get("updated_at")),
            )
            for row in rows
        ]

    def list_cleanup_batches(
        self, request: CleanupBatchQueryRequest
    ) -> PageResult[CleanupBatchDTO]:
        rows, total = SystemRepository(self._uow).list_cleanup_batches(request.page)
        return PageResult.of([self._cleanup_batch(row) for row in rows], total, request.page)

    @staticmethod
    def _cleanup_batch(row: dict[str, Any]) -> CleanupBatchDTO:
        return CleanupBatchDTO(
            batch_id=int(row["batch_id"]),
            target_table=str(row["target_table"]),
            criteria_json=row.get("criteria_json"),
            dry_run=bool(row.get("dry_run")),
            scanned_count=int(row["scanned_count"]),
            deleted_count=int(row["deleted_count"]),
            status=str(row["status"]),
            reason=row.get("reason"),
            executed_by=(
                int(row["executed_by"]) if row.get("executed_by") is not None else None
            ),
            executed_at=to_datetime(row.get("executed_at")),
        )

    def list_export_tasks(
        self, request: ExportTaskQueryRequest
    ) -> PageResult[ExportTaskDTO]:
        rows, total = SystemRepository(self._uow).list_export_tasks(
            request.page, request.status
        )
        return PageResult.of(
            [
                ExportTaskDTO(
                    task_id=int(row["task_id"]),
                    task_type=str(row["task_type"]),
                    params_json=row.get("params_json"),
                    status=str(row["status"]),
                    file_path=row.get("file_path"),
                    requested_by=(
                        int(row["requested_by"])
                        if row.get("requested_by") is not None
                        else None
                    ),
                    created_at=to_datetime(row.get("created_at")),
                    completed_at=to_datetime(row.get("completed_at")),
                    error_message=row.get("error_message"),
                )
                for row in rows
            ],
            total,
            request.page,
        )
