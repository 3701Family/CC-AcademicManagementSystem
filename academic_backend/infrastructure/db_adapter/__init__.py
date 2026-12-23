"""WKGDB HTTP 数据库适配器。"""

from academic_backend.infrastructure.db_adapter.client import (
    DbColumn,
    DbHealth,
    DbResult,
    DbSessionInfo,
    WkgDbClient,
    encode_param,
)
from academic_backend.infrastructure.db_adapter.errors import (
    DbHttpError,
    DbSessionExpiredError,
    translate_db_error,
)

__all__ = [
    "DbColumn",
    "DbHealth",
    "DbHttpError",
    "DbResult",
    "DbSessionExpiredError",
    "DbSessionInfo",
    "WkgDbClient",
    "encode_param",
    "translate_db_error",
]
