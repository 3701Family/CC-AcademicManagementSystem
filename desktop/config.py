"""Runtime configuration for the bundled and standalone desktop applications."""

from __future__ import annotations

import json
import os
import secrets
import sys
import tempfile
import threading
from copy import deepcopy
from pathlib import Path
from typing import Any

from desktop import APP_NAME, APP_VERSION


def resource_root() -> Path:
    """Directory that contains data bundled by PyInstaller (or the repo root)."""
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        return Path(bundle_dir)
    return Path(__file__).resolve().parents[1]


def resource_path(*parts: str) -> Path:
    return resource_root().joinpath(*parts)


def app_data_dir(product: str = APP_NAME) -> Path:
    override = os.environ.get("ACADEMIC_APP_DATA_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    local_app_data = os.environ.get("LOCALAPPDATA")
    base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    return base / product


def resolve_app_data_dir(product: str = APP_NAME) -> Path:
    """Return the first writable data directory, with deterministic fallbacks.

    Some Windows accounts restrict writes below LocalAppData (for example a
    locked-down Administrator profile). Logging and configuration must not fail
    just because the preferred directory is unavailable. We probe candidates
    with a real write test rather than relying only on directory existence.
    """
    candidates: list[Path] = []

    def add(candidate: Path | None) -> None:
        if candidate is None:
            return
        try:
            normalized = Path(candidate).expanduser().resolve()
        except (OSError, RuntimeError):
            return
        if normalized not in candidates:
            candidates.append(normalized)

    override = os.environ.get("ACADEMIC_APP_DATA_DIR", "").strip()
    if override:
        add(Path(override))
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        add(Path(local_app_data) / product)
    try:
        add(Path.home() / "AppData" / "Local" / product)
    except RuntimeError:
        pass
    if getattr(sys, "frozen", False):
        try:
            add(Path(sys.executable).resolve().parent / "data")
        except OSError:
            pass
    try:
        add(Path(tempfile.gettempdir()) / product)
    except (OSError, RuntimeError):
        pass
    public_dir = os.environ.get("PUBLIC")
    if public_dir:
        add(Path(public_dir) / "Documents" / product)
    program_data = os.environ.get("PROGRAMDATA")
    if program_data:
        add(Path(program_data) / product)
    try:
        add(Path.cwd() / f"{product}-data")
    except OSError:
        pass

    failures: list[str] = []
    for candidate in candidates:
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / f".write-test-{os.getpid()}-{threading.get_ident()}"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return candidate
        except OSError as error:
            failures.append(f"{candidate}: {error}")
    raise RuntimeError("找不到可写的数据目录：" + "；".join(failures))


def _new_secret() -> str:
    token = secrets.token_urlsafe(26).replace("-", "x").replace("_", "y")
    return f"Aq9!{token}"


def combined_defaults() -> dict[str, Any]:
    return {
        "version": APP_VERSION,
        "wkgdb_username": "academic_local",
        "wkgdb_password": _new_secret(),
        "admin_initialized": False,
        "preferences": {"theme": "light", "density": "normal"},
        "window": {"width": 1440, "height": 900},
    }


def backend_defaults() -> dict[str, Any]:
    return {
        "version": APP_VERSION,
        "wkgdb_username": "academic_local",
        "wkgdb_password": _new_secret(),
        "admin_initialized": False,
        "admin_username": "",
    }


def frontend_defaults(api_url: str = "") -> dict[str, Any]:
    url = (api_url or os.environ.get("ACADEMIC_API_URL") or "http://127.0.0.1:8080").strip().rstrip("/")
    return {
        "version": APP_VERSION,
        "api_url": url,
        "preferences": {"theme": "light", "density": "normal"},
        "window": {"width": 1440, "height": 900},
    }


class ConfigStore:
    """Small JSON store with atomic writes and thread-safe updates."""

    def __init__(self, path: Path, defaults: dict[str, Any]) -> None:
        self.path = Path(path)
        self._lock = threading.RLock()
        stored: dict[str, Any] = {}
        if self.path.is_file():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    stored = raw
            except (OSError, ValueError):
                stored = {}
        self.data: dict[str, Any] = deepcopy(defaults)
        for key, value in stored.items():
            if isinstance(value, dict) and isinstance(self.data.get(key), dict):
                self.data[key].update(value)
            else:
                self.data[key] = value
        self.save()

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return deepcopy(self.data)

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return deepcopy(self.data.get(key, default))

    def update(self, patch: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            for key, value in patch.items():
                if isinstance(value, dict) and isinstance(self.data.get(key), dict):
                    self.data[key].update(value)
                else:
                    self.data[key] = value
            self.save()
            return deepcopy(self.data)

    def set_preferences(self, preferences: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(preferences, dict):
            raise ValueError("preferences must be an object")
        theme = preferences.get("theme")
        density = preferences.get("density")
        current = self.get("preferences", {}) or {}
        if theme in {"light", "dark"}:
            current["theme"] = theme
        if density in {"normal", "compact"}:
            current["density"] = density
        self.update({"preferences": current})
        return current

    def set_window(self, geometry: dict[str, Any]) -> None:
        current = self.get("window", {}) or {}
        try:
            width = int(geometry.get("width", current.get("width", 1440)))
            height = int(geometry.get("height", current.get("height", 900)))
            current["width"] = min(6000, max(1120, width))
            current["height"] = min(4000, max(720, height))
            for key in ("x", "y"):
                if geometry.get(key) is not None:
                    current[key] = int(geometry[key])
            self.update({"window": current})
        except (TypeError, ValueError):
            pass

    def save(self) -> None:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(self.path.suffix + ".tmp")
            temporary.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(temporary, self.path)
