from __future__ import annotations

import os
import unittest

from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.db_adapter import WkgDbClient
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.errors import BusinessRuleError

RUN_INTEGRATION = os.environ.get("ACADEMIC_RUN_INTEGRATION") == "1"
TABLE = "it_db_access_probe"


@unittest.skipUnless(RUN_INTEGRATION, "设置 ACADEMIC_RUN_INTEGRATION=1 后运行 WKGDB 集成测试")
class DatabaseAccessIntegrationTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.config = AppConfig.from_env()
        cls.config.validate()
        cls.db = WkgDbClient(cls.config)
        cls.health = cls.db.health()
        cls.db.execute(f"DROP TABLE IF EXISTS {TABLE}")

    @classmethod
    def tearDownClass(cls) -> None:
        try:
            cls.db.execute(f"DROP TABLE IF EXISTS {TABLE}")
        finally:
            cls.db.close()

    def setUp(self) -> None:
        self.db.execute(f"DROP TABLE IF EXISTS {TABLE}")
        self.db.execute(
            f"CREATE TABLE {TABLE} (id SERIAL PRIMARY KEY, name TEXT NOT NULL, score DECIMAL(5,2))"
        )

    def test_health_contract(self) -> None:
        self.assertEqual(self.health.protocol_version, 2)
        self.assertIn(self.health.recovery_status, {"clean", "recovered"})
        self.assertTrue(self.health.capabilities.get("crash_recovery"))

    def test_transaction_commit_and_rollback(self) -> None:
        factory = UnitOfWorkFactory(self.db)
        with factory.write() as uow:
            uow.execute(f"INSERT INTO {TABLE} (name, score) VALUES ($1, $2)", ("alice", "95.50"))
            inserted = uow.scalar(f"SELECT COUNT(*) FROM {TABLE}")

        with self.assertRaises(BusinessRuleError):
            with factory.write() as uow:
                uow.execute(
                    f"INSERT INTO {TABLE} (name, score) VALUES ($1, $2)", ("bob", "88.00")
                )
                raise BusinessRuleError("force rollback")

        with factory.read() as uow:
            rows = uow.query(f"SELECT name, score FROM {TABLE} ORDER BY id")
        self.assertEqual(inserted, 1)
        self.assertEqual(rows, [{"name": "alice", "score": "95.50"}])

    def test_read_only_unit_of_work(self) -> None:
        factory = UnitOfWorkFactory(self.db)
        with factory.read() as uow:
            self.assertEqual(uow.scalar("SELECT 1"), 1)


if __name__ == "__main__":
    unittest.main()
