from __future__ import annotations

import os
import socket
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from academic_backend.app import create_backend
from academic_backend.config.paths import DEFAULT_WKGDB_SERVER_PATH, PROJECT_ROOT
from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.db_adapter.client import WkgDbClient
from academic_backend.interfaces.dto.identity import LoginRequest
from academic_backend.interfaces.errors import ServiceUnavailableError

RUN_EMBEDDED = os.name == "nt" and DEFAULT_WKGDB_SERVER_PATH.is_file()


def _free_port() -> int:
    with socket.socket() as socket_handle:
        socket_handle.bind(("127.0.0.1", 0))
        return int(socket_handle.getsockname()[1])


@unittest.skipUnless(RUN_EMBEDDED, "需要 Windows 和内嵌 vendor/wkgdb/wkgdb-server.exe")
class EmbeddedDatabaseIntegrationTestCase(unittest.TestCase):
    def test_backend_auto_starts_and_stops_embedded_wkgdb(self) -> None:
        runtime_root = PROJECT_ROOT / "runtime"
        runtime_root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(
            prefix="embedded-test-", dir=runtime_root
        ) as temp_dir:
            port = _free_port()
            config = AppConfig(
                db_url=f"http://127.0.0.1:{port}",
                db_username="embedded_admin",
                db_password="EmbeddedAdmin123!",
                database_data_dir=Path(temp_dir) / "wkgdb-data",
                wkgdb_server_path=DEFAULT_WKGDB_SERVER_PATH,
                auto_start_database=True,
                wkgdb_startup_timeout_seconds=30,
            )
            backend = create_backend(config)
            try:
                self.assertTrue(backend.embedded_database.owned)
                self.assertEqual(backend.health().status, "ok")
                backend.initialize_database(
                    admin_username="embedded_admin",
                    admin_password="EmbeddedAdmin123!",
                )
                session = backend.auth.login(
                    LoginRequest(
                        username="embedded_admin", password="EmbeddedAdmin123!"
                    )
                )
                roles = {
                    role.role_code
                    for role in backend.admin.list_roles(session.session_token)
                }
                self.assertIn("admin", roles)

                backend.embedded_database.stop()
                self.assertFalse(backend.embedded_database.owned)
                backend.embedded_database.ensure_started()
                self.assertTrue(backend.embedded_database.owned)
                self.assertEqual(backend.health().status, "ok")
                roles_after_restart = {
                    role.role_code
                    for role in backend.admin.list_roles(session.session_token)
                }
                self.assertIn("admin", roles_after_restart)
            finally:
                backend.close()

            probe_config = replace(
                config, db_max_retries=0, db_timeout_seconds=1.0
            )
            with self.assertRaises(ServiceUnavailableError):
                WkgDbClient(probe_config).health()


if __name__ == "__main__":
    unittest.main()
