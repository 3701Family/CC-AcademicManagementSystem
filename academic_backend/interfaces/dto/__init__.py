"""稳定数据结构（DTO）。"""

from academic_backend.interfaces.dto.common import (
    OperationResult,
    PageRequest,
    PageResult,
    SortDirection,
)
from academic_backend.interfaces.dto.serialize import Dto, to_primitive

__all__ = [
    "Dto",
    "OperationResult",
    "PageRequest",
    "PageResult",
    "SortDirection",
    "to_primitive",
]
