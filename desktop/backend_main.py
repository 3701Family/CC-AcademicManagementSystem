"""Standalone backend service entry: HTTP gateway + embedded WKGDB."""

from __future__ import annotations

import argparse
import logging
import os
import secrets
import signal
import sys
import time
import traceback
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from desktop import APP_TITLE, APP_VERSION
from desktop.backend_runtime import BackendRuntime
from desktop.config import ConfigStore, backend_defaults, resolve_app_data_dir, resource_path
from desktop.logging_setup import setup_logging


def _raise_keyboard_interrupt(signum: int, frame: object) -> None:
    raise KeyboardInterrupt


def _generated_password() -> str:
    return "Aq9!" + secrets.token_urlsafe(16).replace("-", "x").replace("_", "z")


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="AcademicBackend",
        description="学业管理系统独立后端服务（内嵌 WKGDB 数据库）",
    )
    parser.add_argument("--host", default=os.environ.get("ACADEMIC_HTTP_HOST", "127.0.0.1"), help="HTTP 监听地址，默认 127.0.0.1")
    parser.add_argument("--port", type=int, default=int(os.environ.get("ACADEMIC_HTTP_PORT", "8080")), help="HTTP 监听端口，默认 8080")
    parser.add_argument("--admin-username", default=os.environ.get("ACADEMIC_BOOTSTRAP_ADMIN", ""), help="首次初始化管理员账号（可选）")
    parser.add_argument("--admin-password", default=os.environ.get("ACADEMIC_BOOTSTRAP_ADMIN_PASSWORD", ""), help="首次初始化管理员密码（可选）")
    parser.add_argument("--admin-full-name", default="系统管理员", help="管理员姓名")
    parser.add_argument("--version", action="version", version=f"AcademicBackend {APP_VERSION}")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    app_data: Path | None = None
    log_path: Path | None = None
    logger = logging.getLogger("desktop.backend_main")
    runtime: BackendRuntime | None = None
    try:
        app_data = resolve_app_data_dir("AcademicBackend")
        log_path = app_data / "logs" / "backend.log"
        setup_logging(log_path, console_stream=True)
        logger.info("application data directory: %s", app_data)
        # CTRL+C normally raises KeyboardInterrupt, while CTRL+BREAK and a
        # SIGHUP-like termination would otherwise skip the finally block and
        # leave the embedded WKGDB child running. Convert them so shutdown
        # always closes the backend and its database process.
        for signal_name in ("SIGBREAK", "SIGTERM"):
            signum = getattr(signal, signal_name, None)
            if signum is not None:
                try:
                    signal.signal(signum, _raise_keyboard_interrupt)
                except (OSError, ValueError):
                    pass
        store = ConfigStore(app_data / "config.json", backend_defaults())
        runtime = BackendRuntime(store, app_data, product_label="backend")
        gateway = runtime.start(host=args.host, port=args.port)
        explicit_username = str(args.admin_username or "").strip()
        explicit_password = str(args.admin_password or "")
        if explicit_username or explicit_password:
            if not explicit_username or not explicit_password:
                print("错误：--admin-username 与 --admin-password 必须同时提供。", flush=True)
                return 2
            runtime.initialize_admin(explicit_username, explicit_password, args.admin_full_name)
            store.update({"admin_initialized": True, "admin_username": explicit_username})
            admin_username = explicit_username
            print(f"管理员账号已确认：{explicit_username}（使用您提供的密码）", flush=True)
        elif not bool(store.get("admin_initialized", False)):
            admin_username = str(store.get("admin_username") or "admin")
            password = _generated_password()
            runtime.initialize_admin(admin_username, password, args.admin_full_name)
            store.update({"admin_initialized": True, "admin_username": admin_username})
            credentials_path = app_data / "ADMIN_FIRST_LOGIN.txt"
            credentials_path.write_text(
                "\n".join(
                    [
                        "学业管理系统独立后端 · 首次管理员登录信息",
                        f"账号：{admin_username}",
                        f"密码：{password}",
                        "",
                        "请登录后尽快修改密码，并妥善保管本文件后删除。",
                        f"后端地址：{gateway}",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            print("=" * 68, flush=True)
            print("首次运行：已自动创建系统管理员", flush=True)
            print(f"  账号：{admin_username}", flush=True)
            print(f"  密码：{password}", flush=True)
            print(f"  凭据已保存到：{credentials_path}", flush=True)
            print("  请在登录后尽快修改密码，并删除该凭据文件。", flush=True)
            print("=" * 68, flush=True)
        else:
            admin_username = str(store.get("admin_username") or "admin")
            print(f"管理员账号已初始化：{admin_username}", flush=True)

        print("", flush=True)
        print(f"{APP_TITLE} · 独立后端服务已启动", flush=True)
        print(f"  后端地址：{gateway}", flush=True)
        print(f"  健康检查：{gateway}/health", flush=True)
        print(f"  接口目录：{gateway}/api/routes", flush=True)
        print(f"  数据目录：{app_data / 'wkgdb-data'}", flush=True)
        print(f"  导出目录：{runtime.export_dir}", flush=True)
        print(f"  备份目录：{runtime.backup_dir}", flush=True)
        print(f"  运行日志：{log_path}", flush=True)
        print("  前端独立版可连接此地址；按 Ctrl+C 停止服务。", flush=True)
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n正在停止独立后端服务...", flush=True)
        return 0
    except Exception as error:
        logger.exception("standalone backend fatal error")
        if log_path and log_path.parent.is_dir():
            print(f"独立后端服务启动或运行失败：{error}\n详细日志：{log_path}", flush=True)
        else:
            print(f"独立后端服务启动或运行失败：{error}\n日志目录尚未初始化。\n{traceback.format_exc(limit=10)}", flush=True)
        return 1
    finally:
        if runtime is not None:
            runtime.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
