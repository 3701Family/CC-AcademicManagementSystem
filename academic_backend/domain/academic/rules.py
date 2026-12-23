"""学业过程域纯规则：选课先修、成绩状态机与精确计算。"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from academic_backend.domain.rules import RuleResult

ENROLLMENT_STATUSES = ("enrolled", "dropped", "withdrawn", "completed")
GRADE_STATUSES = ("draft", "submitted", "locked", "published")
GRADE_CHANGE_STATUSES = ("pending", "approved", "rejected")

_ENROLLMENT_TRANSITIONS = {
    "enrolled": {"enrolled", "dropped", "withdrawn", "completed"},
    "dropped": {"dropped", "enrolled"},
    "withdrawn": {"withdrawn"},
    "completed": {"completed"},
}

_GRADE_TRANSITIONS = {
    "draft": {"draft", "submitted"},
    "submitted": {"submitted", "draft", "locked"},
    "locked": {"locked", "published"},
    "published": {"published"},
}

_PASS_SCORE = Decimal("60")
_SCORE_QUANTUM = Decimal("0.01")


def quantize_score(value: Decimal) -> Decimal:
    return value.quantize(_SCORE_QUANTUM, rounding=ROUND_HALF_UP)


def validate_score(value: Decimal, label: str = "成绩") -> RuleResult:
    if value < 0 or value > 100:
        return RuleResult.fail(f"{label}必须在 0-100 之间")
    return RuleResult.ok()


def compute_final_score(
    usual_score: Decimal,
    exam_score: Decimal,
    usual_weight_percent: int,
    exam_weight_percent: int,
) -> Decimal:
    usual = usual_score * Decimal(usual_weight_percent) / Decimal("100")
    exam = exam_score * Decimal(exam_weight_percent) / Decimal("100")
    return quantize_score(usual + exam)


def compute_grade_point(final_score: Decimal) -> Decimal:
    score = float(final_score)
    if score >= 90:
        return Decimal("4.00")
    if score >= 85:
        return Decimal("3.70")
    if score >= 82:
        return Decimal("3.30")
    if score >= 78:
        return Decimal("3.00")
    if score >= 75:
        return Decimal("2.70")
    if score >= 72:
        return Decimal("2.30")
    if score >= 68:
        return Decimal("2.00")
    if score >= 64:
        return Decimal("1.50")
    if score >= 60:
        return Decimal("1.00")
    return Decimal("0.00")


def is_passed(final_score: Decimal, pass_score: Decimal = _PASS_SCORE) -> bool:
    return final_score >= pass_score


def can_change_enrollment_status(current: str, target: str) -> RuleResult:
    if current not in _ENROLLMENT_TRANSITIONS:
        return RuleResult.fail("当前选课状态不合法")
    if target not in _ENROLLMENT_TRANSITIONS[current]:
        return RuleResult.fail(f"不能从 {current} 变更为 {target}")
    return RuleResult.ok()


def can_drop_enrollment(status: str) -> RuleResult:
    if status != "enrolled":
        return RuleResult.fail("只有已选课程可以退课")
    return RuleResult.ok()


def can_transition_grade(current: str, target: str) -> RuleResult:
    if current not in _GRADE_TRANSITIONS:
        return RuleResult.fail("当前成绩状态不合法")
    if target not in _GRADE_TRANSITIONS[current]:
        return RuleResult.fail(f"不能从 {current} 变更为 {target}")
    return RuleResult.ok()


def can_modify_grade(status: str) -> RuleResult:
    if status not in {"draft", "submitted"}:
        return RuleResult.fail("成绩已锁定或已发布，不能再直接修改")
    return RuleResult.ok()


def can_request_grade_change(grade_status: str, final_score: Decimal | None) -> RuleResult:
    if grade_status not in {"locked", "published"}:
        return RuleResult.fail("只有已锁定或已发布的成绩需要申请修改")
    if final_score is None:
        return RuleResult.fail("成绩尚未生成")
    return RuleResult.ok()


def can_review_grade_change(status: str) -> RuleResult:
    if status != "pending":
        return RuleResult.fail("成绩修改申请已处理")
    return RuleResult.ok()


def validate_grade_change(new_score: Decimal, reason: str) -> RuleResult:
    score_check = validate_score(new_score, "修改后成绩")
    if not score_check.allowed:
        return score_check
    if not reason or not reason.strip():
        return RuleResult.fail("成绩修改必须填写原因")
    return RuleResult.ok()


def prerequisites_satisfied(
    requirements: list[tuple[int, Decimal]],
    passed_scores: dict[int, Decimal],
) -> RuleResult:
    for course_id, min_score in requirements:
        score = passed_scores.get(course_id)
        if score is None:
            return RuleResult.fail(f"缺少先修课程 {course_id} 的合格成绩")
        if score < min_score:
            return RuleResult.fail(
                f"先修课程 {course_id} 成绩 {score} 低于要求 {min_score}"
            )
    return RuleResult.ok()


def capacity_available(enrolled_count: int, capacity: int) -> RuleResult:
    if enrolled_count >= capacity:
        return RuleResult.fail("课程容量已满")
    return RuleResult.ok()


def validate_evaluation_scores(
    teaching_score: int, content_score: int, workload_score: int
) -> RuleResult:
    for value in (teaching_score, content_score, workload_score):
        if value < 1 or value > 5:
            return RuleResult.fail("评价分值必须在 1-5 之间")
    return RuleResult.ok()


def can_evaluate(enrollment_status: str) -> RuleResult:
    if enrollment_status not in {"enrolled", "completed"}:
        return RuleResult.fail("只有已选或已完成的课程可以评价")
    return RuleResult.ok()
