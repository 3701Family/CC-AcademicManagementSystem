"""Frontend-only desktop entry: pywebview shell + local UI assets only."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from urllib.parse import urlsplit

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from desktop import APP_TITLE, APP_VERSION
from desktop.bridge import FrontendBridge
from desktop.config import ConfigStore, app_data_dir, frontend_defaults, resource_path
from desktop.shell import run_window, setup_logging, show_native_error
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
    app_data = app_data_dir("AcademicFrontend")
    log_path = app_data / "logs" / "frontend.log"
    setup_logging(log_path)
    logger = logging.getLogger("desktop.frontend")
    store: ConfigStore | None = None
    static: LocalStaticServer | None = None
    try:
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
        show_native_error(f"学业管理系统（独立前端）启动或运行失败：{error}\n\n详细日志：{log_path}")
        return 1
    finally:
        if static is not None:
            static.stop()


if __name__ == "__main__":
    raise SystemExit(main())
