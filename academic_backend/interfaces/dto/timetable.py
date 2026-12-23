"""查询与课表 DTO。"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_backend.interfaces.dto.serialize import Dto


@dataclass(frozen=True)
class TimetableQueryRequest(Dto):
    semester_id: int | None = None
    weekday: int | None = None


@dataclass(frozen=True)
class ClassroomTimetableRequest(Dto):
    classroom_id: int
    semester_id: int | None = None
    weekday: int | None = None


@dataclass(frozen=True)
class TimetableEntryDTO(Dto):
    schedule_id: int
    offering_id: int
    semester_id: int
    semester_code: str | None
    course_id: int
    course_code: str
    course_name: str
    section_no: str
    credits: Decimal
    offering_status: str
    teacher_name: str | None
    classroom_id: int
    building: str
    room_number: str
    weekday: int
    start_period: int
    end_period: int
    start_week: int
    end_week: int
    schedule_type: str | None


@dataclass(frozen=True)
class StudentAffiliationDTO(Dto):
    student_id: int
    student_no: str
    full_name: str
    college_id: int | None
    college_name: str | None
    major_id: int
    major_name: str | None
    class_id: int | None
    class_code: str | None
    class_name: str | None
    grade_year: int | None
    admission_year: int
    expected_graduation_year: int | None
    study_status: str
