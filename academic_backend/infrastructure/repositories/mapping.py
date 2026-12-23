"""数据库行到 Python 值的映射辅助。"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from typing import Any

_DATETIME_PATTERN = re.compile(
    r"^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})(?:\.(\d+))?(.*)$"
)


def to_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    return date.fromisoformat(str(value)[:10])


def to_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1]
    match = _DATETIME_PATTERN.match(text)
    if match:
        day, clock, fraction, rest = match.groups()
        normalized = f"{day}T{clock}"
        if fraction:
            normalized += "." + fraction[:6].ljust(6, "0")
        return datetime.fromisoformat(normalized + rest)
    return datetime.fromisoformat(text)


def to_decimal(value: Any) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value))


def to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).lower() in {"true", "1", "t", "yes"}


def to_int(value: Any) -> int | None:
    if value is None:
        return None
    return int(value)
