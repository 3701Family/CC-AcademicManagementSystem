from __future__ import annotations

import os
import unittest

from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.db_adapter import WkgDbClient
from academic_backend.infrastructure.db_adapter.schema import REQUIRED_TABLES
from academic_backend.infrastructure.db_adapter.schema_manager import SchemaManager

RUN_INTEGRATION = os.environ.get("ACADEMIC_RUN_INTEGRATION") == "1"


@unittest.skipUnless(RUN_INTEGRATION, "设置 ACADEMIC_RUN_INTEGRATION=1 后运行 WKGDB 集成测试")
class SchemaIntegrationTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        config = AppConfig.from_env()
        config.validate()
        cls.db = WkgDbClient(config)
        cls.manager = SchemaManager(cls.db)
        cls.manager.initialize()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.db.close()

    def test_schema_is_verified_and_idempotent(self) -> None:
        self.manager.initialize()
        self.assertTrue(self.manager.is_initialized())
        self.manager.verify()

    def test_required_tables_exist(self) -> None:
        from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory

        with UnitOfWorkFactory(self.db).read() as uow:
            rows = uow.query(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public'"
            )
        existing = {str(row["table_name"]) for row in rows}
        self.assertTrue(set(REQUIRED_TABLES).issubset(existing))

    def test_default_thresholds_and_configs_seeded(self) -> None:
        from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory

        with UnitOfWorkFactory(self.db).read() as uow:
            thresholds = uow.query(
                "SELECT rule_key, numeric_value FROM rule_threshold ORDER BY rule_key"
            )
            configs = uow.query("SELECT config_key FROM system_config ORDER BY config_key")
        self.assertIn("pass_score", {row["rule_key"] for row in thresholds})
        self.assertIn("academic.allow_self_registration", {row["config_key"] for row in configs})


if __name__ == "__main__":
    unittest.main()
