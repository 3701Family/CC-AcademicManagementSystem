"""教学资源域纯规则：学期窗口、排课冲突、教学班状态与权重。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from academic_backend.domain.rules import RuleResult

SEMESTER_STATUSES = ("planned", "active", "closed", "archived")
OFFERING_STATUSES = ("draft", "open", "closed", "finished", "cancelled")
TEACHING_ROLES = ("lecturer", "assistant", "coordinator")

_SEMESTER_TRANSITIONS = {
    "planned": {"planned", "active"},
    "active": {"active", "closed"},
    "closed": {"closed", "archived"},
    "archived": {"archived"},
}

_OFFERING_TRANSITIONS = {
    "draft": {"draft", "open", "cancelled"},
    "open": {"open", "closed", "cancelled"},
    "closed": {"closed", "finished"},
    "finished": {"finished"},
    "cancelled": {"cancelled"},
}


def validate_credits(value: Decimal) -> RuleResult:
    if value <= 0:
        return RuleResult.fail("学分必须大于 0")
    if value > 30:
        return RuleResult.fail("学分不能超过 30")
    return RuleResult.ok()


def validate_hours(hours: int) -> RuleResult:
    if hours <= 0 or hours > 2000:
        return RuleResult.fail("学时必须在 1-2000 之间")
    return RuleResult.ok()


def validate_semester_dates(
    *,
    start_date: date,
    end_date: date,
    selection_start: date | None,
    selection_end: date | None,
    grade_entry_start: date | None,
    grade_entry_end: date | None,
) -> RuleResult:
    if end_date < start_date:
        return RuleResult.fail("学期结束日期不能早于开始日期")
    if (selection_start is None) != (selection_end is None):
        return RuleResult.fail("选课开始/结束日期必须同时提供")
    if selection_start and selection_end and selection_end < selection_start:
        return RuleResult.fail("选课结束日期不能早于开始日期")
    if selection_start and selection_start > end_date:
        return RuleResult.fail("选课开始日期不能晚于学期结束日期")
    if (grade_entry_start is None) != (grade_entry_end is None):
        return RuleResult.fail("成绩录入开始/结束日期必须同时提供")
    if grade_entry_start and grade_entry_end and grade_entry_end < grade_entry_start:
        return RuleResult.fail("成绩录入结束日期不能早于开始日期")
    if grade_entry_start and grade_entry_start < start_date:
        return RuleResult.fail("成绩录入开始日期不能早于学期开始日期")
    return RuleResult.ok()


def can_change_semester_status(current: str, target: str) -> RuleResult:
    if current not in _SEMESTER_TRANSITIONS:
        return RuleResult.fail("当前学期状态不合法")
    if target not in _SEMESTER_TRANSITIONS[current]:
        return RuleResult.fail(f"不能从 {current} 变更为 {target}")
    return RuleResult.ok()


def can_change_offering_status(current: str, target: str) -> RuleResult:
    if current not in _OFFERING_TRANSITIONS:
        return RuleResult.fail("当前开课状态不合法")
    if target not in _OFFERING_TRANSITIONS[current]:
        return RuleResult.fail(f"不能从 {current} 变更为 {target}")
    return RuleResult.ok()


def is_selection_open(semester_status: str, semester: dict[str, object], on_date: date) -> bool:
    if semester_status != "active":
        return False
    selection_start = semester.get("selection_start")
    selection_end = semester.get("selection_end")
    if selection_start and selection_end:
        return selection_start <= on_date <= selection_end
    start_date = semester.get("start_date")
    end_date = semester.get("end_date")
    if start_date and end_date:
        return start_date <= on_date <= end_date
    return False


def is_evaluation_open(semester_status: str, semester_start: date, on_date: date) -> bool:
    return semester_status in {"active", "closed"} and on_date >= semester_start


def validate_offering(
    *,
    capacity: int,
    min_students: int,
    usual_weight_percent: int,
    exam_weight_percent: int,
) -> RuleResult:
    if capacity <= 0:
        return RuleResult.fail("教学班容量必须大于 0")
    if min_students < 0 or min_students > capacity:
        return RuleResult.fail("最低开班人数必须在 0 与容量之间")
    if not (0 <= usual_weight_percent <= 100 and 0 <= exam_weight_percent <= 100):
        return RuleResult.fail("成绩权重必须在 0-100 之间")
    if usual_weight_percent + exam_weight_percent != 100:
        return RuleResult.fail("平时成绩与考试成绩权重之和必须为 100")
    return RuleResult.ok()


def validate_schedule(
    *,
    weekday: int,
    start_period: int,
    end_period: int,
    start_week: int,
    end_week: int,
) -> RuleResult:
    if not 1 <= weekday <= 7:
        return RuleResult.fail("星期必须在 1-7 之间")
    if not 1 <= start_period <= 20 or not 1 <= end_period <= 20:
        return RuleResult.fail("节次必须在 1-20 之间")
    if end_period < start_period:
        return RuleResult.fail("结束节次不能早于开始节次")
    if not 1 <= start_week <= 30 or not 1 <= end_week <= 30:
        return RuleResult.fail("周次必须在 1-30 之间")
    if end_week < start_week:
        return RuleResult.fail("结束周次不能早于开始周次")
    return RuleResult.ok()


def schedules_conflict(
    *,
    weekday_a: int,
    start_period_a: int,
    end_period_a: int,
    start_week_a: int,
    end_week_a: int,
    weekday_b: int,
    start_period_b: int,
    end_period_b: int,
    start_week_b: int,
    end_week_b: int,
) -> RuleResult:
    if weekday_a != weekday_b:
        return RuleResult.ok()
    periods_overlap = start_period_a <= end_period_b and start_period_b <= end_period_a
    weeks_overlap = start_week_a <= end_week_b and start_week_b <= end_week_a
    if periods_overlap and weeks_overlap:
        return RuleResult.fail("排课时间冲突")
    return RuleResult.ok()
