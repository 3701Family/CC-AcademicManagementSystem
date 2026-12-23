"""Unified desktop entry: pywebview shell + HTTP gateway + embedded WKGDB."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from desktop import APP_TITLE, APP_VERSION
from desktop.backend_runtime import BackendRuntime
from desktop.bridge import DesktopBridge
from desktop.config import ConfigStore, app_data_dir, combined_defaults, resource_path
from desktop.shell import run_window, setup_logging, show_native_error
from desktop.static_server import LocalStaticServer


def runtime_config(store: ConfigStore, runtime: BackendRuntime) -> dict:
    preferences = store.get("preferences", {}) or {}
    return {
        "apiBaseUrl": runtime.gateway_url,
        "mode": "combined",
        "desktop": True,
        "bootstrapRequired": not bool(store.get("admin_initialized", False)),
        "preferences": {
            "theme": preferences.get("theme", "light"),
            "density": preferences.get("density", "normal"),
        },
        "version": APP_VERSION,
    }


def main() -> int:
    app_data = app_data_dir()
    log_path = app_data / "logs" / "desktop.log"
    setup_logging(log_path)
    logger = logging.getLogger("desktop.main")
    runtime: BackendRuntime | None = None
    static: LocalStaticServer | None = None
    try:
        store = ConfigStore(app_data / "config.json", combined_defaults())
        runtime = BackendRuntime(store, app_data, product_label="combined")
        runtime.start(host="127.0.0.1", port=0)
        bridge = DesktopBridge(runtime, store)
        static = LocalStaticServer(resource_path("frontend"), lambda: runtime_config(store, runtime))
        static.start()
        logger.info("unified app ready: gateway=%s ui=%s", runtime.gateway_url, static.url)
        run_window(
            title=APP_TITLE,
            url=static.url,
            bridge=bridge,
            store=store,
            app_data=app_data,
        )
        return 0
    except Exception as error:
        logger.exception("fatal unified desktop error")
        show_native_error(f"学业管理系统启动或运行失败：{error}\n\n详细日志：{log_path}")
        return 1
    finally:
        if static is not None:
            static.stop()
        if runtime is not None:
            runtime.shutdown()


if __name__ == "__main__":
    raise SystemExit(main())
