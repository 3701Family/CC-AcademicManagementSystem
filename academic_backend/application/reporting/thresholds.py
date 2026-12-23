"""规则阈值读取与短时缓存。"""

from __future__ import annotations

from decimal import Decimal

from academic_backend.config.dictionaries import DEFAULT_RULE_THRESHOLDS
from academic_backend.infrastructure.cache import TTLCache
from academic_backend.infrastructure.unit_of_work import UnitOfWork


class RuleThresholdProvider:
    def __init__(self, ttl_seconds: float = 30.0) -> None:
        self._cache = TTLCache(ttl_seconds)
        self._key = "rule_thresholds"

    def resolve(self, uow: UnitOfWork) -> dict[str, Decimal]:
        cached = self._cache.get(self._key)
        if cached is not None:
            return dict(cached)
        thresholds: dict[str, Decimal] = {
            key: Decimal(str(value)) for key, value in DEFAULT_RULE_THRESHOLDS.items()
        }
        for row in uow.query("SELECT rule_key, numeric_value FROM rule_threshold"):
            thresholds[str(row["rule_key"])] = Decimal(str(row["numeric_value"]))
        self._cache.set(self._key, thresholds)
        return dict(thresholds)

    def invalidate(self) -> None:
        self._cache.invalidate(self._key)
