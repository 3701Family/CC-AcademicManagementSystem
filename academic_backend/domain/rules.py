"""领域规则公共结果类型。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RuleResult:
    allowed: bool
    reason: str = ""

    @classmethod
    def ok(cls) -> "RuleResult":
        return cls(True)

    @classmethod
    def fail(cls, reason: str) -> "RuleResult":
        return cls(False, reason)
