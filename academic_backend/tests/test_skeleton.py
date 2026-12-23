from __future__ import annotations

import unittest

from academic_backend.config.paths import (
    DEFAULT_WKGDB_DATA_DIR,
    DEFAULT_WKGDB_SERVER_PATH,
)
from academic_backend.config.settings import AppConfig
from academic_backend.interfaces.dto.common import PageRequest, PageResult
from academic_backend.interfaces.errors import ErrorCode, ValidationError


class SettingsTestCase(unittest.TestCase):
    def test_from_env_masks_password(self) -> None:
        config = AppConfig.from_env(
            {
                "ACADEMIC_DB_USERNAME": "svc",
                "ACADEMIC_DB_PASSWORD": "secret-value",
                "ACADEMIC_DB_URL": "http://127.0.0.1:12224",
            }
        )
        self.assertEqual(config.db_username, "svc")
        self.assertNotIn("secret-value", repr(config))
        self.assertNotIn("secret-value", str(config.sanitized()))

    def test_validate_rejects_missing_credentials(self) -> None:
        with self.assertRaises(ValueError):
            AppConfig().validate()

    def test_embedded_wkgdb_defaults(self) -> None:
        config = AppConfig(db_username="svc", db_password="secret")
        self.assertTrue(config.auto_start_database)
        self.assertEqual(config.wkgdb_server_path, DEFAULT_WKGDB_SERVER_PATH)
        self.assertEqual(config.database_data_dir, DEFAULT_WKGDB_DATA_DIR)

    def test_auto_start_can_be_disabled(self) -> None:
        config = AppConfig.from_env(
            {
                "ACADEMIC_DB_USERNAME": "svc",
                "ACADEMIC_DB_PASSWORD": "secret",
                "ACADEMIC_AUTO_START_DATABASE": "false",
            }
        )
        self.assertFalse(config.auto_start_database)
        self.assertIsNone(config.wkgdb_server_path)
        self.assertIsNone(config.database_data_dir)


class DtoTestCase(unittest.TestCase):
    def test_page_request_offsets(self) -> None:
        page = PageRequest(page=3, page_size=20)
        self.assertEqual(page.offset, 40)
        self.assertEqual(PageResult.of([1, 2], 7, page).page, 3)

    def test_error_code(self) -> None:
        error = ValidationError("bad input", {"field": "name"})
        self.assertEqual(error.to_dict()["code"], ErrorCode.INVALID_ARGUMENT.value)


if __name__ == "__main__":
    unittest.main()
