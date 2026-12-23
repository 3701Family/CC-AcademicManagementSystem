"""Frontend-only desktop entry: pywebview shell + local UI assets only."""

from __future__ import annotations

import argparse
import logging
import sys
import traceback
from pathlib import Path
from urllib.parse import urlsplit

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from desktop import APP_TITLE, APP_VERSION
from desktop.bridge import FrontendBridge
from desktop.clr_runtime import is_pythonnet_probe, run_pythonnet_probe
from desktop.config import ConfigStore, frontend_defaults, resolve_app_data_dir, resource_path
from desktop.logging_setup import setup_logging
from desktop.shell import run_window, show_native_error
from desktop.static_server import LocalStaticServer


def runtime_config(store: ConfigStore) -> dict:
    preferences = store.get("preferences", {}) or {}
    return {
        "apiBaseUrl": store.get("api_url") or "http://127.0.0.1:8080",
        "mode": "frontend",
        "desktop": True,
        "bootstrapRequired": False,
        "preferences": {
            "theme": preferences.get("theme", "light"),
            "density": preferences.get("density", "normal"),
        },
        "version": APP_VERSION,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="学业管理系统独立前端桌面程序")
    parser.add_argument("--api-url", default="", help="后端服务根地址，例如 http://192.168.1.10:8080（会被保存）")
    args = parser.parse_args(argv)
    app_data: Path | None = None
    log_path: Path | None = None
    logger = logging.getLogger("desktop.frontend")
    store: ConfigStore | None = None
    static: LocalStaticServer | None = None
    try:
        app_data = resolve_app_data_dir("AcademicFrontend")
        log_path = app_data / "logs" / "frontend.log"
        setup_logging(log_path)
        logger.info("application data directory: %s", app_data)
        store = ConfigStore(app_data / "config.json", frontend_defaults())
        if args.api_url:
            raw = str(args.api_url).strip().rstrip("/")
            parsed = urlsplit(raw)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                raise ValueError("--api-url 必须是 http:// 或 https:// 开头的完整地址")
            store.update({"api_url": raw})
        bridge = FrontendBridge(store)
        static = LocalStaticServer(resource_path("frontend"), lambda: runtime_config(store))
        static.start()
        logger.info("frontend-only app ready: api=%s ui=%s", runtime_config(store)["apiBaseUrl"], static.url)
        run_window(
            title=f"{APP_TITLE} · 独立前端",
            url=static.url,
            bridge=bridge,
            store=store,
            app_data=app_data,
        )
        return 0
    except Exception as error:
        logger.exception("fatal frontend-only desktop error")
        log_hint = f"详细日志：{log_path}" if log_path and log_path.parent.is_dir() else "日志目录尚未初始化；以下为启动异常详情。"
        show_native_error(
            f"学业管理系统（独立前端）启动或运行失败：{error}\n\n{log_hint}\n\n{traceback.format_exc(limit=10)}"
        )
        return 1
    finally:
        if static is not None:
            static.stop()


if __name__ == "__main__":
    if is_pythonnet_probe():
        raise SystemExit(run_pythonnet_probe())
    raise SystemExit(main())
