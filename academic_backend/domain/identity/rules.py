"""身份域纯规则：用户名/口令/角色编码、审批状态机与账号保护。"""

from __future__ import annotations

import re

from academic_backend.domain.rules import RuleResult

USERNAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_.-]{2,49}$")
ROLE_CODE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,49}$")
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128

STATUS_ACTIVE = "active"
STATUS_DISABLED = "disabled"
REQUEST_PENDING = "pending"
REQUEST_APPROVED = "approved"
REQUEST_REJECTED = "rejected"


def normalize_username(raw: str) -> str:
    return raw.strip().lower()


def normalize_role_code(raw: str) -> str:
    return raw.strip().lower()


def validate_username(raw: str) -> RuleResult:
    if not raw or not isinstance(raw, str):
        return RuleResult.fail("用户名不能为空")
    if not USERNAME_PATTERN.fullmatch(raw.strip().lower()):
        return RuleResult.fail("用户名需为 3-50 位小写字母、数字、下划线、点或短横线")
    return RuleResult.ok()


def validate_role_code(raw: str) -> RuleResult:
    if not raw or not isinstance(raw, str):
        return RuleResult.fail("角色编码不能为空")
    if not ROLE_CODE_PATTERN.fullmatch(raw.strip().lower()):
        return RuleResult.fail("角色编码需为 2-50 位小写字母、数字或下划线")
    return RuleResult.ok()


def validate_password(raw: str) -> RuleResult:
    if not raw or not isinstance(raw, str):
        return RuleResult.fail("口令不能为空")
    if len(raw) < MIN_PASSWORD_LENGTH:
        return RuleResult.fail(f"口令长度不能少于 {MIN_PASSWORD_LENGTH} 位")
    if len(raw) > MAX_PASSWORD_LENGTH:
        return RuleResult.fail(f"口令长度不能超过 {MAX_PASSWORD_LENGTH} 位")
    if not any(ch.isalpha() for ch in raw):
        return RuleResult.fail("口令必须包含字母")
    if not any(ch.isdigit() for ch in raw):
        return RuleResult.fail("口令必须包含数字")
    return RuleResult.ok()


def can_login(account_status: str, person_status: str) -> RuleResult:
    if account_status != STATUS_ACTIVE:
        return RuleResult.fail("账号不可用")
    if person_status != STATUS_ACTIVE:
        return RuleResult.fail("人员状态不可用")
    return RuleResult.ok()


def can_review_request(current_status: str) -> RuleResult:
    if current_status != REQUEST_PENDING:
        return RuleResult.fail("申请已处理，不能重复审核")
    return RuleResult.ok()


def can_disable_account(
    *,
    is_self: bool,
    target_is_admin: bool,
    active_admin_count: int,
) -> RuleResult:
    if is_self:
        return RuleResult.fail("不能禁用当前登录账号")
    if target_is_admin and active_admin_count <= 1:
        return RuleResult.fail("不能禁用最后一个有效管理员")
    return RuleResult.ok()


def can_modify_role_permissions(role_code: str) -> RuleResult:
    if role_code == "admin":
        return RuleResult.fail("内置管理员角色的权限不可修改")
    return RuleResult.ok()
