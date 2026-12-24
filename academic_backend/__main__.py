"""命令行入口：健康检查与数据库初始化。"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import replace

from academic_backend.bootstrap import DatabaseInitializer
from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.db_adapter import WkgDbClient
from academic_backend.infrastructure.db_adapter.schema import SCHEMA_VERSION
from academic_backend.interfaces.errors import AppError
from academic_wkgdb import EmbeddedWkgDb


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="academic_backend", description="学业管理系统后端")
    parser.add_argument("command", choices=["health", "info", "init-db"])
    parser.add_argument("--url", help="覆盖 ACADEMIC_DB_URL")
    parser.add_argument("--username", help="覆盖 ACADEMIC_DB_USERNAME")
    parser.add_argument("--password", help="覆盖 ACADEMIC_DB_PASSWORD")
    parser.add_argument("--admin-username", help="覆盖 ACADEMIC_BOOTSTRAP_ADMIN")
    parser.add_argument("--admin-password", help="覆盖 ACADEMIC_BOOTSTRAP_ADMIN_PASSWORD")
    parser.add_argument("--admin-full-name", default="系统管理员")
    return parser


def _load_config(args: argparse.Namespace) -> AppConfig:
    config = AppConfig.from_env()
    overrides = {}
    if args.url:
        overrides["db_url"] = args.url
    if args.username:
        overrides["db_username"] = args.username
    if args.password:
        overrides["db_password"] = args.password
    if overrides:
        config = replace(config, **overrides)
    return config


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    config = _load_config(args)
    try:
        if args.command == "health":
            config.validate(require_credentials=False)
            db = WkgDbClient(config)
            embedded = EmbeddedWkgDb(config)
            try:
                if config.auto_start_database and config.db_username and config.db_password:
                    embedded.ensure_started()
                health = db.health()
            finally:
                db.close()
                embedded.stop()
            print(
                json.dumps(
                    {
                        "status": health.status,
                        "protocol_version": health.protocol_version,
                        "recovery_status": health.recovery_status,
                        "limits": health.limits,
                        "capabilities": health.capabilities,
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        if args.command == "info":
            config.validate(require_credentials=True)
            print(json.dumps(config.sanitized(), ensure_ascii=False, indent=2))
            return 0

        config.validate(require_credentials=True)
        admin_username = args.admin_username or os.environ.get("ACADEMIC_BOOTSTRAP_ADMIN")
        admin_password = args.admin_password or os.environ.get("ACADEMIC_BOOTSTRAP_ADMIN_PASSWORD")
        db = WkgDbClient(config)
        embedded = EmbeddedWkgDb(config)
        try:
            embedded.ensure_started()
            initializer = DatabaseInitializer(db)
            admin_account_id = initializer.initialize(
                admin_username=admin_username,
                admin_password=admin_password,
                admin_full_name=args.admin_full_name,
            )
        finally:
            db.close()
            embedded.stop()
        print(
            json.dumps(
                {
                    "status": "initialized",
                    "schema_version": SCHEMA_VERSION,
                    "admin_account_id": admin_account_id,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    except (ValueError, AppError) as error:
        if isinstance(error, AppError):
            payload = error.to_dict()
        else:
            payload = {"code": "INVALID_CONFIG", "message": str(error), "details": {}}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    sys.exit(main())
