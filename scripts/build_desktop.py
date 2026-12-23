"""Build the unified, frontend-only and backend-only Windows executables.

Usage (from the repository root):
    python -m scripts.build_desktop

The three onedir distributions are written under ``build/``:
    build/AcademicManagementSystem/AcademicManagementSystem.exe  - pywebview + frontend + HTTP gateway + WKGDB
    build/AcademicFrontend/AcademicFrontend.exe                  - pywebview + frontend assets only
    build/AcademicBackend/AcademicBackend.exe                    - HTTP gateway + backend + WKGDB

Distribute each folder as a whole (its _internal directory must stay next to the exe).
"""

from __future__ import annotations

import hashlib
import shutil
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD_DIR = ROOT / "build"
WORK_DIR = BUILD_DIR / "_work"
SPEC_DIR = BUILD_DIR / "_spec"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _pythonnet_hook_dir() -> Path | None:
    import pythonnet

    candidate = Path(pythonnet.__file__).resolve().parent / "_pyinstaller"
    return candidate if candidate.is_dir() else None


def _make_wkgdb_bundle() -> Path:
    """Zip the exact vendor/wkgdb tree so PyInstaller treats it as data.

    Keeping the WKGDB runtime as one zip avoids name collisions between its
    private Python/OpenSSL DLLs and the host Python runtime used by the exe.
    The desktop runtime extracts this zip to the application data directory.
    """
    source = ROOT / "vendor" / "wkgdb"
    assets = WORK_DIR / "_assets"
    assets.mkdir(parents=True, exist_ok=True)
    archive = assets / "wkgdb-bundle.zip"
    files = 0
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zip_file:
        for path in sorted(source.rglob("*")):
            if not path.is_file():
                continue
            if "__pycache__" in path.parts or path.suffix.lower() == ".pyc":
                continue
            zip_file.write(path, path.relative_to(source).as_posix())
            files += 1
    print(f"WKGDB bundle: {files} files · {archive.stat().st_size / 1024 / 1024:.1f} MB · {archive}", flush=True)
    return archive


def _build(name: str, entry: Path, *, windowed: bool, datas: list[tuple[Path, str]], webview: bool) -> Path:
    from PyInstaller.__main__ import run

    dist_path = BUILD_DIR
    work_path = WORK_DIR / name
    spec_path = SPEC_DIR
    args: list[str] = [
        str(entry),
        "--noconfirm",
        "--clean",
        # Use onedir rather than onefile: no bootloader self-extraction to the
        # system temp directory is needed, so the build starts in restricted
        # temp environments and launches faster. Distribute the whole folder.
        "--onedir",
        "--name",
        name,
        "--distpath",
        str(dist_path),
        "--workpath",
        str(work_path),
        "--specpath",
        str(spec_path),
        "--paths",
        str(ROOT),
    ]
    if windowed:
        args.append("--windowed")
    for source, destination in datas:
        args.extend(["--add-data", f"{source}{';' if sys.platform == 'win32' else ':'}{destination}"])
    if webview:
        args.extend(
            [
                "--hidden-import",
                "clr",
                "--hidden-import",
                "webview.platforms.edgechromium",
                "--hidden-import",
                "webview.platforms.winforms",
                "--hidden-import",
                "webview.platforms.win32",
            ]
        )
        hook_dir = _pythonnet_hook_dir()
        if hook_dir is not None:
            args.extend(["--additional-hooks-dir", str(hook_dir)])
    print(f"\n=== Building {name} ===", flush=True)
    started = time.time()
    run(args)
    artifact = dist_path / name / f"{name}.exe"
    if not artifact.is_file():
        raise RuntimeError(f"PyInstaller did not produce {artifact}")
    folder_bytes = sum(item.stat().st_size for item in artifact.parent.rglob("*") if item.is_file())
    print(f"Built {artifact} in {time.time() - started:.1f}s · folder {folder_bytes / 1024 / 1024:.1f} MB", flush=True)
    return artifact


def main() -> int:
    if not (ROOT / "frontend" / "index.html").is_file() or not (ROOT / "vendor" / "wkgdb" / "wkgdb-server.exe").is_file():
        print("Run this script from the repository checkout; frontend assets or vendor/wkgdb are missing.", file=sys.stderr)
        return 2
    # Only remove previous build products for these names, keeping unrelated
    # files a user may have placed in build/ untouched.
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    SPEC_DIR.mkdir(parents=True, exist_ok=True)
    for name in ("AcademicManagementSystem", "AcademicFrontend", "AcademicBackend"):
        old = BUILD_DIR / f"{name}.exe"
        if old.exists():
            old.unlink()
        old_dir = BUILD_DIR / name
        if old_dir.is_dir():
            shutil.rmtree(old_dir)
    wkgdb_bundle = _make_wkgdb_bundle()
    artifacts = [
        _build(
            "AcademicManagementSystem",
            ROOT / "desktop" / "main.py",
            windowed=True,
            datas=[(ROOT / "frontend", "frontend"), (wkgdb_bundle, "vendor")],
            webview=True,
        ),
        _build(
            "AcademicFrontend",
            ROOT / "desktop" / "frontend_main.py",
            windowed=True,
            datas=[(ROOT / "frontend", "frontend")],
            webview=True,
        ),
        _build(
            "AcademicBackend",
            ROOT / "desktop" / "backend_main.py",
            windowed=False,
            datas=[(wkgdb_bundle, "vendor")],
            webview=False,
        ),
    ]
    print("\n=== Build results ===", flush=True)
    for artifact in artifacts:
        folder_bytes = sum(item.stat().st_size for item in artifact.parent.rglob("*") if item.is_file())
        print(f"{artifact}\t{folder_bytes} bytes total\t{_sha256(artifact)} sha256 of exe", flush=True)
    print(f"Output directory: {BUILD_DIR}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
