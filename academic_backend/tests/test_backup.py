from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from academic_backend.infrastructure.backup import BackupService
from academic_backend.interfaces.errors import BusinessRuleError, ValidationError


class BackupServiceTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.root = Path(self._temp.name)
        self.source = self.root / "database"
        self.backup_dir = self.root / "backups"
        (self.source / "wal").mkdir(parents=True)
        (self.source / "meta.dat").write_text("original-meta", encoding="utf-8")
        (self.source / "wal" / "0001.wal").write_bytes(b"wal-content")
        self.reachable = False
        self.service = BackupService(
            source_data_dir=self.source,
            backup_dir=self.backup_dir,
            database_reachable=lambda: self.reachable,
        )

    def tearDown(self) -> None:
        self._temp.cleanup()

    def test_backup_verify_list_and_restore(self) -> None:
        info = self.service.create_cold_backup("nightly", "alice")
        self.assertEqual(info.file_count, 2)
        self.assertEqual(info.actor, "alice")
        self.assertEqual(len(self.service.list_backups()), 1)
        verification = self.service.verify_backup(info.backup_path)
        self.assertTrue(verification.verified)
        self.assertEqual(verification.file_count, 2)

        (self.source / "meta.dat").write_text("changed", encoding="utf-8")
        (self.source / "extra.dat").write_text("new", encoding="utf-8")
        with self.assertRaises(ValidationError):
            self.service.restore_cold_backup(info.backup_path, "alice", False)
        result = self.service.restore_cold_backup(info.backup_path, "alice", True)
        self.assertEqual((self.source / "meta.dat").read_text(encoding="utf-8"), "original-meta")
        self.assertFalse((self.source / "extra.dat").exists())
        self.assertIsNotNone(result.previous_data_dir)
        self.assertTrue(Path(result.previous_data_dir).exists())

    def test_backup_requires_database_stopped(self) -> None:
        self.reachable = True
        with self.assertRaises(BusinessRuleError):
            self.service.create_cold_backup("nightly", "alice")
        self.assertEqual(self.service.list_backups(), [])

    def test_verify_detects_tampered_backup(self) -> None:
        info = self.service.create_cold_backup("nightly", "alice")
        tampered = Path(info.backup_path) / "data" / "meta.dat"
        tampered.write_text("tampered", encoding="utf-8")
        verification = self.service.verify_backup(info.backup_path)
        self.assertFalse(verification.verified)
        self.assertTrue(verification.errors)

    def test_backup_dir_inside_source_is_rejected(self) -> None:
        service = BackupService(
            source_data_dir=self.source,
            backup_dir=self.source / "backups",
            database_reachable=lambda: False,
        )
        with self.assertRaises(ValidationError):
            service.create_cold_backup("nightly", "alice")


if __name__ == "__main__":
    unittest.main()
