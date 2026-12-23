"""组织与人员域纯规则。"""

from __future__ import annotations

import re

from academic_backend.domain.rules import RuleResult

CODE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{1,49}$")
NUMBER_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,50}$")

STUDY_STATUSES = ("active", "suspended", "leave", "graduated", "withdrawn")
_STATUS_TRANSITIONS = {
    "active": {"active", "suspended", "leave", "graduated", "withdrawn"},
    "suspended": {"active", "withdrawn", "leave"},
    "leave": {"active", "withdrawn"},
    "graduated": {"graduated"},
    "withdrawn": {"withdrawn"},
}


def validate_code(raw: str, label: str = "编码") -> RuleResult:
    if not raw or not isinstance(raw, str):
        return RuleResult.fail(f"{label}不能为空")
    if not CODE_PATTERN.fullmatch(raw.strip()):
        return RuleResult.fail(f"{label}需为 2-50 位字母、数字、下划线、点或短横线")
    return RuleResult.ok()


def validate_number(raw: str, label: str = "编号") -> RuleResult:
    if not raw or not isinstance(raw, str):
        return RuleResult.fail(f"{label}不能为空")
    if not NUMBER_PATTERN.fullmatch(raw.strip()):
        return RuleResult.fail(f"{label}格式不合法")
    return RuleResult.ok()


def validate_years(start_year: int, end_year: int | None, duration_years: int) -> RuleResult:
    if start_year < 1900 or start_year > 2200:
        return RuleResult.fail("年份不合法")
    if duration_years < 2 or duration_years > 8:
        return RuleResult.fail("学制必须在 2-8 年之间")
    if end_year is not None:
        if end_year != start_year + duration_years:
            return RuleResult.fail("预计毕业年份与入学年份/学制不匹配")
    return RuleResult.ok()


def can_change_study_status(current: str, target: str) -> RuleResult:
    if target not in STUDY_STATUSES:
        return RuleResult.fail("学籍状态不合法")
    if current not in _STATUS_TRANSITIONS:
        return RuleResult.fail("当前学籍状态不合法")
    if target not in _STATUS_TRANSITIONS[current]:
        return RuleResult.fail(f"不能从 {current} 变更为 {target}")
    return RuleResult.ok()


def validate_membership_target(student_status: str, class_status: str) -> RuleResult:
    if student_status != "active":
        return RuleResult.fail("非在读学生不能变更班级归属")
    if class_status != "active":
        return RuleResult.fail("目标班级不可用")
    return RuleResult.ok()


def validate_counselor_assignment(counselor_status: str, class_status: str) -> RuleResult:
    if counselor_status != "active":
        return RuleResult.fail("辅导员不可用")
    if class_status != "active":
        return RuleResult.fail("班级不可用")
    return RuleResult.ok()
