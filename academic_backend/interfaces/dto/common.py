"""通用 DTO：分页、排序、操作结果。"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Generic, TypeVar

from academic_backend.interfaces.dto.serialize import Dto

T = TypeVar("T")


class SortDirection(str, Enum):
    ASC = "asc"
    DESC = "desc"


@dataclass(frozen=True)
class PageRequest(Dto):
    page: int = 1
    page_size: int = 20

    def __post_init__(self) -> None:
        if self.page < 1:
            raise ValueError("page 必须大于等于 1")
        if self.page_size < 1:
            raise ValueError("page_size 必须大于等于 1")

    def validate_max_size(self, max_page_size: int) -> "PageRequest":
        if self.page_size > max_page_size:
            raise ValueError(f"page_size 不能超过 {max_page_size}")
        return self

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        return self.page_size


@dataclass(frozen=True)
class PageResult(Dto, Generic[T]):
    items: tuple[T, ...]
    total: int
    page: int
    page_size: int

    @classmethod
    def of(cls, items: list[T], total: int, page: PageRequest) -> "PageResult[T]":
        return cls(items=tuple(items), total=total, page=page.page, page_size=page.page_size)


@dataclass(frozen=True)
class OperationResult(Dto):
    operation: str
    resource_type: str
    resource_id: str | int | None
    status: str
    audit_id: int | None = None
    message: str = ""
    data: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "OperationResult":
        return cls(
            operation=str(payload.get("operation", "")),
            resource_type=str(payload.get("resource_type", "")),
            resource_id=payload.get("resource_id"),
            status=str(payload.get("status", "")),
            audit_id=payload.get("audit_id"),
            message=str(payload.get("message", "")),
            data=dict(payload.get("data") or {}),
        )
