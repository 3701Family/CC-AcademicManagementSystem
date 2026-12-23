"""Make pythonnet's runtime assembly loadable from restrictive bundle folders.

.NET Framework refuses to load ``Python.Runtime.dll`` when the bundle sits on a
path carrying restrictive/remote-origin ACLs (observed on DSH workspace paths
and on Mark-of-the-Web archives). The packaged pywebview exe still behaves
normally for users who unpack to a normal folder, but copying the tiny runtime
assembly to the resolved writable application data directory makes startup
robust everywhere.
"""

from __future__ import annotations

import hashlib
import logging
import os
import subprocess
import sys
import tempfile
import shutil
import traceback
from pathlib import Path

from desktop import APP_NAME

_LOGGER = logging.getLogger("desktop.clr")

_PROBE_FLAG = "ACADEMIC_PYTHONNET_PROBE"
_RUNTIME_ROOT_ENV = "ACADEMIC_DESKTOP_RUNTIME_ROOT"
_READY_FILE = ".academic-pythonnet-ready"
_PYTHONNET_FILES = ("Python.Runtime.dll", "Python.Runtime.deps.json", "Python.Runtime.xml")


def _runtime_base(app_data: Path | None) -> Path:
    selected = os.environ.get(_RUNTIME_ROOT_ENV, "").strip()
    if selected:
        return Path(selected)
    if app_data is not None:
        return Path(app_data)
    local_app_data = os.environ.get("LOCALAPPDATA")
    base = Path(local_app_data) if local_app_data else Path(__file__).resolve().parents[1] / "runtime"
    return base / "AcademicManagementSystem"


def _pythonnet_source_runtime() -> Path | None:
    try:
        import pythonnet
    except ImportError:
        return None
    package_file = getattr(pythonnet, "__file__", None)
    if not package_file:
        return None
    runtime_dir = Path(package_file).resolve().parent / "runtime"
    if (runtime_dir / "Python.Runtime.dll").is_file():
        return runtime_dir
    return None


def _candidate_runtime_roots(app_data: Path | None) -> list[Path]:
    roots: list[Path] = []

    def add(candidate: Path | None) -> None:
        if candidate is None:
            return
        try:
            normalized = Path(candidate).expanduser().resolve()
        except (OSError, RuntimeError):
            return
        if normalized not in roots:
            roots.append(normalized)

    add(Path(app_data) if app_data is not None else None)
    public_dir = os.environ.get("PUBLIC")
    if public_dir:
        add(Path(public_dir) / "Documents" / APP_NAME)
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        add(Path(local_app_data) / APP_NAME)
    try:
        add(Path.home() / APP_NAME)
    except RuntimeError:
        pass
    try:
        add(Path(tempfile.gettempdir()) / APP_NAME)
    except (OSError, RuntimeError):
        pass
    program_data = os.environ.get("PROGRAMDATA")
    if program_data:
        add(Path(program_data) / APP_NAME)
    if getattr(sys, "frozen", False):
        try:
            add(Path(sys.executable).resolve().parent / "runtime-shadow")
        except OSError:
            pass
    system_root = os.environ.get("SystemRoot") or r"C:\Windows"
    add(Path(system_root) / "Temp" / APP_NAME)
    return roots


def is_pythonnet_probe() -> bool:
    return os.environ.get(_PROBE_FLAG) == "1"


def _clear_zone_identifier(path: Path) -> None:
    """Best-effort removal of Mark-of-the-Web so .NET accepts the DLL."""
    if os.name != "nt":
        return
    try:
        import ctypes

        ctypes.windll.kernel32.DeleteFileW(str(path) + ":Zone.Identifier")
    except Exception:
        pass


def run_pythonnet_probe() -> int:
    """Child-process entry: exit 0 only when pythonnet really loads."""
    try:
        prepare_pythonnet_runtime()
        import clr  # noqa: F401
        return 0
    except Exception:
        runtime_dir = os.environ.get("ACADEMIC_PYTHONNET_RUNTIME_DIR", "")
        if runtime_dir:
            try:
                (Path(runtime_dir) / "probe-error.txt").write_text(traceback.format_exc(), encoding="utf-8")
            except OSError:
                pass
        return 1


def select_desktop_runtime(app_data: Path | None = None) -> None:
    """Pick a directory from which .NET can actually load pythonnet.

    Some Windows installations reject ``Assembly.LoadFrom`` for specific
    folders (ACL/remote-origin restrictions), even when the file can be copied
    there. A probe subprocess verifies the real loader, not just write access.
    """
    if os.name != "nt" or not getattr(sys, "frozen", False):
        return
    if os.environ.get(_RUNTIME_ROOT_ENV) or os.environ.get("ACADEMIC_PYTHONNET_RUNTIME_DIR") or os.environ.get("ACADEMIC_WEBVIEW_RUNTIME_DIR"):
        return
    source_runtime = _pythonnet_source_runtime()
    if source_runtime is None:
        return
    try:
        digest = hashlib.sha256((source_runtime / "Python.Runtime.dll").read_bytes()).hexdigest()
    except OSError:
        return
    failures: list[str] = []
    # First try the untouched bundled runtime. On normal Windows installs this
    # works and avoids copying anything at all; a copy is only needed on hosts
    # whose original bundle location is rejected by .NET.
    try:
        env = os.environ.copy()
        env["ACADEMIC_PYTHONNET_RUNTIME_DIR"] = str(source_runtime)
        env[_PROBE_FLAG] = "1"
        env.pop(_RUNTIME_ROOT_ENV, None)
        env["PYTHONNET_RUNTIME"] = "netfx"
        result = subprocess.run(
            [sys.executable],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=25,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode == 0:
            os.environ["ACADEMIC_PYTHONNET_RUNTIME_DIR"] = str(source_runtime)
            try:
                import webview

                webview_root = Path(webview.__file__).resolve().parent
                if (webview_root / "lib" / "Microsoft.Web.WebView2.Core.dll").is_file() and (webview_root / "js").is_dir():
                    os.environ["ACADEMIC_WEBVIEW_RUNTIME_DIR"] = str(webview_root)
            except Exception:
                _LOGGER.exception("unable to expose bundled pywebview assets to the runtime probe")
            _LOGGER.info("using bundled pythonnet runtime at %s", source_runtime)
            return
        failures.append(f"bundled {source_runtime}: exit={result.returncode}")
    except Exception as error:
        failures.append(f"bundled {source_runtime}: {type(error).__name__}: {error}")
    for root in _candidate_runtime_roots(app_data):
        runtime_dir = root / "runtime" / "pythonnet" / "runtime"
        ready_file = runtime_dir / _READY_FILE
        try:
            if (runtime_dir / "Python.Runtime.dll").is_file() and ready_file.is_file() and ready_file.read_text(encoding="utf-8").strip() == digest:
                os.environ[_RUNTIME_ROOT_ENV] = str(root)
                _LOGGER.info("using previously verified pythonnet runtime root %s", root)
                return
            runtime_dir.mkdir(parents=True, exist_ok=True)
            for name in _PYTHONNET_FILES:
                source = source_runtime / name
                if source.is_file():
                    target = runtime_dir / name
                    target.write_bytes(source.read_bytes())
                    _clear_zone_identifier(target)
            env = os.environ.copy()
            env["ACADEMIC_PYTHONNET_RUNTIME_DIR"] = str(runtime_dir)
            env[_PROBE_FLAG] = "1"
            env.pop(_RUNTIME_ROOT_ENV, None)
            env["PYTHONNET_RUNTIME"] = "netfx"
            result = subprocess.run(
                [sys.executable],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=25,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if result.returncode == 0:
                ready_file.write_text(digest, encoding="utf-8")
                os.environ[_RUNTIME_ROOT_ENV] = str(root)
                _LOGGER.info("pythonnet runtime probe succeeded at %s", runtime_dir)
                return
            error_file = runtime_dir / "probe-error.txt"
            detail = error_file.read_text(encoding="utf-8", errors="replace").splitlines()
            failures.append(f"{runtime_dir} exit={result.returncode} {detail[-1] if detail else ''}"[:500])
            try:
                error_file.unlink()
            except OSError:
                pass
        except Exception as error:
            failures.append(f"{root}: {type(error).__name__}: {error}"[:500])
    _LOGGER.warning("unable to find a loadable pythonnet runtime location; tried: %s", " | ".join(failures))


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
