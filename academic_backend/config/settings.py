"""应用配置。"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping
from urllib.parse import urlparse

from academic_backend.config.paths import (
    DEFAULT_WKGDB_DATA_DIR,
    DEFAULT_WKGDB_SERVER_PATH,
)


@dataclass(frozen=True)
class AppConfig:
    """从环境变量加载的不可变配置。

    数据库口令、初始管理员口令只保存在字段中，``repr`` 不输出口令。
    """

    db_url: str = "http://127.0.0.1:12224"
    db_username: str = ""
    db_password: str = field(default="", repr=False)
    db_timeout_seconds: float = 10.0
    db_max_retries: int = 2
    db_default_max_rows: int = 1000
    session_ttl_seconds: int = 28800
    page_size: int = 20
    max_page_size: int = 200
    database_data_dir: Path | None = None
    wkgdb_server_path: Path | None = None
    auto_start_database: bool = True
    wkgdb_startup_timeout_seconds: float = 20.0
    backup_dir: Path | None = None
    export_dir: Path | None = None
    log_level: str = "INFO"
    ai_enabled: bool = False
    ai_base_url: str = "https://api.openai.com/v1"
    ai_api_key: str = field(default="", repr=False)
    ai_model: str = "gpt-4o-mini"
    ai_timeout_seconds: float = 30.0
    ai_max_output_tokens: int = 800
    ai_temperature: float = 0.2

    def __post_init__(self) -> None:
        if self.auto_start_database:
            if self.wkgdb_server_path is None:
                object.__setattr__(self, "wkgdb_server_path", DEFAULT_WKGDB_SERVER_PATH)
            if self.database_data_dir is None:
                object.__setattr__(self, "database_data_dir", DEFAULT_WKGDB_DATA_DIR)

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "AppConfig":
        env = os.environ if environ is None else environ

        def _optional_path(name: str) -> Path | None:
            raw = env.get(name, "").strip()
            return Path(raw) if raw else None

        def _bool_env(name: str, default: bool) -> bool:
            raw = env.get(name)
            if raw is None:
                return default
            return raw.strip().lower() in {"1", "true", "yes", "on"}

        return cls(
            db_url=env.get("ACADEMIC_DB_URL", cls.db_url),
            db_username=env.get("ACADEMIC_DB_USERNAME", ""),
            db_password=env.get("ACADEMIC_DB_PASSWORD", ""),
            db_timeout_seconds=float(env.get("ACADEMIC_DB_TIMEOUT_SECONDS", "10")),
            db_max_retries=int(env.get("ACADEMIC_DB_MAX_RETRIES", "2")),
            db_default_max_rows=int(env.get("ACADEMIC_DB_DEFAULT_MAX_ROWS", "1000")),
            session_ttl_seconds=int(env.get("ACADEMIC_SESSION_TTL_SECONDS", "28800")),
            page_size=int(env.get("ACADEMIC_PAGE_SIZE", "20")),
            max_page_size=int(env.get("ACADEMIC_MAX_PAGE_SIZE", "200")),
            database_data_dir=_optional_path("ACADEMIC_DATABASE_DATA_DIR"),
            wkgdb_server_path=_optional_path("ACADEMIC_WKGDB_SERVER_PATH"),
            auto_start_database=_bool_env("ACADEMIC_AUTO_START_DATABASE", True),
            wkgdb_startup_timeout_seconds=float(
                env.get("ACADEMIC_WKGDB_STARTUP_TIMEOUT_SECONDS", "20")
            ),
            backup_dir=_optional_path("ACADEMIC_BACKUP_DIR"),
            export_dir=_optional_path("ACADEMIC_EXPORT_DIR"),
            log_level=env.get("ACADEMIC_LOG_LEVEL", "INFO"),
            ai_enabled=_bool_env("ACADEMIC_AI_ENABLED", False),
            ai_base_url=env.get("ACADEMIC_AI_BASE_URL", cls.ai_base_url).strip().rstrip("/"),
            ai_api_key=env.get("ACADEMIC_AI_API_KEY", ""),
            ai_model=env.get("ACADEMIC_AI_MODEL", cls.ai_model).strip(),
            ai_timeout_seconds=float(env.get("ACADEMIC_AI_TIMEOUT_SECONDS", "30")),
            ai_max_output_tokens=int(env.get("ACADEMIC_AI_MAX_OUTPUT_TOKENS", "800")),
            ai_temperature=float(env.get("ACADEMIC_AI_TEMPERATURE", "0.2")),
        )

    def validate(self, require_credentials: bool = True) -> None:
        parsed = urlparse(self.db_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("ACADEMIC_DB_URL 必须是 http(s)://host:port 形式")
        if require_credentials and (not self.db_username or not self.db_password):
            raise ValueError("缺少 WKGDB 服务账号配置（ACADEMIC_DB_USERNAME/ACADEMIC_DB_PASSWORD）")
        if self.db_timeout_seconds <= 0:
            raise ValueError("ACADEMIC_DB_TIMEOUT_SECONDS 必须大于 0")
        if self.db_max_retries < 0:
            raise ValueError("ACADEMIC_DB_MAX_RETRIES 不能为负数")
        if self.db_default_max_rows < 1:
            raise ValueError("ACADEMIC_DB_DEFAULT_MAX_ROWS 必须大于 0")
        if self.session_ttl_seconds < 60:
            raise ValueError("ACADEMIC_SESSION_TTL_SECONDS 不能小于 60")
        if self.page_size < 1 or self.max_page_size < self.page_size:
            raise ValueError("分页配置不合法")
        if self.wkgdb_startup_timeout_seconds <= 0:
            raise ValueError("ACADEMIC_WKGDB_STARTUP_TIMEOUT_SECONDS 必须大于 0")
        if self.log_level.upper() not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("ACADEMIC_LOG_LEVEL 不合法")
        if self.ai_timeout_seconds <= 0:
            raise ValueError("ACADEMIC_AI_TIMEOUT_SECONDS 必须大于 0")
        if self.ai_max_output_tokens < 0:
            raise ValueError("ACADEMIC_AI_MAX_OUTPUT_TOKENS 不能为负数")
        if not 0 <= self.ai_temperature <= 2:
            raise ValueError("ACADEMIC_AI_TEMPERATURE 必须在 0-2 之间")
        if self.ai_enabled:
            parsed_ai_url = urlparse(self.ai_base_url)
            if parsed_ai_url.scheme not in {"http", "https"} or not parsed_ai_url.netloc:
                raise ValueError("ACADEMIC_AI_BASE_URL 必须是 http(s)://host[:port][/path] 形式")
            if not self.ai_model:
                raise ValueError("ACADEMIC_AI_MODEL 不能为空")

    def sanitized(self) -> dict[str, object]:
        return {
            "db_url": self.db_url,
            "db_username": self.db_username,
            "db_timeout_seconds": self.db_timeout_seconds,
            "db_max_retries": self.db_max_retries,
            "session_ttl_seconds": self.session_ttl_seconds,
            "auto_start_database": self.auto_start_database,
            "wkgdb_server_path": (
                str(self.wkgdb_server_path) if self.wkgdb_server_path else None
            ),
            "database_data_dir": (
                str(self.database_data_dir) if self.database_data_dir else None
            ),
            "log_level": self.log_level,
            "ai_enabled": self.ai_enabled,
            "ai_base_url": self.ai_base_url,
            "ai_model": self.ai_model,
            "ai_timeout_seconds": self.ai_timeout_seconds,
            "ai_max_output_tokens": self.ai_max_output_tokens,
            "ai_temperature": self.ai_temperature,
            "ai_api_key_configured": bool(self.ai_api_key),
        }
