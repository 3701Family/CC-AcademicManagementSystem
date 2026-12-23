"""统计报表、预警与奖学金候选 DTO。"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.serialize import Dto


@dataclass(frozen=True)
class GradeBandDTO(Dto):
    label: str
    min_score: Decimal
    max_score: Decimal
    count: int


@dataclass(frozen=True)
class OfferingGradeStatisticsDTO(Dto):
    offering_id: int
    student_count: int
    graded_count: int
    average_score: Decimal | None
    maximum_score: Decimal | None
    minimum_score: Decimal | None
    pass_rate: Decimal
    bands: tuple[GradeBandDTO, ...]


@dataclass(frozen=True)
class ClassGradeStatisticsDTO(Dto):
    class_id: int
    class_code: str
    class_name: str
    semester_id: int
    student_count: int
    graded_count: int
    average_score: Decimal | None
    maximum_score: Decimal | None
    minimum_score: Decimal | None
    pass_rate: Decimal
    bands: tuple[GradeBandDTO, ...]


@dataclass(frozen=True)
class WarningStudentDTO(Dto):
    student_id: int
    student_no: str
    full_name: str
    class_code: str | None
    average_score: Decimal
    failed_courses: int
    total_courses: int
    warning_level: str
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class ScholarshipCandidateDTO(Dto):
    student_id: int
    student_no: str
    full_name: str
    class_code: str | None
    average_score: Decimal
    total_courses: int
    failed_courses: int


@dataclass(frozen=True)
class ClassReportDTO(Dto):
    class_id: int
    class_code: str
    class_name: str
    semester_id: int
    student_count: int
    graded_count: int
    average_score: Decimal | None
    pass_rate: Decimal
    warning_count: int
    scholarship_candidate_count: int
    bands: tuple[GradeBandDTO, ...]


@dataclass(frozen=True)
class CourseSaturationDTO(Dto):
    offering_id: int
    semester_id: int
    semester_code: str | None
    course_id: int
    course_code: str
    course_name: str
    section_no: str
    college_id: int
    college_name: str | None
    capacity: int
    enrolled_count: int
    saturation_rate: Decimal
    primary_teacher_name: str | None
    status: str


@dataclass(frozen=True)
class EnrollmentReportRowDTO(Dto):
    offering_id: int
    semester_id: int
    semester_code: str | None
    course_id: int
    course_code: str
    course_name: str
    section_no: str
    college_id: int
    college_name: str | None
    capacity: int
    enrolled_count: int
    dropped_count: int
    saturation_rate: Decimal
    status: str


@dataclass(frozen=True)
class CourseEnrollmentSummaryDTO(Dto):
    course_id: int
    course_code: str
    course_name: str
    college_id: int
    college_name: str | None
    offering_count: int
    total_capacity: int
    total_enrolled: int
    saturation_rate: Decimal


@dataclass(frozen=True)
class TeacherOfferingReportDTO(Dto):
    teacher_id: int
    employee_no: str
    teacher_name: str
    offering_id: int
    semester_id: int
    semester_code: str | None
    course_id: int
    course_code: str
    course_name: str
    section_no: str
    teaching_role: str
    workload_hours: Decimal | None
    enrolled_count: int
    capacity: int
    schedule_count: int
    offering_status: str


@dataclass(frozen=True)
class TeacherWorkloadDTO(Dto):
    teacher_id: int
    employee_no: str
    teacher_name: str
    offering_count: int
    total_workload_hours: Decimal
    total_enrolled_count: int


@dataclass(frozen=True)
class RoomUtilizationDTO(Dto):
    classroom_id: int
    building: str
    room_number: str
    capacity: int
    room_type: str | None
    status: str
    offering_count: int
    scheduled_weekly_periods: int
    available_weekly_slots: int
    utilization_rate: Decimal


# ------------------------------------------------------------------ requests
@dataclass(frozen=True)
class SemesterReportRequest(Dto):
    semester_id: int
    college_id: int | None = None
    page: PageRequest = field(default_factory=PageRequest)


@dataclass(frozen=True)
class TeacherReportRequest(Dto):
    semester_id: int
    college_id: int | None = None
    teacher_id: int | None = None
    page: PageRequest = field(default_factory=PageRequest)


@dataclass(frozen=True)
class RoomUtilizationReportRequest(Dto):
    semester_id: int
    building: str | None = None
    page: PageRequest = field(default_factory=PageRequest)


@dataclass(frozen=True)
class TopCoursesRequest(Dto):
    semester_id: int
    limit: int = 10
    college_id: int | None = None


@dataclass(frozen=True)
class ClassStatisticsRequest(Dto):
    class_id: int
    semester_id: int


@dataclass(frozen=True)
class ClassWarningRequest(Dto):
    class_id: int
    semester_id: int
    page: PageRequest = field(default_factory=PageRequest)


@dataclass(frozen=True)
class ScholarshipCandidateRequest(Dto):
    class_id: int
    semester_id: int
    page: PageRequest = field(default_factory=PageRequest)


@dataclass(frozen=True)
class ClassReportRequest(Dto):
    class_id: int
    semester_id: int


@dataclass(frozen=True)
class ReportExportRequest(Dto):
    report_type: str
    semester_id: int
    college_id: int | None = None
    teacher_id: int | None = None
    building: str | None = None
    limit: int = 10


@dataclass(frozen=True)
class ExportResultDTO(Dto):
    task_id: int
    report_type: str
    file_path: str
    row_count: int
    status: str
