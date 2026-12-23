"""学业过程领域实体。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class Enrollment:
    enrollment_id: int
    student_id: int
    offering_id: int
    status: str
    enrolled_at: datetime | None
    dropped_at: datetime | None
    drop_reason: str | None
    status_updated_at: datetime | None
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True)
class EnrollmentStatusChange:
    change_id: int
    enrollment_id: int
    from_status: str | None
    to_status: str
    reason: str | None
    changed_by: int | None
    changed_at: datetime | None


@dataclass(frozen=True)
class Grade:
    grade_id: int
    enrollment_id: int
    student_id: int
    offering_id: int
    usual_score: Decimal | None
    exam_score: Decimal | None
    final_score: Decimal | None
    grade_point: Decimal | None
    status: str
    entered_by: int | None
    entered_at: datetime | None
    updated_at: datetime | None
    version: int


@dataclass(frozen=True)
class GradeChange:
    change_id: int
    grade_id: int
    old_score: Decimal | None
    new_score: Decimal
    reason: str
    request_status: str
    requested_by: int | None
    requested_at: datetime | None
    reviewed_by: int | None
    reviewed_at: datetime | None
    review_remark: str | None


@dataclass(frozen=True)
class CourseEvaluation:
    evaluation_id: int
    student_id: int
    offering_id: int
    enrollment_id: int
    teaching_score: int
    content_score: int
    workload_score: int
    comment_text: str | None
    anonymous: bool
    submitted_at: datetime | None
