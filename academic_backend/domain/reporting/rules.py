"""报表与预警统一统计口径。"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from typing import Mapping

from academic_backend.config.dictionaries import DEFAULT_RULE_THRESHOLDS

ROOM_WEEKLY_SLOTS = 7 * 20

_SCORE_QUANTUM = Decimal("0.01")
_RATE_QUANTUM = Decimal("0.0001")


@dataclass(frozen=True)
class GradeBandCount:
    label: str
    min_score: Decimal
    max_score: Decimal
    count: int


@dataclass(frozen=True)
class ScoreSummary:
    count: int
    average_score: Decimal | None
    maximum_score: Decimal | None
    minimum_score: Decimal | None
    pass_rate: Decimal
    bands: tuple[GradeBandCount, ...]


def threshold(thresholds: Mapping[str, object], key: str) -> Decimal:
    value = thresholds.get(key, DEFAULT_RULE_THRESHOLDS.get(key, 0))
    return Decimal(str(value))


def quantize_score(value: Decimal) -> Decimal:
    return value.quantize(_SCORE_QUANTUM, rounding=ROUND_HALF_UP)


def quantize_rate(value: Decimal) -> Decimal:
    return value.quantize(_RATE_QUANTUM, rounding=ROUND_HALF_UP)


def band_definitions(thresholds: Mapping[str, object]) -> tuple[tuple[str, Decimal, Decimal], ...]:
    pass_score = threshold(thresholds, "pass_score")
    good_score = threshold(thresholds, "good_score")
    excellent_score = threshold(thresholds, "excellent_score")
    return (
        ("优秀", excellent_score, Decimal("100")),
        ("良好", good_score, excellent_score - Decimal("0.01")),
        ("及格", pass_score, good_score - Decimal("0.01")),
        ("不及格", Decimal("0"), pass_score - Decimal("0.01")),
    )


def summarize_scores(scores: list[Decimal], thresholds: Mapping[str, object]) -> ScoreSummary:
    if not scores:
        return ScoreSummary(
            count=0,
            average_score=None,
            maximum_score=None,
            minimum_score=None,
            pass_rate=Decimal("0.0000"),
            bands=tuple(
                GradeBandCount(label, low, high, 0)
                for label, low, high in band_definitions(thresholds)
            ),
        )
    pass_score = threshold(thresholds, "pass_score")
    total = sum(scores, Decimal("0"))
    average = quantize_score(total / Decimal(len(scores)))
    passed = sum(1 for score in scores if score >= pass_score)
    bands: list[GradeBandCount] = []
    for label, low, high in band_definitions(thresholds):
        count = sum(1 for score in scores if low <= score <= high)
        bands.append(GradeBandCount(label, low, high, count))
    return ScoreSummary(
        count=len(scores),
        average_score=average,
        maximum_score=max(scores),
        minimum_score=min(scores),
        pass_rate=quantize_rate(Decimal(passed) / Decimal(len(scores))),
        bands=tuple(bands),
    )


def warning_level(
    average_score: Decimal,
    failed_courses: int,
    thresholds: Mapping[str, object],
) -> str | None:
    average_warning = average_score < threshold(thresholds, "warning_average_score")
    failed_warning = failed_courses >= int(threshold(thresholds, "warning_failed_courses"))
    if average_warning and failed_warning:
        return "serious"
    if average_warning or failed_warning:
        return "warning"
    return None


def is_scholarship_candidate(
    average_score: Decimal,
    failed_courses: int,
    thresholds: Mapping[str, object],
) -> bool:
    return (
        average_score >= threshold(thresholds, "scholarship_min_average")
        and failed_courses == 0
    )


def saturation_rate(enrolled_count: int, capacity: int) -> Decimal:
    if capacity <= 0:
        return Decimal("0.0000")
    return quantize_rate(Decimal(enrolled_count) / Decimal(capacity))


def utilization_rate(scheduled_weekly_periods: int, weekly_slots: int = ROOM_WEEKLY_SLOTS) -> Decimal:
    if weekly_slots <= 0:
        return Decimal("0.0000")
    return quantize_rate(Decimal(scheduled_weekly_periods) / Decimal(weekly_slots))
