"""Unified desktop entry: pywebview shell + HTTP gateway + embedded WKGDB."""

from __future__ import annotations

import logging
import sys
import traceback
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from desktop import APP_TITLE, APP_VERSION
from desktop.backend_runtime import BackendRuntime
from desktop.bridge import DesktopBridge
from desktop.clr_runtime import is_pythonnet_probe, run_pythonnet_probe
from desktop.config import ConfigStore, combined_defaults, resolve_app_data_dir, resource_path
from desktop.logging_setup import setup_logging
from desktop.shell import run_window, show_native_error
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
    app_data: Path | None = None
    log_path: Path | None = None
    logger = logging.getLogger("desktop.main")
    runtime: BackendRuntime | None = None
    static: LocalStaticServer | None = None
    try:
        app_data = resolve_app_data_dir()
        log_path = app_data / "logs" / "desktop.log"
        setup_logging(log_path)
        logger.info("application data directory: %s", app_data)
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
        log_hint = f"详细日志：{log_path}" if log_path and log_path.parent.is_dir() else "日志目录尚未初始化；以下为启动异常详情。"
        show_native_error(
            f"学业管理系统启动或运行失败：{error}\n\n{log_hint}\n\n{traceback.format_exc(limit=10)}"
        )
        return 1
    finally:
        if static is not None:
            static.stop()
        if runtime is not None:
            runtime.shutdown()


if __name__ == "__main__":
    if is_pythonnet_probe():
        raise SystemExit(run_pythonnet_probe())
    raise SystemExit(main())
