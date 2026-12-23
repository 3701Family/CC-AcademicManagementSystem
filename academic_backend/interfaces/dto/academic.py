"""学业过程 DTO。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.serialize import Dto


@dataclass(frozen=True)
class EnrollRequest(Dto):
    offering_id: int
    idempotency_key: str | None = None


@dataclass(frozen=True)
class DropRequest(Dto):
    offering_id: int
    reason: str = ""
    idempotency_key: str | None = None


@dataclass(frozen=True)
class EnrollmentDetailDTO(Dto):
    enrollment_id: int
    student_id: int
    offering_id: int
    semester_id: int
    semester_code: str | None
    course_id: int
    course_code: str
    course_name: str
    section_no: str
    credits: Decimal
    offering_status: str
    enrollment_status: str
    enrolled_at: datetime | None
    dropped_at: datetime | None
    drop_reason: str | None
    usual_score: Decimal | None
    exam_score: Decimal | None
    final_score: Decimal | None
    grade_point: Decimal | None
    grade_status: str | None


@dataclass(frozen=True)
class StudentGradeDTO(Dto):
    grade_id: int
    offering_id: int
    semester_id: int | None
    semester_code: str | None
    course_code: str
    course_name: str
    credits: Decimal
    usual_score: Decimal | None
    exam_score: Decimal | None
    final_score: Decimal | None
    grade_point: Decimal | None
    grade_status: str
    enrollment_status: str


@dataclass(frozen=True)
class EvaluationRequest(Dto):
    offering_id: int
    teaching_score: int
    content_score: int
    workload_score: int
    comment: str = ""
    anonymous: bool = True


@dataclass(frozen=True)
class GradeEntryItem(Dto):
    enrollment_id: int
    usual_score: Decimal
    exam_score: Decimal


@dataclass(frozen=True)
class EnterGradesRequest(Dto):
    offering_id: int
    entries: tuple[GradeEntryItem, ...]
    idempotency_key: str | None = None


@dataclass(frozen=True)
class SubmitGradesRequest(Dto):
    offering_id: int
    idempotency_key: str | None = None


@dataclass(frozen=True)
class GradeChangeRequest(Dto):
    grade_id: int
    new_score: Decimal
    reason: str
    idempotency_key: str


@dataclass(frozen=True)
class GradeChangeReviewRequest(Dto):
    change_id: int
    approved: bool
    remark: str = ""
    idempotency_key: str = ""


@dataclass(frozen=True)
class GradeChangeDTO(Dto):
    change_id: int
    grade_id: int
    student_id: int
    student_no: str | None
    student_name: str | None
    offering_id: int
    course_code: str | None
    course_name: str | None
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
class RosterStudentDTO(Dto):
    enrollment_id: int
    student_id: int
    student_no: str
    full_name: str
    class_code: str | None
    enrollment_status: str
    grade_id: int | None
    usual_score: Decimal | None
    exam_score: Decimal | None
    final_score: Decimal | None
    grade_point: Decimal | None
    grade_status: str | None
    grade_version: int | None


@dataclass(frozen=True)
class OfferingGradeActionRequest(Dto):
    offering_id: int
    idempotency_key: str | None = None


@dataclass(frozen=True)
class RosterQueryRequest(Dto):
    offering_id: int
    page: PageRequest = field(default_factory=PageRequest)


@dataclass(frozen=True)
class GradeChangeQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    grade_id: int | None = None
    offering_id: int | None = None
    status: str | None = None


@dataclass(frozen=True)
class StudentCourseQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    semester_id: int | None = None
