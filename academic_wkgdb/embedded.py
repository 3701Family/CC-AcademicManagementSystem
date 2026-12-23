"""启动、探测并停止项目内嵌的 WKGDB 服务进程。

后端仍然只通过 HTTP ``/api/v2`` 与 WKGDB 通讯；本模块只负责本地进程生命周期。
"""

from __future__ import annotations

import atexit
import logging
import os
import socket
import subprocess
import time
from dataclasses import replace
from urllib.parse import urlparse

from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.db_adapter.client import WkgDbClient
from academic_backend.interfaces.errors import AppError, ServiceUnavailableError

_LOGGER = logging.getLogger("academic_wkgdb")


class EmbeddedWkgDb:
    """按配置拉起内嵌 WKGDB；已在运行的外部实例只附着，不抢占或停止。"""

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._probe = WkgDbClient(
            replace(
                config,
                db_max_retries=0,
                db_timeout_seconds=min(config.db_timeout_seconds, 1.0),
            )
        )
        self._process: subprocess.Popen[bytes] | None = None
        self._atexit_registered = False

    @property
    def owned(self) -> bool:
        return self._process is not None and self._process.poll() is None

    @property
    def pid(self) -> int | None:
        if self._process is None:
            return None
        return self._process.pid

    def ensure_started(self) -> None:
        if not self._config.auto_start_database:
            return
        target = self._local_target()
        if target is None:
            return
        if self._port_open(*target) and self._is_ready():
            return
        if self.owned:
            return
        self._start(*target)

    def stop(self) -> None:
        process = self._process
        if process is None:
            return
        self._process = None
        if process.poll() is not None:
            return
        _LOGGER.info("stopping embedded WKGDB pid=%s", process.pid)
        self._terminate(process)

    def _local_target(self) -> tuple[str, int] | None:
        parsed = urlparse(self._config.db_url)
        if parsed.scheme != "http":
            return None
        hostname = parsed.hostname
        if hostname not in {"127.0.0.1", "localhost", "::1"}:
            return None
        bind_host = "127.0.0.1" if hostname == "localhost" else hostname
        port = parsed.port or 12224
        return bind_host, port

    def _is_ready(self) -> bool:
        try:
            self._probe.health()
            return True
        except AppError:
            return False

    @staticmethod
    def _port_open(host: str, port: int) -> bool:
        try:
            with socket.create_connection((host, port), timeout=0.2):
                return True
        except OSError:
            return False

    def _start(self, bind_host: str, port: int) -> None:
        server_path = self._config.wkgdb_server_path
        if server_path is None:
            raise ServiceUnavailableError("未配置内嵌 WKGDB 可执行文件")
        server_path = server_path.resolve()
        if not server_path.is_file():
            raise ServiceUnavailableError(
                "内嵌 WKGDB 可执行文件不存在",
                {"path": str(server_path)},
            )
        data_dir = self._config.database_data_dir
        if data_dir is None:
            raise ServiceUnavailableError("未配置内嵌 WKGDB 数据目录")
        data_dir = data_dir.resolve()
        log_path = data_dir.parent / "wkgdb-server.log"
        env = os.environ.copy()
        env["WKGDB_BOOTSTRAP_ADMIN"] = self._config.db_username
        env["WKGDB_BOOTSTRAP_ADMIN_PASSWORD"] = self._config.db_password
        command = [
            str(server_path),
            "--host",
            bind_host,
            "--port",
            str(port),
            "--data-dir",
            str(data_dir),
            "--log-level",
            "WARNING",
        ]
        creationflags = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        )
        _LOGGER.info(
            "starting embedded WKGDB at %s:%s with data dir %s", bind_host, port, data_dir
        )
        try:
            data_dir.mkdir(parents=True, exist_ok=True)
            with log_path.open("ab") as log_handle:
                process = subprocess.Popen(
                    command,
                    cwd=str(server_path.parent),
                    env=env,
                    stdout=log_handle,
                    stderr=subprocess.STDOUT,
                    creationflags=creationflags,
                )
        except OSError as error:
            raise ServiceUnavailableError(
                "内嵌 WKGDB 启动失败",
                {"reason": type(error).__name__},
            ) from None
        self._process = process
        if not self._atexit_registered:
            atexit.register(self.stop)
            self._atexit_registered = True
        deadline = time.monotonic() + self._config.wkgdb_startup_timeout_seconds
        while time.monotonic() < deadline:
            if process.poll() is not None:
                self._process = None
                raise ServiceUnavailableError(
                    "内嵌 WKGDB 进程提前退出",
                    {"exit_code": process.returncode, "log": str(log_path)},
                )
            if self._is_ready():
                _LOGGER.info("embedded WKGDB is ready pid=%s", process.pid)
                return
            time.sleep(0.2)
        self._process = None
        self._terminate(process)
        raise ServiceUnavailableError(
            "内嵌 WKGDB 启动超时",
            {"log": str(log_path)},
        )

    @staticmethod
    def _terminate(process: subprocess.Popen[bytes]) -> None:
        if process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
