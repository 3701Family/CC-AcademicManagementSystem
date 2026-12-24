"""行政班课程分配（强制预置/自动选课）DTO。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.serialize import Dto


@dataclass(frozen=True)
class ClassCourseAssignmentRequest(Dto):
    class_id: int
    offering_ids: tuple[int, ...]


@dataclass(frozen=True)
class ClassCourseAssignmentItemDTO(Dto):
    offering_id: int
    course_id: int
    course_code: str
    course_name: str
    section_no: str
    assignment_id: int | None
    status: str
    total_students: int
    newly_enrolled_count: int
    already_enrolled_count: int
    skipped_completed_count: int
    skipped_other_count: int


@dataclass(frozen=True)
class ClassCourseAssignmentResultDTO(Dto):
    class_id: int
    class_code: str
    class_name: str
    items: tuple[ClassCourseAssignmentItemDTO, ...]
    assigned_course_count: int
    existing_assignment_count: int
    newly_enrolled_count: int
    already_enrolled_count: int
    skipped_completed_count: int
    skipped_other_count: int
    audit_id: int | None = None


@dataclass(frozen=True)
class ClassCourseAssignmentQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    class_id: int | None = None
    offering_id: int | None = None
    semester_id: int | None = None


@dataclass(frozen=True)
class ClassCourseAssignmentDTO(Dto):
    assignment_id: int
    class_id: int
    class_code: str | None
    class_name: str | None
    offering_id: int
    course_id: int
    course_code: str
    course_name: str
    section_no: str
    semester_id: int
    semester_code: str | None
    assigned_by: int | None
    assigned_at: datetime | None
