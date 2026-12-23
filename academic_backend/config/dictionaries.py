"""业务字典与默认规则阈值。"""

from __future__ import annotations

PERSON_STATUSES = ("active", "inactive")
ACCOUNT_STATUSES = ("active", "disabled")
ROLE_STATUSES = ("active", "inactive")
REQUEST_STATUSES = ("pending", "approved", "rejected")
REQUEST_REVIEW_STATUSES = ("approved", "rejected")
STUDENT_STUDY_STATUSES = ("active", "suspended", "leave", "graduated", "withdrawn")
STUDENT_STATUSES = ("active", "inactive")
ORGANIZATION_STATUSES = ("active", "inactive")
COURSE_STATUSES = ("active", "inactive")
SEMESTER_STATUSES = ("planned", "active", "closed", "archived")
OFFERING_STATUSES = ("draft", "open", "closed", "finished", "cancelled")
OFFERING_TEACHING_ROLES = ("lecturer", "assistant", "coordinator")
ROOM_TYPES = ("normal", "lab", "multimedia", "seminar")
SCHEDULE_TYPES = ("lecture", "lab", "tutorial", "exam")
ENROLLMENT_STATUSES = ("enrolled", "dropped", "withdrawn", "completed")
GRADE_STATUSES = ("draft", "submitted", "locked", "published")
GRADE_CHANGE_STATUSES = ("pending", "approved", "rejected")
EXPORT_TASK_STATUSES = ("pending", "running", "completed", "failed", "cancelled")
CLEANUP_TARGETS = (
    "idempotency_record",
    "export_task",
    "registration_request",
    "role_request",
)
CLEANUP_BATCH_STATUSES = ("completed", "failed")
BACKUP_STATUSES = ("available", "restored", "failed")

# 允许清理的“过程数据/临时数据”表，核心学业与审计数据不在其中。
CLEANUP_WHITELIST = frozenset(CLEANUP_TARGETS)

# 清理时必须满足的业务状态条件，条件固定写在代码中，不接受调用方注入 SQL。
CLEANUP_STATUS_FILTER = {
    "idempotency_record": None,
    "export_task": ("completed", "failed", "cancelled"),
    "registration_request": ("approved", "rejected"),
    "role_request": ("approved", "rejected"),
}

DEFAULT_RULE_THRESHOLDS = {
    "pass_score": 60,
    "good_score": 80,
    "excellent_score": 90,
    "warning_average_score": 60,
    "warning_failed_courses": 2,
    "scholarship_min_average": 85,
}

DEFAULT_SYSTEM_CONFIGS = {
    "academic.allow_self_registration": "true",
    "academic.max_page_size": "200",
    "retention.default_days": "365",
}
