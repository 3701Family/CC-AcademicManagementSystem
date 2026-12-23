from __future__ import annotations

import os
import secrets
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from academic_backend.app import create_backend
from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.db_adapter import WkgDbClient
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.identity import (
    AuditQueryRequest,
    CreateAccountRequest,
    CreatePersonRequest,
    LoginRequest,
)
from academic_backend.interfaces.dto.system import (
    BackupRequest,
    CleanupBatchQueryRequest,
    CleanupRequest,
    ExportTaskQueryRequest,
    SetConfigRequest,
    SetThresholdRequest,
)
from academic_backend.interfaces.errors import (
    BusinessRuleError,
    PermissionDeniedError,
    ValidationError,
)

RUN_INTEGRATION = os.environ.get("ACADEMIC_RUN_INTEGRATION") == "1"


@unittest.skipUnless(RUN_INTEGRATION, "设置 ACADEMIC_RUN_INTEGRATION=1 后运行 WKGDB 集成测试")
class SystemIntegrationTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.config = AppConfig.from_env()
        cls.config.validate()
        cls.backend = create_backend(cls.config)
        cls.backend.initialize_database(
            admin_username="it_admin", admin_password="ItAdmin123!"
        )
        cls.admin = cls.backend.auth.login(
            LoginRequest(username="it_admin", password="ItAdmin123!")
        )
        cls.token = cls.admin.session_token
        cls.suffix = secrets.token_hex(4)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.backend.close()

    def test_health_and_recovery_state(self) -> None:
        health = self.backend.system.health(self.token)
        self.assertEqual(health.status, "ok")
        self.assertTrue(health.schema_ready)
        self.assertEqual(health.protocol_version, 2)
        self.assertTrue(health.capabilities.get("crash_recovery"))
        state = self.backend.system.recovery_state(self.token)
        self.assertIn(state.recovery_status, {"clean", "recovered"})
        self.assertTrue(state.schema_ready)

    def test_config_and_threshold_management(self) -> None:
        configs = self.backend.system.list_configs(self.token)
        self.assertIn("academic.allow_self_registration", {item.config_key for item in configs})
        key = f"academic.test.{self.suffix}"
        self.backend.system.set_config(
            self.token,
            SetConfigRequest(
                config_key=key,
                config_value="1",
                value_type="bool",
                description="integration flag",
            ),
        )
        updated = self.backend.system.list_configs(self.token)
        item = next(entry for entry in updated if entry.config_key == key)
        self.assertEqual(item.config_value, "1")
        self.assertEqual(item.value_type, "bool")
        with self.assertRaises(ValidationError):
            self.backend.system.set_config(
                self.token,
                SetConfigRequest(config_key=key, config_value="not-int", value_type="int"),
            )

        thresholds = self.backend.system.list_thresholds(self.token)
        self.assertIn("pass_score", {entry.rule_key for entry in thresholds})
        threshold_key = f"test.threshold.{self.suffix}"
        self.backend.system.set_threshold(
            self.token,
            SetThresholdRequest(
                rule_key=threshold_key,
                numeric_value=Decimal("42.5"),
                description="integration threshold",
            ),
        )
        thresholds = self.backend.system.list_thresholds(self.token)
        entry = next(entry for entry in thresholds if entry.rule_key == threshold_key)
        self.assertEqual(entry.numeric_value, Decimal("42.5000"))

    def test_cleanup_dry_run_and_real_cleanup(self) -> None:
        db = WkgDbClient(self.config)
        idempotency_key = f"cleanup-{self.suffix}"
        try:
            with UnitOfWorkFactory(db).write() as uow:
                uow.execute(
                    "INSERT INTO idempotency_record "
                    "(idempotency_key, operation, request_hash, result_json, created_at) "
                    "VALUES ($1, $2, $3, $4, $5)",
                    (
                        idempotency_key,
                        "test.operation",
                        "hash",
                        "{}",
                        datetime.now() - timedelta(days=10),
                    ),
                )
            dry_run = self.backend.system.run_cleanup(
                self.token,
                CleanupRequest(
                    target="idempotency_record",
                    retention_days=1,
                    dry_run=True,
                ),
            )
            self.assertGreaterEqual(dry_run.scanned_count, 1)
            self.assertEqual(dry_run.deleted_count, 0)
            with UnitOfWorkFactory(db).read() as uow:
                self.assertIsNotNone(
                    uow.query_one(
                        "SELECT idempotency_key FROM idempotency_record "
                        "WHERE idempotency_key = $1",
                        (idempotency_key,),
                    )
                )
            cleanup = self.backend.system.run_cleanup(
                self.token,
                CleanupRequest(
                    target="idempotency_record",
                    retention_days=1,
                    dry_run=False,
                    reason="过期幂等记录",
                ),
            )
            self.assertGreaterEqual(cleanup.deleted_count, 1)
            with UnitOfWorkFactory(db).read() as uow:
                self.assertIsNone(
                    uow.query_one(
                        "SELECT idempotency_key FROM idempotency_record "
                        "WHERE idempotency_key = $1",
                        (idempotency_key,),
                    )
                )
            batches = self.backend.system.list_cleanup_batches(
                self.token,
                CleanupBatchQueryRequest(page=PageRequest(1, 50)),
            )
            self.assertTrue(any(item.batch_id == cleanup.batch_id for item in batches.items))
            audit = self.backend.admin.list_audit(
                self.token,
                AuditQueryRequest(
                    page=PageRequest(1, 100),
                    action="system.cleanup.execute",
                    result="success",
                ),
            )
            self.assertTrue(any(item.target_id == str(cleanup.batch_id) for item in audit.items))
            with self.assertRaises(BusinessRuleError):
                self.backend.system.run_cleanup(
                    self.token,
                    CleanupRequest(target="person", retention_days=1, dry_run=True),
                )
        finally:
            db.close()

    def test_export_tasks_listing(self) -> None:
        tasks = self.backend.system.list_export_tasks(
            self.token, ExportTaskQueryRequest(page=PageRequest(1, 50))
        )
        self.assertGreaterEqual(tasks.total, 0)

    def test_backup_trigger_requires_database_stopped(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "data"
            backup = root / "backups"
            source.mkdir()
            config = replace(
                self.config, database_data_dir=source, backup_dir=backup
            )
            backend = create_backend(config)
            try:
                backend.initialize_database(
                    admin_username="it_admin", admin_password="ItAdmin123!"
                )
                session = backend.auth.login(
                    LoginRequest(username="it_admin", password="ItAdmin123!")
                )
                with self.assertRaises(BusinessRuleError):
                    backend.system.trigger_backup(
                        session.session_token, BackupRequest(note="cold backup")
                    )
            finally:
                backend.close()

    def test_system_methods_require_permissions(self) -> None:
        person_id = int(
            self.backend.admin.create_person(
                self.token,
                CreatePersonRequest(full_name="系统测试学生"),
            ).resource_id
        )
        username = f"sysstudent{self.suffix}"
        self.backend.admin.create_account(
            self.token,
            CreateAccountRequest(
                person_id=person_id,
                username=username,
                password="Student123!",
                role_codes=("student",),
            ),
        )
        session = self.backend.auth.login(
            LoginRequest(username=username, password="Student123!")
        )
        with self.assertRaises(PermissionDeniedError):
            self.backend.system.health(session.session_token)
        with self.assertRaises(PermissionDeniedError):
            self.backend.system.list_configs(session.session_token)


if __name__ == "__main__":
    unittest.main()
