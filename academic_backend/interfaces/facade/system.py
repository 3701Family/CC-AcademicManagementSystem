"""系统门面。"""

from __future__ import annotations

from academic_backend.application.system.service import SystemService
from academic_backend.interfaces.dto.ai_settings import (
    AiConnectionTestDTO,
    AiServiceConfigDTO,
    SetAiServiceConfigRequest,
)
from academic_backend.interfaces.dto.common import OperationResult, PageResult
from academic_backend.interfaces.dto.system import (
    BackupInfoDTO,
    BackupRequest,
    BackupVerificationDTO,
    CleanupBatchDTO,
    CleanupBatchQueryRequest,
    CleanupRequest,
    CleanupResultDTO,
    ExportTaskDTO,
    ExportTaskQueryRequest,
    RecoveryStateDTO,
    RestoreRequest,
    RestoreResultDTO,
    RuleThresholdDTO,
    SetConfigRequest,
    SetThresholdRequest,
    SystemConfigDTO,
    SystemHealthDTO,
    VerifyBackupRequest,
)


class SystemFacade:
    def __init__(self, service: SystemService) -> None:
        self._service = service

    def health(self, token: str) -> SystemHealthDTO:
        return self._service.health(token)

    def recovery_state(self, token: str) -> RecoveryStateDTO:
        return self._service.recovery_state(token)

    def list_configs(self, token: str) -> list[SystemConfigDTO]:
        return self._service.list_configs(token)

    def set_config(self, token: str, request: SetConfigRequest) -> OperationResult:
        return self._service.set_config(token, request)

    def get_ai_config(self, token: str) -> AiServiceConfigDTO:
        return self._service.get_ai_config(token)

    def set_ai_config(
        self, token: str, request: SetAiServiceConfigRequest
    ) -> OperationResult:
        return self._service.set_ai_config(token, request)

    def test_ai_config(self, token: str) -> AiConnectionTestDTO:
        return self._service.test_ai_config(token)

    def list_thresholds(self, token: str) -> list[RuleThresholdDTO]:
        return self._service.list_thresholds(token)

    def set_threshold(self, token: str, request: SetThresholdRequest) -> OperationResult:
        return self._service.set_threshold(token, request)

    def run_cleanup(self, token: str, request: CleanupRequest) -> CleanupResultDTO:
        return self._service.run_cleanup(token, request)

    def list_cleanup_batches(
        self, token: str, request: CleanupBatchQueryRequest
    ) -> PageResult[CleanupBatchDTO]:
        return self._service.list_cleanup_batches(token, request)

    def list_export_tasks(
        self, token: str, request: ExportTaskQueryRequest
    ) -> PageResult[ExportTaskDTO]:
        return self._service.list_export_tasks(token, request)

    def trigger_backup(self, token: str, request: BackupRequest) -> BackupInfoDTO:
        return self._service.trigger_backup(token, request)

    def list_backups(self, token: str) -> list[BackupInfoDTO]:
        return self._service.list_backups(token)

    def verify_backup(
        self, token: str, request: VerifyBackupRequest
    ) -> BackupVerificationDTO:
        return self._service.verify_backup(token, request)

    def restore_backup(self, token: str, request: RestoreRequest) -> RestoreResultDTO:
        return self._service.restore_backup(token, request)
