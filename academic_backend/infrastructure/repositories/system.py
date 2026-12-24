"""系统配置与运维 Repository。"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from academic_backend.infrastructure.repositories.base import BaseRepository
from academic_backend.interfaces.dto.common import PageRequest


class SystemRepository(BaseRepository):
    # ----------------------------------------------------------------- config
    def get_ai_config(self) -> dict[str, Any] | None:
        return self._query_one(
            "SELECT * FROM ai_service_config WHERE config_id = 1"
        )

    def save_ai_config(
        self,
        *,
        enabled: bool,
        base_url: str,
        api_key: str | None,
        model: str,
        timeout_seconds: Decimal,
        max_output_tokens: int,
        temperature: Decimal,
        updated_by: int,
    ) -> None:
        existing = self.get_ai_config()
        if existing is None:
            self._execute(
                "INSERT INTO ai_service_config "
                "(config_id, enabled, base_url, api_key, model, timeout_seconds, "
                " max_output_tokens, temperature, updated_by) "
                "VALUES (1, $1, $2, $3, $4, $5, $6, $7, $8)",
                (
                    enabled,
                    base_url,
                    api_key,
                    model,
                    timeout_seconds,
                    max_output_tokens,
                    temperature,
                    updated_by,
                ),
            )
            return
        self._execute(
            "UPDATE ai_service_config SET enabled = $1, base_url = $2, "
            "api_key = $3, model = $4, timeout_seconds = $5, "
            "max_output_tokens = $6, temperature = $7, updated_by = $8, "
            "updated_at = CURRENT_TIMESTAMP WHERE config_id = 1",
            (
                enabled,
                base_url,
                api_key,
                model,
                timeout_seconds,
                max_output_tokens,
                temperature,
                updated_by,
            ),
        )

    def get_config(self, config_key: str) -> dict[str, Any] | None:
        return self._query_one(
            "SELECT * FROM system_config WHERE config_key = $1", (config_key,)
        )

    def list_configs(self) -> list[dict[str, Any]]:
        return self._query("SELECT * FROM system_config ORDER BY config_key")

    def set_config(
        self,
        config_key: str,
        config_value: str,
        value_type: str,
        description: str | None,
        updated_by: int,
    ) -> int:
        existing = self.get_config(config_key)
        if existing is None:
            return int(
                self._uow.scalar(
                    "INSERT INTO system_config "
                    "(config_key, config_value, value_type, description, updated_by) "
                    "VALUES ($1, $2, $3, $4, $5) RETURNING config_id",
                    (config_key, config_value, value_type, description, updated_by),
                )
            )
        self._execute(
            "UPDATE system_config SET config_value = $1, value_type = $2, "
            "description = $3, updated_by = $4, updated_at = CURRENT_TIMESTAMP "
            "WHERE config_id = $5",
            (config_value, value_type, description, updated_by, existing["config_id"]),
        )
        return int(existing["config_id"])

    # -------------------------------------------------------------- threshold
    def get_threshold(self, rule_key: str) -> dict[str, Any] | None:
        return self._query_one(
            "SELECT * FROM rule_threshold WHERE rule_key = $1", (rule_key,)
        )

    def list_thresholds(self) -> list[dict[str, Any]]:
        return self._query("SELECT * FROM rule_threshold ORDER BY rule_key")

    def set_threshold(
        self,
        rule_key: str,
        numeric_value: Decimal,
        description: str | None,
        updated_by: int,
    ) -> int:
        existing = self.get_threshold(rule_key)
        if existing is None:
            return int(
                self._uow.scalar(
                    "INSERT INTO rule_threshold (rule_key, numeric_value, description, updated_by) "
                    "VALUES ($1, $2, $3, $4) RETURNING threshold_id",
                    (rule_key, numeric_value, description, updated_by),
                )
            )
        self._execute(
            "UPDATE rule_threshold SET numeric_value = $1, description = $2, "
            "updated_by = $3, updated_at = CURRENT_TIMESTAMP WHERE threshold_id = $4",
            (numeric_value, description, updated_by, existing["threshold_id"]),
        )
        return int(existing["threshold_id"])

    # ----------------------------------------------------------- cleanup batch
    def insert_cleanup_batch(
        self,
        *,
        target_table: str,
        criteria_json: str,
        dry_run: bool,
        scanned_count: int,
        deleted_count: int,
        status: str,
        reason: str | None,
        executed_by: int | None,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO cleanup_batch (target_table, criteria_json, dry_run, "
                "scanned_count, deleted_count, status, reason, executed_by) "
                "VALUES ($1, $2, $3, $4, $5, $6, $7, $8) RETURNING batch_id",
                (
                    target_table,
                    criteria_json,
                    dry_run,
                    scanned_count,
                    deleted_count,
                    status,
                    reason,
                    executed_by,
                ),
            )
        )

    def list_cleanup_batches(
        self, page: PageRequest
    ) -> tuple[list[dict[str, Any]], int]:
        total = int(self._scalar("SELECT COUNT(*) FROM cleanup_batch", (), 0))
        rows = self._query(
            "SELECT * FROM cleanup_batch ORDER BY batch_id DESC "
            f"LIMIT {page.limit} OFFSET {page.offset}"
        )
        return rows, total

    # ------------------------------------------------------------- export task
    def insert_export_task(
        self,
        task_type: str,
        params_json: str | None,
        requested_by: int | None,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO export_task (task_type, params_json, requested_by) "
                "VALUES ($1, $2, $3) RETURNING task_id",
                (task_type, params_json, requested_by),
            )
        )

    def complete_export_task(
        self, task_id: int, status: str, file_path: str | None, error_message: str | None
    ) -> None:
        self._execute(
            "UPDATE export_task SET status = $1, file_path = $2, error_message = $3, "
            "completed_at = CURRENT_TIMESTAMP WHERE task_id = $4",
            (status, file_path, error_message, task_id),
        )

    def list_export_tasks(
        self, page: PageRequest, status: str | None = None
    ) -> tuple[list[dict[str, Any]], int]:
        where = " WHERE status = $1" if status else ""
        params: tuple[Any, ...] = (status,) if status else ()
        total = int(self._scalar(f"SELECT COUNT(*) FROM export_task{where}", params, 0))
        rows = self._query(
            f"SELECT * FROM export_task{where} ORDER BY task_id DESC "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            params,
        )
        return rows, total
