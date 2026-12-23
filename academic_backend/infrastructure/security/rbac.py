"""RBAC：权限目录、内置角色、鉴权主体与默认数据初始化。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable

from academic_backend.infrastructure.unit_of_work import UnitOfWork
from academic_backend.interfaces.errors import PermissionDeniedError


class PermissionCode:
    ADMIN_ALL = "admin.all"

    PERSON_MANAGE = "identity.person.manage"
    ACCOUNT_MANAGE = "identity.account.manage"
    ROLE_MANAGE = "identity.role.manage"
    REQUEST_REVIEW = "identity.request.review"
    AUDIT_READ = "identity.audit.read"

    COLLEGE_MANAGE = "org.college.manage"
    MAJOR_MANAGE = "org.major.manage"
    CLASS_MANAGE = "org.class.manage"
    STUDENT_MANAGE = "org.student.manage"
    COUNSELOR_MANAGE = "org.counselor.manage"
    TEACHER_MANAGE = "org.teacher.manage"

    COURSE_MANAGE = "teaching.course.manage"
    SEMESTER_MANAGE = "teaching.semester.manage"
    CLASSROOM_MANAGE = "teaching.classroom.manage"
    OFFERING_MANAGE = "teaching.offering.manage"
    SCHEDULE_MANAGE = "teaching.schedule.manage"
    OFFERING_TEACHER_MANAGE = "teaching.offering_teacher.manage"

    STUDENT_SELF = "student.self"
    TEACHER_SELF = "teacher.self"
    COUNSELOR_SELF = "counselor.self"
    ENROLLMENT_SELF = "academic.enrollment.self"
    GRADE_SELF = "academic.grade.self"
    EVALUATION_SELF = "academic.evaluation.self"
    GRADE_ENTER = "academic.grade.enter"
    GRADE_CHANGE_REQUEST = "academic.grade.change.request"
    GRADE_REVIEW = "academic.grade.review"
    GRADE_LOCK = "academic.grade.lock"
    GRADE_PUBLISH = "academic.grade.publish"
    ROSTER_VIEW = "academic.roster.view"
    WARNING_VIEW = "academic.warning.view"

    REPORTING_VIEW = "reporting.view"
    REPORTING_CLASS_VIEW = "reporting.class.view"
    REPORTING_EXPORT = "reporting.export"

    CONFIG_MANAGE = "system.config.manage"
    BACKUP_MANAGE = "system.backup.manage"
    CLEANUP_MANAGE = "system.cleanup.manage"
    HEALTH_VIEW = "system.health.view"
    EXPORT_MANAGE = "system.export.manage"


@dataclass(frozen=True)
class PermissionDefinition:
    code: str
    name: str
    module: str
    description: str = ""


@dataclass(frozen=True)
class RoleDefinition:
    role_code: str
    role_name: str
    description: str
    permissions: tuple[str, ...]


PERMISSION_DEFINITIONS: tuple[PermissionDefinition, ...] = (
    PermissionDefinition(PermissionCode.ADMIN_ALL, "超级管理员", "system", "拥有全部权限"),
    PermissionDefinition(PermissionCode.PERSON_MANAGE, "人员档案管理", "identity"),
    PermissionDefinition(PermissionCode.ACCOUNT_MANAGE, "账号管理", "identity"),
    PermissionDefinition(PermissionCode.ROLE_MANAGE, "角色与授权管理", "identity"),
    PermissionDefinition(PermissionCode.REQUEST_REVIEW, "申请审核", "identity"),
    PermissionDefinition(PermissionCode.AUDIT_READ, "审计查询", "identity"),
    PermissionDefinition(PermissionCode.COLLEGE_MANAGE, "学院管理", "organization"),
    PermissionDefinition(PermissionCode.MAJOR_MANAGE, "专业管理", "organization"),
    PermissionDefinition(PermissionCode.CLASS_MANAGE, "班级管理", "organization"),
    PermissionDefinition(PermissionCode.STUDENT_MANAGE, "学生管理", "organization"),
    PermissionDefinition(PermissionCode.COUNSELOR_MANAGE, "辅导员管理", "organization"),
    PermissionDefinition(PermissionCode.TEACHER_MANAGE, "教师管理", "organization"),
    PermissionDefinition(PermissionCode.COURSE_MANAGE, "课程管理", "teaching"),
    PermissionDefinition(PermissionCode.SEMESTER_MANAGE, "学期管理", "teaching"),
    PermissionDefinition(PermissionCode.CLASSROOM_MANAGE, "教室管理", "teaching"),
    PermissionDefinition(PermissionCode.OFFERING_MANAGE, "开课教学班管理", "teaching"),
    PermissionDefinition(PermissionCode.SCHEDULE_MANAGE, "排课管理", "teaching"),
    PermissionDefinition(PermissionCode.OFFERING_TEACHER_MANAGE, "教学班教师聘任", "teaching"),
    PermissionDefinition(PermissionCode.STUDENT_SELF, "学生本人接口", "student"),
    PermissionDefinition(PermissionCode.TEACHER_SELF, "教师本人接口", "teacher"),
    PermissionDefinition(PermissionCode.COUNSELOR_SELF, "辅导员本人接口", "counselor"),
    PermissionDefinition(PermissionCode.ENROLLMENT_SELF, "本人选退课", "academic"),
    PermissionDefinition(PermissionCode.GRADE_SELF, "本人成绩查询", "academic"),
    PermissionDefinition(PermissionCode.EVALUATION_SELF, "本人课程评价", "academic"),
    PermissionDefinition(PermissionCode.GRADE_ENTER, "成绩录入", "academic"),
    PermissionDefinition(PermissionCode.GRADE_CHANGE_REQUEST, "成绩修改申请", "academic"),
    PermissionDefinition(PermissionCode.GRADE_REVIEW, "成绩修改审核", "academic"),
    PermissionDefinition(PermissionCode.GRADE_LOCK, "成绩锁定", "academic"),
    PermissionDefinition(PermissionCode.GRADE_PUBLISH, "成绩发布", "academic"),
    PermissionDefinition(PermissionCode.ROSTER_VIEW, "教学班名单查看", "academic"),
    PermissionDefinition(PermissionCode.WARNING_VIEW, "学业预警查看", "academic"),
    PermissionDefinition(PermissionCode.REPORTING_VIEW, "全校报表查看", "reporting"),
    PermissionDefinition(PermissionCode.REPORTING_CLASS_VIEW, "班级报表查看", "reporting"),
    PermissionDefinition(PermissionCode.REPORTING_EXPORT, "报表导出", "reporting"),
    PermissionDefinition(PermissionCode.CONFIG_MANAGE, "配置与阈值管理", "system"),
    PermissionDefinition(PermissionCode.BACKUP_MANAGE, "备份恢复管理", "system"),
    PermissionDefinition(PermissionCode.CLEANUP_MANAGE, "受控清理管理", "system"),
    PermissionDefinition(PermissionCode.HEALTH_VIEW, "健康检查查看", "system"),
    PermissionDefinition(PermissionCode.EXPORT_MANAGE, "导出任务管理", "system"),
)

ALL_PERMISSION_CODES: tuple[str, ...] = tuple(item.code for item in PERMISSION_DEFINITIONS)

ROLE_DEFINITIONS: tuple[RoleDefinition, ...] = (
    RoleDefinition("admin", "管理员", "系统管理员，拥有全部权限", ALL_PERMISSION_CODES),
    RoleDefinition(
        "student",
        "学生",
        "学生本人选课、成绩、评价与查询",
        (
            PermissionCode.STUDENT_SELF,
            PermissionCode.ENROLLMENT_SELF,
            PermissionCode.GRADE_SELF,
            PermissionCode.EVALUATION_SELF,
        ),
    ),
    RoleDefinition(
        "teacher",
        "教师",
        "教师本人授课、名单、成绩录入与修改申请",
        (
            PermissionCode.TEACHER_SELF,
            PermissionCode.ROSTER_VIEW,
            PermissionCode.GRADE_ENTER,
            PermissionCode.GRADE_CHANGE_REQUEST,
        ),
    ),
    RoleDefinition(
        "counselor",
        "辅导员",
        "辅导员本人负责班级的跟踪、报表与预警",
        (
            PermissionCode.COUNSELOR_SELF,
            PermissionCode.REPORTING_CLASS_VIEW,
            PermissionCode.WARNING_VIEW,
        ),
    ),
)


@dataclass(frozen=True)
class AuthPrincipal:
    account_id: int
    username: str
    person_id: int
    role_codes: tuple[str, ...]
    permissions: frozenset[str]
    expires_at: datetime | None = None


class Authorizer:
    """按当前 Catalog 授权状态做权限判断。"""

    @staticmethod
    def is_admin(principal: AuthPrincipal) -> bool:
        return PermissionCode.ADMIN_ALL in principal.permissions or "admin" in principal.role_codes

    @staticmethod
    def has_permission(principal: AuthPrincipal, permission_code: str) -> bool:
        if Authorizer.is_admin(principal):
            return True
        return permission_code in principal.permissions

    @staticmethod
    def require(principal: AuthPrincipal, permission_code: str) -> None:
        if not Authorizer.has_permission(principal, permission_code):
            raise PermissionDeniedError(
                "当前账号缺少所需权限",
                {"permission": permission_code},
            )

    @staticmethod
    def require_any(principal: AuthPrincipal, permission_codes: Iterable[str]) -> None:
        codes = tuple(permission_codes)
        if not any(Authorizer.has_permission(principal, code) for code in codes):
            raise PermissionDeniedError(
                "当前账号缺少所需权限",
                {"permissions": list(codes)},
            )


def seed_identity_defaults(uow: UnitOfWork) -> None:
    """写入内置权限、角色及角色权限映射；已存在项不覆盖。"""

    for definition in PERMISSION_DEFINITIONS:
        row = uow.query_one(
            "SELECT permission_id FROM sys_permission WHERE permission_code = $1",
            (definition.code,),
        )
        if row is None:
            uow.execute(
                "INSERT INTO sys_permission "
                "(permission_code, permission_name, module, description) "
                "VALUES ($1, $2, $3, $4)",
                (definition.code, definition.name, definition.module, definition.description),
            )

    for definition in ROLE_DEFINITIONS:
        row = uow.query_one(
            "SELECT role_id FROM sys_role WHERE role_code = $1", (definition.role_code,)
        )
        if row is None:
            uow.execute(
                "INSERT INTO sys_role (role_code, role_name, description, builtin) "
                "VALUES ($1, $2, $3, $4)",
                (definition.role_code, definition.role_name, definition.description, True),
            )

    for definition in ROLE_DEFINITIONS:
        role_id = uow.scalar(
            "SELECT role_id FROM sys_role WHERE role_code = $1", (definition.role_code,)
        )
        if role_id is None:
            continue
        for permission_code in definition.permissions:
            permission_id = uow.scalar(
                "SELECT permission_id FROM sys_permission WHERE permission_code = $1",
                (permission_code,),
            )
            if permission_id is None:
                continue
            exists = uow.query_one(
                "SELECT role_permission_id FROM sys_role_permission "
                "WHERE role_id = $1 AND permission_id = $2",
                (role_id, permission_id),
            )
            if exists is None:
                uow.execute(
                    "INSERT INTO sys_role_permission (role_id, permission_id) VALUES ($1, $2)",
                    (role_id, permission_id),
                )
