"""Embedded-backend runtime used by the unified desktop build and backend build."""

from __future__ import annotations

import hashlib
import logging
import os
import shutil
import socket
import threading
import zipfile
from dataclasses import replace
from pathlib import Path
from typing import Any

from desktop.config import ConfigStore, resource_path

_LOGGER = logging.getLogger("desktop.backend")


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def ensure_bundled_wkgdb_directory(app_data: Path) -> Path:
    """Return a runnable wkgdb directory, unpacking the bundled zip when frozen.

    The PyInstaller builds carry WKGDB as a single zip data file rather than as
    loose DLLs/PYD extensions. The WKGDB runtime ships its own Python DLLs with
    generic names (``libcrypto-3.dll``, ``_hashlib.pyd`` etc.) which would
    otherwise collide with the host application's Python runtime during
    PyInstaller's binary dependency scan. Extracting the exact tree keeps the
    full wkgdb-server.exe + _internal layout intact at runtime.
    """
    direct = resource_path("vendor", "wkgdb")
    if (direct / "wkgdb-server.exe").is_file():
        return direct
    archive_path = resource_path("vendor", "wkgdb-bundle.zip")
    if not archive_path.is_file():
        raise RuntimeError(f"内嵌 WKGDB 发行包缺失：{archive_path}")
    digest = _file_sha256(archive_path)
    target = Path(app_data) / "wkgdb-runtime" / f"wkgdb-{digest[:16]}"

    def ready(directory: Path) -> bool:
        return (
            (directory / ".bundle-ready").is_file()
            and (directory / "wkgdb-server.exe").is_file()
            and (directory / "_internal" / "base_library.zip").is_file()
        )

    if ready(target):
        return target
    # A previous extraction that was interrupted or partially removed is not
    # reusable. Prefer another completed tree from an earlier race, otherwise
    # extract a fresh tree to a unique sibling.
    if target.parent.is_dir():
        for candidate in sorted(target.parent.glob(target.name + "-*")):
            if ready(candidate):
                return candidate
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + f".extracting-{os.getpid()}")
    if temporary.exists():
        shutil.rmtree(temporary, ignore_errors=True)
    temporary.mkdir(parents=True, exist_ok=True)
    _LOGGER.info("extracting bundled WKGDB runtime (%s)", digest[:16])
    try:
        with zipfile.ZipFile(archive_path) as archive:
            for member in archive.infolist():
                resolved = (temporary / member.filename).resolve()
                if not resolved.is_relative_to(temporary.resolve()):
                    raise RuntimeError("WKGDB 压缩包包含非法路径")
            archive.extractall(temporary)
        (temporary / ".bundle-ready").write_text(digest, encoding="utf-8")
        final = target if not target.exists() else target.with_name(target.name + f"-{os.getpid()}")
        os.replace(temporary, final)
        if ready(final):
            return final
        raise RuntimeError("内嵌 WKGDB 解压结果不完整")
    finally:
        if temporary.exists():
            shutil.rmtree(temporary, ignore_errors=True)


class BackendRuntime:
    """Own the process-local AcademicBackend, HTTP gateway and bundled WKGDB."""

    def __init__(self, store: ConfigStore, app_data: Path, *, product_label: str = "desktop") -> None:
        self.store = store
        self.app_data = Path(app_data)
        self.product_label = product_label
        self.backend: Any = None
        self.gateway_url = ""
        self._server: Any = None
        self._thread: threading.Thread | None = None
        self._maintenance = False
        self._lock = threading.RLock()

    @property
    def database_data_dir(self) -> Path:
        return self.app_data / "wkgdb-data"

    @property
    def backup_dir(self) -> Path:
        return self.app_data / "backups"

    @property
    def export_dir(self) -> Path:
        return self.app_data / "exports"

    def start(self, *, host: str = "127.0.0.1", port: int = 0) -> str:
        with self._lock:
            if self.backend is not None:
                return self.gateway_url
            from academic_backend import create_backend
            from academic_backend.config.settings import AppConfig
            from academic_http.router import FacadeRouter
            from academic_http.server import build_server

            snapshot = self.store.snapshot()
            server_exe = ensure_bundled_wkgdb_directory(self.app_data) / "wkgdb-server.exe"
            if not server_exe.is_file():
                raise RuntimeError(f"内嵌 WKGDB 可执行文件缺失：{server_exe}")
            self.app_data.mkdir(parents=True, exist_ok=True)
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            self.export_dir.mkdir(parents=True, exist_ok=True)
            self.database_data_dir.mkdir(parents=True, exist_ok=True)
            config = AppConfig(
                db_url=f"http://127.0.0.1:{_free_port()}",
                db_username=str(snapshot.get("wkgdb_username") or "academic_local"),
                db_password=str(snapshot.get("wkgdb_password") or ""),
                database_data_dir=self.database_data_dir,
                wkgdb_server_path=server_exe,
                auto_start_database=True,
                wkgdb_startup_timeout_seconds=35.0,
                backup_dir=self.backup_dir,
                export_dir=self.export_dir,
                log_level="INFO",
            )
            # The desktop runtime assembles DB paths itself, but AI settings
            # only come from the documented ACADEMIC_AI_* environment
            # variables. Reuse AppConfig.from_env for those fields so the
            # embedded backend behaves like `python -m academic_http`.
            ai_env = AppConfig.from_env()
            config = replace(
                config,
                ai_enabled=ai_env.ai_enabled,
                ai_base_url=ai_env.ai_base_url,
                ai_api_key=ai_env.ai_api_key,
                ai_model=ai_env.ai_model,
                ai_timeout_seconds=ai_env.ai_timeout_seconds,
                ai_max_output_tokens=ai_env.ai_max_output_tokens,
                ai_temperature=ai_env.ai_temperature,
            )
            config.validate(require_credentials=True)
            _LOGGER.info("starting %s backend with bundled WKGDB", self.product_label)
            backend = create_backend(config)
            self.backend = backend
            try:
                # Seed schema + built-in roles/permissions. This is idempotent and
                # does not create an application admin unless explicitly asked.
                backend.initialize_database()
                router = FacadeRouter(backend)
                server = build_server(backend, host=host, port=port, router=router)
                thread = threading.Thread(
                    target=server.serve_forever,
                    kwargs={"poll_interval": 0.2},
                    name="academic-http",
                    daemon=True,
                )
                thread.start()
            except Exception:
                try:
                    backend.close()
                except Exception:
                    _LOGGER.exception("failed to close backend after startup error")
                self.backend = None
                raise
            self._server = server
            self._thread = thread
            actual_host, actual_port = server.server_address[:2]
            self.gateway_url = f"http://{actual_host}:{actual_port}"
            self._maintenance = False
            _LOGGER.info("HTTP gateway listening at %s", self.gateway_url)
            return self.gateway_url

    def initialize_admin(self, username: str, password: str, full_name: str = "系统管理员") -> Any:
        with self._lock:
            if self.backend is None:
                raise RuntimeError("后端服务尚未启动")
            if not username or not str(username).strip():
                raise ValueError("管理员用户名不能为空")
            if not password:
                raise ValueError("管理员密码不能为空")
            return self.backend.initialize_database(
                admin_username=str(username).strip(),
                admin_password=str(password),
                admin_full_name=str(full_name or "系统管理员").strip() or "系统管理员",
            )

    def desktop_state(self) -> dict[str, Any]:
        running = bool(self.backend is not None and self.backend.embedded_database.owned and not self._maintenance)
        return {"database_running": running, "maintenance": bool(self._maintenance)}

    def stop_database(self) -> dict[str, Any]:
        with self._lock:
            if self.backend is None:
                raise RuntimeError("后端服务尚未启动")
            if self._maintenance:
                return self.desktop_state()
            self.backend.embedded_database.stop()
            self._maintenance = True
            _LOGGER.info("embedded WKGDB stopped for cold maintenance")
            return self.desktop_state()

    def start_database(self) -> dict[str, Any]:
        with self._lock:
            if self.backend is None:
                raise RuntimeError("后端服务尚未启动")
            self.backend.embedded_database.ensure_started()
            health = self.backend.health()
            if health.status != "ok":
                raise RuntimeError(f"数据库健康检查未通过：{health.status}")
            self._maintenance = False
            _LOGGER.info("embedded WKGDB restarted after maintenance")
            return self.desktop_state()

    def shutdown(self) -> None:
        with self._lock:
            server = self._server
            backend = self.backend
            self._server = None
            self.backend = None
            self._maintenance = False
            if server is not None:
                try:
                    server.shutdown()
                except Exception:
                    _LOGGER.exception("HTTP gateway shutdown failed")
                finally:
                    try:
                        server.server_close()
                    except Exception:
                        _LOGGER.exception("HTTP gateway close failed")
            if self._thread is not None:
                self._thread.join(timeout=4)
                self._thread = None
            if backend is not None:
                try:
                    backend.close()
                except Exception:
                    _LOGGER.exception("backend shutdown failed")
