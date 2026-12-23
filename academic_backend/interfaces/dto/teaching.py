"""教学资源 DTO。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from academic_backend.domain.teaching.entities import (
    Classroom,
    Course,
    CourseOffering,
    OfferingTeacher,
    Prerequisite,
    Schedule,
    Semester,
)
from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.serialize import Dto


@dataclass(frozen=True)
class CourseDTO(Dto):
    course_id: int
    course_code: str
    course_name: str
    college_id: int
    college_name: str | None
    credits: Decimal
    total_hours: int
    course_type: str | None
    description: str | None
    status: str

    @classmethod
    def from_entity(cls, entity: Course, college_name: str | None = None) -> "CourseDTO":
        return cls(
            course_id=entity.course_id,
            course_code=entity.course_code,
            course_name=entity.course_name,
            college_id=entity.college_id,
            college_name=college_name,
            credits=entity.credits,
            total_hours=entity.total_hours,
            course_type=entity.course_type,
            description=entity.description,
            status=entity.status,
        )


@dataclass(frozen=True)
class PrerequisiteDTO(Dto):
    prerequisite_id: int
    course_id: int
    course_code: str | None
    course_name: str | None
    prerequisite_course_id: int
    prerequisite_course_code: str | None
    prerequisite_course_name: str | None
    min_score: Decimal


@dataclass(frozen=True)
class SemesterDTO(Dto):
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

    @classmethod
    def from_entity(cls, entity: Semester) -> "SemesterDTO":
        return cls(
            semester_id=entity.semester_id,
            semester_code=entity.semester_code,
            academic_year=entity.academic_year,
            term=entity.term,
            start_date=entity.start_date,
            end_date=entity.end_date,
            selection_start=entity.selection_start,
            selection_end=entity.selection_end,
            grade_entry_start=entity.grade_entry_start,
            grade_entry_end=entity.grade_entry_end,
            status=entity.status,
            is_current=entity.is_current,
        )


@dataclass(frozen=True)
class ClassroomDTO(Dto):
    classroom_id: int
    building: str
    room_number: str
    capacity: int
    room_type: str | None
    status: str

    @classmethod
    def from_entity(cls, entity: Classroom) -> "ClassroomDTO":
        return cls(
            classroom_id=entity.classroom_id,
            building=entity.building,
            room_number=entity.room_number,
            capacity=entity.capacity,
            room_type=entity.room_type,
            status=entity.status,
        )


@dataclass(frozen=True)
class OfferingDTO(Dto):
    offering_id: int
    semester_id: int
    semester_code: str | None
    course_id: int
    course_code: str
    course_name: str
    section_no: str
    capacity: int
    enrolled_count: int
    primary_teacher_id: int | None
    primary_teacher_name: str | None
    status: str
    usual_weight_percent: int
    exam_weight_percent: int
    min_students: int
    exam_type: str | None
    credits: Decimal
    course_type: str | None
    remark: str | None

    @classmethod
    def from_entity(
        cls,
        entity: CourseOffering,
        *,
        semester_code: str | None = None,
        primary_teacher_name: str | None = None,
    ) -> "OfferingDTO":
        return cls(
            offering_id=entity.offering_id,
            semester_id=entity.semester_id,
            semester_code=semester_code,
            course_id=entity.course_id,
            course_code=entity.course_code_snapshot,
            course_name=entity.course_name_snapshot,
            section_no=entity.section_no,
            capacity=entity.capacity,
            enrolled_count=entity.enrolled_count,
            primary_teacher_id=entity.primary_teacher_id,
            primary_teacher_name=primary_teacher_name,
            status=entity.status,
            usual_weight_percent=entity.usual_weight_percent,
            exam_weight_percent=entity.exam_weight_percent,
            min_students=entity.min_students,
            exam_type=entity.exam_type,
            credits=entity.credits_snapshot,
            course_type=entity.course_type_snapshot,
            remark=entity.remark,
        )


@dataclass(frozen=True)
class OfferingTeacherDTO(Dto):
    offering_teacher_id: int
    offering_id: int
    teacher_id: int
    teacher_name: str | None
    employee_no: str | None
    teaching_role: str
    workload_hours: Decimal | None
    is_primary: bool

    @classmethod
    def from_entity(
        cls,
        entity: OfferingTeacher,
        *,
        teacher_name: str | None = None,
        employee_no: str | None = None,
        is_primary: bool = False,
    ) -> "OfferingTeacherDTO":
        return cls(
            offering_teacher_id=entity.offering_teacher_id,
            offering_id=entity.offering_id,
            teacher_id=entity.teacher_id,
            teacher_name=teacher_name,
            employee_no=employee_no,
            teaching_role=entity.teaching_role,
            workload_hours=entity.workload_hours,
            is_primary=is_primary,
        )


@dataclass(frozen=True)
class ScheduleDTO(Dto):
    schedule_id: int
    offering_id: int
    course_code: str | None
    course_name: str | None
    classroom_id: int
    building: str | None
    room_number: str | None
    weekday: int
    start_period: int
    end_period: int
    start_week: int
    end_week: int
    schedule_type: str | None

    @classmethod
    def from_entity(
        cls,
        entity: Schedule,
        *,
        course_code: str | None = None,
        course_name: str | None = None,
        building: str | None = None,
        room_number: str | None = None,
    ) -> "ScheduleDTO":
        return cls(
            schedule_id=entity.schedule_id,
            offering_id=entity.offering_id,
            course_code=course_code,
            course_name=course_name,
            classroom_id=entity.classroom_id,
            building=building,
            room_number=room_number,
            weekday=entity.weekday,
            start_period=entity.start_period,
            end_period=entity.end_period,
            start_week=entity.start_week,
            end_week=entity.end_week,
            schedule_type=entity.schedule_type,
        )


@dataclass(frozen=True)
class OfferingDetailDTO(Dto):
    offering: OfferingDTO
    teachers: tuple[OfferingTeacherDTO, ...]
    schedules: tuple[ScheduleDTO, ...]


# ------------------------------------------------------------------ requests
@dataclass(frozen=True)
class CreateCourseRequest(Dto):
    course_code: str
    course_name: str
    college_id: int
    credits: Decimal
    total_hours: int
    course_type: str | None = None
    description: str | None = None


@dataclass(frozen=True)
class AddPrerequisiteRequest(Dto):
    course_id: int
    prerequisite_course_id: int
    min_score: Decimal = Decimal("60")


@dataclass(frozen=True)
class CreateSemesterRequest(Dto):
    semester_code: str
    academic_year: str
    term: int
    start_date: date
    end_date: date
    selection_start: date | None = None
    selection_end: date | None = None
    grade_entry_start: date | None = None
    grade_entry_end: date | None = None
    is_current: bool = False


@dataclass(frozen=True)
class UpdateSemesterStatusRequest(Dto):
    semester_id: int
    status: str


@dataclass(frozen=True)
class SetCurrentSemesterRequest(Dto):
    semester_id: int


@dataclass(frozen=True)
class CreateClassroomRequest(Dto):
    building: str
    room_number: str
    capacity: int
    room_type: str | None = None


@dataclass(frozen=True)
class CreateOfferingRequest(Dto):
    semester_id: int
    course_id: int
    section_no: str
    capacity: int
    primary_teacher_id: int | None = None
    usual_weight_percent: int = 40
    exam_weight_percent: int = 60
    min_students: int = 0
    exam_type: str | None = None
    remark: str | None = None


@dataclass(frozen=True)
class UpdateOfferingStatusRequest(Dto):
    offering_id: int
    status: str


@dataclass(frozen=True)
class AssignOfferingTeacherRequest(Dto):
    offering_id: int
    teacher_id: int
    teaching_role: str = "lecturer"
    workload_hours: Decimal = Decimal("0")
    make_primary: bool = False


@dataclass(frozen=True)
class CreateScheduleRequest(Dto):
    offering_id: int
    classroom_id: int
    weekday: int
    start_period: int
    end_period: int
    start_week: int
    end_week: int
    schedule_type: str | None = "lecture"


# ------------------------------------------------------------------- queries
@dataclass(frozen=True)
class CourseQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    keyword: str | None = None
    college_id: int | None = None
    status: str | None = None


@dataclass(frozen=True)
class SemesterQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    status: str | None = None
    is_current: bool | None = None


@dataclass(frozen=True)
class ClassroomQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    keyword: str | None = None
    status: str | None = None


@dataclass(frozen=True)
class OfferingQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    semester_id: int | None = None
    course_id: int | None = None
    teacher_id: int | None = None
    status: str | None = None
    keyword: str | None = None
