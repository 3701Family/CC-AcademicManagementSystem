"""项目内嵌资源的默认路径。"""

from __future__ import annotations

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WKGDB_HOME = PROJECT_ROOT / "vendor" / "wkgdb"
DEFAULT_WKGDB_SERVER_PATH = DEFAULT_WKGDB_HOME / "wkgdb-server.exe"
DEFAULT_WKGDB_DATA_DIR = PROJECT_ROOT / "runtime" / "wkgdb-data"
