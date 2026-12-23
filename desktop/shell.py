"""pywebview window helpers shared by the unified and frontend-only exes."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Any

from desktop import APP_TITLE
from desktop.clr_runtime import prepare_pythonnet_runtime, prepare_webview_runtime, select_desktop_runtime
from desktop.config import ConfigStore
from desktop.logging_setup import setup_logging

_LOGGER = logging.getLogger("desktop.shell")


def show_native_error(message: str, title: str = APP_TITLE) -> None:
    """Best-effort native error box for startup failures in --noconsole builds."""
    try:
        if os.name == "nt":
            import ctypes

            ctypes.windll.user32.MessageBoxW(0, str(message)[:3500], str(title), 0x10)
        else:
            print(f"{title}: {message}", file=sys.stderr)
    except Exception:
        pass


def run_window(
    *,
    title: str,
    url: str,
    bridge: Any,
    store: ConfigStore,
    app_data: Path,
) -> None:
    """Create the pywebview window, persist geometry, and run the GUI loop."""
    select_desktop_runtime(app_data)
    prepare_pythonnet_runtime(app_data)
    prepare_webview_runtime(app_data)
    import webview

    geometry = store.get("window", {}) or {}
    width = int(geometry.get("width", 1440) or 1440)
    height = int(geometry.get("height", 900) or 900)
    kwargs: dict[str, Any] = {
        "title": title,
        "url": url,
        "js_api": bridge,
        "width": width,
        "height": height,
        "min_size": (1120, 720),
        "resizable": True,
        "background_color": "#f4f6fa",
        "text_select": True,
        "zoomable": True,
        "confirm_close": False,
    }
    if geometry.get("x") is not None and geometry.get("y") is not None:
        try:
            kwargs["x"] = int(geometry["x"])
            kwargs["y"] = int(geometry["y"])
        except (TypeError, ValueError):
            pass
    window = webview.create_window(**kwargs)

    def persist_geometry(*_args: Any) -> None:
        try:
            store.set_window({"width": window.width, "height": window.height, "x": window.x, "y": window.y})
        except Exception:
            _LOGGER.exception("failed to persist window geometry")

    try:
        window.events.closing += persist_geometry
    except Exception:
        _LOGGER.exception("failed to attach window closing handler")

    storage_path = Path(app_data) / "webview"
    storage_path.mkdir(parents=True, exist_ok=True)
    _LOGGER.info("starting pywebview (%s), storage=%s", title, storage_path)
    webview.start(
        gui="edgechromium",
        debug=False,
        private_mode=False,
        storage_path=str(storage_path),
    )
