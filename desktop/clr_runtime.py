"""Make pythonnet's runtime assembly loadable from restrictive bundle folders.

.NET Framework refuses to load ``Python.Runtime.dll`` when the bundle sits on a
path carrying restrictive/remote-origin ACLs (observed on DSH workspace paths
and on Mark-of-the-Web archives). The packaged pywebview exe still behaves
normally for users who unpack to a normal folder, but copying the tiny runtime
assembly to the resolved writable application data directory makes startup
robust everywhere.
"""

from __future__ import annotations

import logging
import os
import shutil
from pathlib import Path

_LOGGER = logging.getLogger("desktop.clr")


def _runtime_base(app_data: Path | None) -> Path:
    if app_data is not None:
        return Path(app_data)
    local_app_data = os.environ.get("LOCALAPPDATA")
    base = Path(local_app_data) if local_app_data else Path(__file__).resolve().parents[1] / "runtime"
    return base / "AcademicManagementSystem"


def prepare_pythonnet_runtime(app_data: Path | None = None) -> None:
    if os.name != "nt":
        return
    try:
        import pythonnet
    except ImportError:
        return
    try:
        package_file = getattr(pythonnet, "__file__", None)
        if not package_file:
            return
        source_runtime = Path(package_file).resolve().parent / "runtime"
        source_dll = source_runtime / "Python.Runtime.dll"
        if not source_dll.is_file():
            return
        override = os.environ.get("ACADEMIC_PYTHONNET_RUNTIME_DIR", "").strip()
        if override:
            override_runtime = Path(override).expanduser().resolve()
            if (override_runtime / "Python.Runtime.dll").is_file():
                pythonnet.__file__ = str(override_runtime.parent / "__init__.py")
                _LOGGER.info("pythonnet runtime redirected to prepared directory %s", override_runtime)
                return
            _LOGGER.warning("ACADEMIC_PYTHONNET_RUNTIME_DIR does not contain Python.Runtime.dll: %s", override_runtime)
        package_dir = _runtime_base(app_data) / "runtime" / "pythonnet"
        target_runtime = package_dir / "runtime"
        target_runtime.mkdir(parents=True, exist_ok=True)
        (target_runtime / "Python.Runtime.dll").write_bytes(source_dll.read_bytes())
        # pythonnet computes ``Path(__file__).parent / "runtime"`` inside
        # pythonnet.load(). Point that attribute at the ACL-normal copy.
        pythonnet.__file__ = str(package_dir / "__init__.py")
        _LOGGER.info("pythonnet runtime redirected to %s", target_runtime)
    except Exception:
        _LOGGER.exception("unable to prepare pythonnet runtime redirect; continuing with bundled path")


def _copy_tree_files(source: Path, target: Path) -> None:
    for item in source.rglob("*"):
        if not item.is_file():
            continue
        destination = target / item.relative_to(source)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(item.read_bytes())


def prepare_webview_runtime(app_data: Path | None = None) -> None:
    """Load WebView2 interop assemblies and JS assets from an ACL-normal copy."""
    if os.name != "nt":
        return
    try:
        import webview
        import webview.util as webview_util

        source = Path(webview.__file__).resolve().parent
        base = _runtime_base(app_data) / "runtime" / "webview-shadow"
        override = os.environ.get("ACADEMIC_WEBVIEW_RUNTIME_DIR", "").strip()
        if override:
            candidate = Path(override).expanduser().resolve()
            if (candidate / "lib" / "Microsoft.Web.WebView2.Core.dll").is_file() and (candidate / "js").is_dir():
                webview_util.__file__ = str(candidate / "util.py")
                _LOGGER.info("pywebview assets redirected to prepared directory %s", candidate)
                return
            _LOGGER.warning("ACADEMIC_WEBVIEW_RUNTIME_DIR is not a complete pywebview asset directory: %s", candidate)
        target = base
        target.mkdir(parents=True, exist_ok=True)
        _copy_tree_files(source / "lib", target / "lib")
        _copy_tree_files(source / "js", target / "js")
        # util.interop_dll_path() and inject_pywebview() both derive their
        # locations from util.__file__. Point that attribute at the copied tree.
        webview_util.__file__ = str(target / "util.py")
        _LOGGER.info("pywebview assets redirected to %s", target)
    except Exception:
        _LOGGER.exception("unable to prepare pywebview asset redirect; continuing with bundled path")
