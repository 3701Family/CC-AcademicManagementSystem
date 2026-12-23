"""系统与运维 DTO。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.serialize import Dto


@dataclass(frozen=True)
class SystemHealthDTO(Dto):
    status: str
    database_status: str
    protocol_version: int
    recovery_status: str
    schema_ready: bool
    schema_version: int | None
    capabilities: dict[str, bool]
    limits: dict[str, int]


@dataclass(frozen=True)
class RecoveryStateDTO(Dto):
    recovery_status: str
    database_status: str
    schema_ready: bool
    schema_version: int | None


@dataclass(frozen=True)
class SystemConfigDTO(Dto):
    config_key: str
    config_value: str | None
    value_type: str
    description: str | None
    updated_by: int | None
    updated_at: datetime | None


@dataclass(frozen=True)
class SetConfigRequest(Dto):
    config_key: str
    config_value: str
    value_type: str = "string"
    description: str | None = None


@dataclass(frozen=True)
class RuleThresholdDTO(Dto):
    rule_key: str
    numeric_value: Decimal
    description: str | None
    updated_by: int | None
    updated_at: datetime | None


@dataclass(frozen=True)
class SetThresholdRequest(Dto):
    rule_key: str
    numeric_value: Decimal
    description: str | None = None


@dataclass(frozen=True)
class CleanupRequest(Dto):
    target: str
    retention_days: int
    dry_run: bool = True
    reason: str = ""


@dataclass(frozen=True)
class CleanupResultDTO(Dto):
    batch_id: int
    target_table: str
    dry_run: bool
    scanned_count: int
    deleted_count: int
    status: str
    reason: str | None
    audit_id: int | None


@dataclass(frozen=True)
class CleanupBatchDTO(Dto):
    batch_id: int
    target_table: str
    criteria_json: str | None
    dry_run: bool
    scanned_count: int
    deleted_count: int
    status: str
    reason: str | None
    executed_by: int | None
    executed_at: datetime | None


@dataclass(frozen=True)
class CleanupBatchQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)


@dataclass(frozen=True)
class BackupRequest(Dto):
    note: str = ""


@dataclass(frozen=True)
class BackupInfoDTO(Dto):
    backup_name: str
    backup_path: str
    checksum: str
    file_count: int
    total_bytes: int
    created_at: datetime | None
    actor: str | None
    note: str | None
    source_data_dir: str | None


@dataclass(frozen=True)
class RestoreRequest(Dto):
    backup_path: str
    confirm: bool = False


@dataclass(frozen=True)
class VerifyBackupRequest(Dto):
    backup_path: str


@dataclass(frozen=True)
class RestoreResultDTO(Dto):
    backup_path: str
    restored_to: str
    previous_data_dir: str | None
    file_count: int
    total_bytes: int


@dataclass(frozen=True)
class BackupVerificationDTO(Dto):
    backup_name: str
    backup_path: str
    verified: bool
    file_count: int
    total_bytes: int
    errors: tuple[str, ...]


@dataclass(frozen=True)
class ExportTaskDTO(Dto):
    task_id: int
    task_type: str
    params_json: str | None
    status: str
    file_path: str | None
    requested_by: int | None
    created_at: datetime | None
    completed_at: datetime | None
    error_message: str | None


@dataclass(frozen=True)
class ExportTaskQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    status: str | None = None
