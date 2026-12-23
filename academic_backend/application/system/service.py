"""系统与运维应用服务。"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from academic_backend.application.auth.service import AuthService
from academic_backend.application.reporting.thresholds import RuleThresholdProvider
from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.backup import BackupService
from academic_backend.infrastructure.db_adapter.client import DbHealth, WkgDbClient
from academic_backend.infrastructure.db_adapter.schema import SCHEMA_VERSION
from academic_backend.infrastructure.db_adapter.schema_manager import SchemaManager
from academic_backend.infrastructure.query_services.system_queries import SystemQueryService
from academic_backend.infrastructure.repositories.system import SystemRepository
from academic_backend.infrastructure.retention import RetentionService
from academic_backend.infrastructure.security.rbac import (
    AuthPrincipal,
    Authorizer,
    PermissionCode,
)
from academic_backend.infrastructure.security.session import AuthSessionStore
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.dto.common import OperationResult, PageRequest, PageResult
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
from academic_backend.interfaces.errors import (
    AuthenticationError,
    PermissionDeniedError,
    ServiceUnavailableError,
    ValidationError,
)


class SystemService:
    def __init__(
        self,
        *,
        uow_factory: UnitOfWorkFactory,
        auth_service: AuthService,
        audit_service: AuditService,
        config: AppConfig,
        session_store: AuthSessionStore,
        threshold_provider: RuleThresholdProvider,
        backup_service: BackupService,
        db: WkgDbClient,
    ) -> None:
        self._uow = uow_factory
        self._auth = auth_service
        self._audit = audit_service
        self._config = config
        self._sessions = session_store
        self._thresholds = threshold_provider
        self._backups = backup_service
        self._db = db
        self._retention = RetentionService(audit_service)

    def _online(self, token: str, permission: str) -> AuthPrincipal:
        principal = self._auth.authenticate(token)
        Authorizer.require(principal, permission)
        return principal

    def _offline_admin(self, token: str):
        session = self._sessions.get(token)
        if "admin" not in session.roles:
            raise PermissionDeniedError("需要管理员会话执行离线备份操作")
        return session

    def _page(self, page: PageRequest) -> PageRequest:
        if page.page_size > self._config.max_page_size:
            raise ValidationError(f"page_size 不能超过 {self._config.max_page_size}")
        return page

    def _snapshot(self) -> tuple[DbHealth, bool]:
        health = self._db.health()
        schema = SchemaManager(self._db)
        schema_ready = schema.is_initialized()
        if schema_ready:
            try:
                schema.verify()
            except ServiceUnavailableError:
                schema_ready = False
        return health, schema_ready

    # ---------------------------------------------------------------- health
    def health(self, token: str) -> SystemHealthDTO:
        self._online(token, PermissionCode.HEALTH_VIEW)
        health, schema_ready = self._snapshot()
        return SystemHealthDTO(
            status="ok" if schema_ready else "degraded",
            database_status=health.status,
            protocol_version=health.protocol_version,
            recovery_status=str(health.recovery_status),
            schema_ready=schema_ready,
            schema_version=SCHEMA_VERSION if schema_ready else None,
            capabilities=dict(health.capabilities),
            limits=dict(health.limits),
        )

    def recovery_state(self, token: str) -> RecoveryStateDTO:
        self._online(token, PermissionCode.HEALTH_VIEW)
        health, schema_ready = self._snapshot()
        return RecoveryStateDTO(
            recovery_status=str(health.recovery_status),
            database_status=health.status,
            schema_ready=schema_ready,
            schema_version=SCHEMA_VERSION if schema_ready else None,
        )

    # ---------------------------------------------------------------- config
    def list_configs(self, token: str) -> list[SystemConfigDTO]:
        self._online(token, PermissionCode.CONFIG_MANAGE)
        with self._uow.read() as uow:
            return SystemQueryService(uow).list_configs()

    def set_config(self, token: str, request: SetConfigRequest) -> OperationResult:
        principal = self._online(token, PermissionCode.CONFIG_MANAGE)
        key = request.config_key.strip()
        if not key:
            raise ValidationError("配置键不能为空")
        value_type = request.value_type.strip().lower()
        if value_type not in {"string", "int", "decimal", "bool"}:
            raise ValidationError("value_type 只支持 string/int/decimal/bool")
        self._validate_config_value(request.config_value, value_type)
        with self._uow.write() as uow:
            repo = SystemRepository(uow)
            repo.set_config(
                key,
                request.config_value,
                value_type,
                request.description,
                principal.account_id,
            )
            audit_id = self._audit.record(
                uow,
                action="system.config.set",
                actor=principal,
                target_type="system_config",
                target_id=key,
                detail={"value_type": value_type},
            )
        return OperationResult(
            operation="system.config.set",
            resource_type="system_config",
            resource_id=key,
            status="updated",
            audit_id=audit_id,
            data={"value_type": value_type},
        )

    @staticmethod
    def _validate_config_value(value: str, value_type: str) -> None:
        if value_type == "int":
            try:
                int(value)
            except ValueError:
                raise ValidationError("配置值必须是整数") from None
        elif value_type == "decimal":
            try:
                parsed = Decimal(value)
            except InvalidOperation:
                raise ValidationError("配置值必须是十进制数") from None
            if not parsed.is_finite():
                raise ValidationError("配置值必须是有限值")
        elif value_type == "bool":
            if value.strip().lower() not in {"true", "false", "1", "0", "yes", "no", "on", "off"}:
                raise ValidationError("配置值必须是布尔值")

    # ------------------------------------------------------------ thresholds
    def list_thresholds(self, token: str) -> list[RuleThresholdDTO]:
        self._online(token, PermissionCode.CONFIG_MANAGE)
        with self._uow.read() as uow:
            return SystemQueryService(uow).list_thresholds()

    def set_threshold(self, token: str, request: SetThresholdRequest) -> OperationResult:
        principal = self._online(token, PermissionCode.CONFIG_MANAGE)
        key = request.rule_key.strip()
        if not key:
            raise ValidationError("规则键不能为空")
        try:
            value = (
                request.numeric_value
                if isinstance(request.numeric_value, Decimal)
                else Decimal(str(request.numeric_value))
            )
        except (InvalidOperation, ValueError):
            raise ValidationError("阈值必须是十进制数") from None
        if not value.is_finite() or value < 0:
            raise ValidationError("阈值必须是非负有限值")
        with self._uow.write() as uow:
            repo = SystemRepository(uow)
            repo.set_threshold(
                key, value, request.description, principal.account_id
            )
            audit_id = self._audit.record(
                uow,
                action="system.threshold.set",
                actor=principal,
                target_type="rule_threshold",
                target_id=key,
                detail={"value": value},
            )
        self._thresholds.invalidate()
        return OperationResult(
            operation="system.threshold.set",
            resource_type="rule_threshold",
            resource_id=key,
            status="updated",
            audit_id=audit_id,
            data={"value": value},
        )

    # ---------------------------------------------------------------- cleanup
    def run_cleanup(self, token: str, request: CleanupRequest) -> CleanupResultDTO:
        principal = self._online(token, PermissionCode.CLEANUP_MANAGE)
        with self._uow.write() as uow:
            return self._retention.execute(uow, request, principal)

    def list_cleanup_batches(
        self, token: str, request: CleanupBatchQueryRequest
    ) -> PageResult[CleanupBatchDTO]:
        self._online(token, PermissionCode.CLEANUP_MANAGE)
        self._page(request.page)
        with self._uow.read() as uow:
            return SystemQueryService(uow).list_cleanup_batches(request)

    # ---------------------------------------------------------------- exports
    def list_export_tasks(
        self, token: str, request: ExportTaskQueryRequest
    ) -> PageResult[ExportTaskDTO]:
        self._online(token, PermissionCode.EXPORT_MANAGE)
        self._page(request.page)
        with self._uow.read() as uow:
            return SystemQueryService(uow).list_export_tasks(request)

    # ----------------------------------------------------------------- backup
    def trigger_backup(self, token: str, request: BackupRequest) -> BackupInfoDTO:
        session = self._offline_admin(token)
        return self._backups.create_cold_backup(request.note or None, session.username)

    def list_backups(self, token: str) -> list[BackupInfoDTO]:
        self._offline_admin(token)
        return self._backups.list_backups()

    def verify_backup(self, token: str, request: VerifyBackupRequest) -> BackupVerificationDTO:
        self._offline_admin(token)
        return self._backups.verify_backup(request.backup_path)

    def restore_backup(self, token: str, request: RestoreRequest) -> RestoreResultDTO:
        session = self._offline_admin(token)
        return self._backups.restore_cold_backup(
            request.backup_path, session.username, request.confirm
        )
