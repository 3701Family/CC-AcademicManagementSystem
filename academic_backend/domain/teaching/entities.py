"""教学资源领域实体。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal


@dataclass(frozen=True)
class Course:
    course_id: int
    course_code: str
    course_name: str
    college_id: int
    credits: Decimal
    total_hours: int
    course_type: str | None
    description: str | None
    status: str
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True)
class Prerequisite:
    prerequisite_id: int
    course_id: int
    prerequisite_course_id: int
    min_score: Decimal
    created_at: datetime | None


@dataclass(frozen=True)
class Semester:
    semester_id: int
    semester_code: str
    academic_year: str
    term: int
    start_date: date
    end_date: date
    selection_start: date | None
    selection_end: date | None
    grade_entry_start: date | None
    grade_entry_end: date | None
    status: str
    is_current: bool
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True)
class Classroom:
    classroom_id: int
    building: str
    room_number: str
    capacity: int
    room_type: str | None
    status: str
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True)
class CourseOffering:
    offering_id: int
    semester_id: int
    course_id: int
    section_no: str
    capacity: int
    enrolled_count: int
    primary_teacher_id: int | None
    status: str
    usual_weight_percent: int
    exam_weight_percent: int
    min_students: int
    exam_type: str | None
    course_code_snapshot: str
    course_name_snapshot: str
    credits_snapshot: Decimal
    course_type_snapshot: str | None
    remark: str | None
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True)
class OfferingTeacher:
    offering_teacher_id: int
    offering_id: int
    teacher_id: int
    teaching_role: str
    workload_hours: Decimal | None
    assigned_at: datetime | None
    assigned_by: int | None


@dataclass(frozen=True)
class Schedule:
    schedule_id: int
    offering_id: int
    classroom_id: int
    weekday: int
    start_period: int
    end_period: int
    start_week: int
    end_week: int
    schedule_type: str | None
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True)
class ClassroomReservation:
    reservation_id: int
    classroom_id: int
    semester_id: int
    reservation_date: date
    week_no: int
    weekday: int
    start_period: int
    end_period: int
    requested_seats: int
    whole_room: bool
    purpose: str
    status: str
    requested_by: int
    requested_role: str
    reviewed_by: int | None
    reviewed_at: datetime | None
    review_remark: str | None
    cancel_reason: str | None
    created_at: datetime | None
    updated_at: datetime | None
