"""Objects exposed to JavaScript through pywebview's ``js_api`` bridge."""

from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from desktop import APP_VERSION
from desktop.config import ConfigStore

_LOGGER = logging.getLogger("desktop.bridge")


def _safe_error(error: Exception) -> str:
    return str(getattr(error, "message", None) or error or "操作失败")


class BaseDesktopBridge:
    mode = "desktop"

    def __init__(self, store: ConfigStore) -> None:
        self._store = store

    def get_desktop_state(self) -> dict[str, Any]:
        return {"mode": self.mode, "version": APP_VERSION, "database_running": None, "maintenance": False}

    def set_preferences(self, preferences: dict[str, Any]) -> dict[str, Any]:
        try:
            value = self._store.set_preferences(preferences)
            return {"ok": True, "preferences": value}
        except Exception as error:
            _LOGGER.exception("failed to persist preferences")
            return {"ok": False, "message": _safe_error(error)}

    def save_text_file(self, filename: str, content: str, file_types: Any = None) -> dict[str, Any]:
        """Use pywebview's native SAVE dialog for CSV/other text output."""
        try:
            import webview

            if not webview.windows:
                return {"ok": False, "message": "没有可用的桌面窗口"}
            safe_name = Path(str(filename or "export.csv")).name
            if not safe_name:
                safe_name = "export.csv"
            default_types = ["CSV 文件 (*.csv)", "所有文件 (*.*)"]
            try:
                types = tuple(str(item) for item in file_types) if file_types else tuple(default_types)
            except TypeError:
                types = tuple(default_types)
            selected = webview.windows[0].create_file_dialog(
                webview.FileDialog.SAVE,
                save_filename=safe_name,
                file_types=types,
            )
            if not selected:
                return {"ok": False, "cancelled": True}
            selected_path = selected[0] if isinstance(selected, (list, tuple)) else selected
            target = Path(str(selected_path)).expanduser()
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("w", encoding="utf-8", newline="") as handle:
                handle.write(str(content))
            return {"ok": True, "path": str(target)}
        except Exception as error:
            _LOGGER.exception("native save dialog failed")
            return {"ok": False, "message": _safe_error(error)}

    def reveal_file(self, path: str) -> dict[str, Any]:
        try:
            target = Path(str(path or "")).expanduser()
            if not target.is_file():
                return {"ok": False, "message": "文件不存在，可能已被移动或删除。"}
            if os.name == "nt":
                subprocess.Popen(["explorer.exe", "/select,", str(target)], close_fds=True)
            elif os.name == "posix":
                subprocess.Popen(["xdg-open", str(target.parent)], close_fds=True)
            return {"ok": True}
        except Exception as error:
            _LOGGER.exception("failed to reveal exported file")
            return {"ok": False, "message": _safe_error(error)}


class DesktopBridge(BaseDesktopBridge):
    """Bridge for the unified app. It also exposes embedded WKGDB maintenance."""

    mode = "combined"

    def __init__(self, runtime: Any, store: ConfigStore) -> None:
        super().__init__(store)
        self._runtime = runtime

    def get_bootstrap_state(self) -> dict[str, Any]:
        return {"bootstrapRequired": not bool(self._store.get("admin_initialized", False)), "mode": self.mode, "version": APP_VERSION}

    def initialize_admin(self, username: str, password: str, full_name: str = "系统管理员") -> dict[str, Any]:
        if bool(self._store.get("admin_initialized", False)):
            return {"ok": False, "message": "管理员已经初始化，请直接登录。"}
        try:
            self._runtime.initialize_admin(username, password, full_name)
            self._store.update({"admin_initialized": True, "admin_username": str(username).strip()})
            _LOGGER.info("initial application admin created")
            return {"ok": True}
        except Exception as error:
            _LOGGER.exception("admin initialization failed")
            return {"ok": False, "message": _safe_error(error)}

    def get_desktop_state(self) -> dict[str, Any]:
        return {"mode": self.mode, "version": APP_VERSION, **self._runtime.desktop_state()}

    def stop_database(self) -> dict[str, Any]:
        try:
            state = self._runtime.stop_database()
            return {"ok": True, **state}
        except Exception as error:
            _LOGGER.exception("stop database failed")
            return {"ok": False, "message": _safe_error(error)}

    def start_database(self) -> dict[str, Any]:
        try:
            state = self._runtime.start_database()
            return {"ok": True, **state}
        except Exception as error:
            _LOGGER.exception("start database failed")
            return {"ok": False, "message": _safe_error(error)}


class FrontendBridge(BaseDesktopBridge):
    """Bridge for the separately distributed frontend-only desktop shell."""

    mode = "frontend"

    def __init__(self, store: ConfigStore) -> None:
        super().__init__(store)

    def get_backend_url(self) -> str:
        return str(self._store.get("api_url") or "http://127.0.0.1:8080")

    def set_api_url(self, api_url: str) -> dict[str, Any]:
        try:
            raw = str(api_url or "").strip().rstrip("/")
            parsed = urlsplit(raw)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                return {"ok": False, "message": "后端地址必须是 http:// 或 https:// 开头的完整地址"}
            if parsed.username or parsed.password:
                return {"ok": False, "message": "后端地址中不要包含用户名或密码"}
            normalized = f"{parsed.scheme}://{parsed.netloc}{parsed.path.rstrip('/')}"
            self._store.update({"api_url": normalized})
            _LOGGER.info("frontend backend address updated")
            return {"ok": True, "api_url": normalized}
        except Exception as error:
            return {"ok": False, "message": _safe_error(error)}
