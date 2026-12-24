"""组织与人员 DTO。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from academic_backend.domain.organization.entities import (
    ClassGroup,
    College,
    Counselor,
    CounselorAssignment,
    Major,
    StudentClassMembership,
    Teacher,
)
from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.serialize import Dto


@dataclass(frozen=True)
class CollegeDTO(Dto):
    college_id: int
    college_code: str
    college_name: str
    status: str

    @classmethod
    def from_entity(cls, entity: College) -> "CollegeDTO":
        return cls(
            college_id=entity.college_id,
            college_code=entity.college_code,
            college_name=entity.college_name,
            status=entity.status,
        )


@dataclass(frozen=True)
class MajorDTO(Dto):
    major_id: int
    college_id: int
    college_name: str | None
    major_code: str
    major_name: str
    degree: str | None
    duration_years: int
    status: str

    @classmethod
    def from_entity(cls, entity: Major, college_name: str | None = None) -> "MajorDTO":
        return cls(
            major_id=entity.major_id,
            college_id=entity.college_id,
            college_name=college_name,
            major_code=entity.major_code,
            major_name=entity.major_name,
            degree=entity.degree,
            duration_years=entity.duration_years,
            status=entity.status,
        )


@dataclass(frozen=True)
class ClassGroupDTO(Dto):
    class_id: int
    major_id: int
    major_name: str | None
    college_id: int | None
    college_name: str | None
    class_code: str
    class_name: str
    grade_year: int
    expected_graduation_year: int | None
    counselor_name: str | None
    status: str

    @classmethod
    def from_entity(cls, entity: ClassGroup) -> "ClassGroupDTO":
        return cls(
            class_id=entity.class_id,
            major_id=entity.major_id,
            major_name=None,
            college_id=None,
            college_name=None,
            class_code=entity.class_code,
            class_name=entity.class_name,
            grade_year=entity.grade_year,
            expected_graduation_year=entity.expected_graduation_year,
            counselor_name=None,
            status=entity.status,
        )


@dataclass(frozen=True)
class StudentDTO(Dto):
    student_id: int
    person_id: int
    student_no: str
    full_name: str
    major_id: int
    major_name: str | None
    college_id: int | None
    college_name: str | None
    current_class_id: int | None
    class_code: str | None
    class_name: str | None
    grade_year: int | None
    admission_year: int
    study_status: str
    graduation_date: date | None
    status: str


@dataclass(frozen=True)
class StudentProfileDTO(Dto):
    student_id: int
    person_id: int
    student_no: str
    full_name: str
    gender: str | None
    birth_date: date | None
    phone: str | None
    email: str | None
    admission_year: int
    study_status: str
    graduation_date: date | None
    major_id: int
    major_name: str | None
    college_id: int | None
    college_name: str | None
    class_id: int | None
    class_code: str | None
    class_name: str | None
    grade_year: int | None
    expected_graduation_year: int | None
    status: str


@dataclass(frozen=True)
class TeacherDTO(Dto):
    teacher_id: int
    person_id: int
    full_name: str | None
    employee_no: str
    title: str | None
    college_id: int | None
    college_name: str | None
    # 兼容旧调用方：有 college_id 时等于 college_name；未迁移的旧数据保留原文本。
    department: str | None
    hire_date: date | None
    status: str

    @classmethod
    def from_entity(
        cls,
        entity: Teacher,
        full_name: str | None = None,
        college_name: str | None = None,
    ) -> "TeacherDTO":
        return cls(
            teacher_id=entity.teacher_id,
            person_id=entity.person_id,
            full_name=full_name,
            employee_no=entity.employee_no,
            title=entity.title,
            college_id=entity.college_id,
            college_name=college_name,
            department=college_name or entity.legacy_department,
            hire_date=entity.hire_date,
            status=entity.status,
        )


@dataclass(frozen=True)
class CounselorDTO(Dto):
    counselor_id: int
    person_id: int
    full_name: str | None
    employee_no: str
    title: str | None
    hire_date: date | None
    status: str

    @classmethod
    def from_entity(cls, entity: Counselor, full_name: str | None = None) -> "CounselorDTO":
        return cls(
            counselor_id=entity.counselor_id,
            person_id=entity.person_id,
            full_name=full_name,
            employee_no=entity.employee_no,
            title=entity.title,
            hire_date=entity.hire_date,
            status=entity.status,
        )


@dataclass(frozen=True)
class StudentClassMembershipDTO(Dto):
    membership_id: int
    student_id: int
    class_id: int
    class_code: str | None
    class_name: str | None
    start_date: date
    end_date: date | None
    is_current: bool
    change_reason: str | None

    @classmethod
    def from_entity(
        cls,
        entity: StudentClassMembership,
        class_code: str | None = None,
        class_name: str | None = None,
    ) -> "StudentClassMembershipDTO":
        return cls(
            membership_id=entity.membership_id,
            student_id=entity.student_id,
            class_id=entity.class_id,
            class_code=class_code,
            class_name=class_name,
            start_date=entity.start_date,
            end_date=entity.end_date,
            is_current=entity.is_current,
            change_reason=entity.change_reason,
        )


@dataclass(frozen=True)
class CounselorAssignmentDTO(Dto):
    assignment_id: int
    counselor_id: int
    counselor_name: str | None
    class_id: int
    class_code: str | None
    class_name: str | None
    start_date: date
    end_date: date | None
    is_current: bool
    reason: str | None

    @classmethod
    def from_entity(
        cls,
        entity: CounselorAssignment,
        counselor_name: str | None = None,
        class_code: str | None = None,
        class_name: str | None = None,
    ) -> "CounselorAssignmentDTO":
        return cls(
            assignment_id=entity.assignment_id,
            counselor_id=entity.counselor_id,
            counselor_name=counselor_name,
            class_id=entity.class_id,
            class_code=class_code,
            class_name=class_name,
            start_date=entity.start_date,
            end_date=entity.end_date,
            is_current=entity.is_current,
            reason=entity.reason,
        )


# ------------------------------------------------------------------ requests
@dataclass(frozen=True)
class CreateCollegeRequest(Dto):
    college_code: str
    college_name: str


@dataclass(frozen=True)
class CreateMajorRequest(Dto):
    college_id: int
    major_code: str
    major_name: str
    degree: str | None = None
    duration_years: int = 4


@dataclass(frozen=True)
class CreateClassRequest(Dto):
    major_id: int
    class_code: str
    class_name: str
    grade_year: int
    expected_graduation_year: int | None = None


@dataclass(frozen=True)
class CreateStudentRequest(Dto):
    person_id: int
    student_no: str
    major_id: int
    admission_year: int
    initial_class_id: int | None = None
    study_status: str = "active"


@dataclass(frozen=True)
class CreateCounselorRequest(Dto):
    person_id: int
    employee_no: str
    title: str | None = None
    hire_date: date | None = None


@dataclass(frozen=True)
class CreateTeacherRequest(Dto):
    person_id: int
    employee_no: str
    title: str | None = None
    department: str | None = None
    hire_date: date | None = None
    college_id: int | None = None


@dataclass(frozen=True)
class UpdateStudentStatusRequest(Dto):
    student_id: int
    study_status: str
    reason: str = ""


@dataclass(frozen=True)
class ChangeStudentClassRequest(Dto):
    student_id: int
    class_id: int
    reason: str = ""
    effective_date: date | None = None


@dataclass(frozen=True)
class AssignCounselorRequest(Dto):
    counselor_id: int
    class_id: int
    reason: str = ""
    effective_date: date | None = None


# --------------------------------------------------------------- queries
@dataclass(frozen=True)
class CollegeQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    keyword: str | None = None
    status: str | None = None


@dataclass(frozen=True)
class MajorQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    keyword: str | None = None
    college_id: int | None = None
    status: str | None = None


@dataclass(frozen=True)
class ClassQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    keyword: str | None = None
    major_id: int | None = None
    grade_year: int | None = None
    status: str | None = None


@dataclass(frozen=True)
class StudentQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    keyword: str | None = None
    class_id: int | None = None
    major_id: int | None = None
    study_status: str | None = None
    status: str | None = None


@dataclass(frozen=True)
class TeacherQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    keyword: str | None = None
    status: str | None = None
    college_id: int | None = None


@dataclass(frozen=True)
class CounselorQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    keyword: str | None = None
    status: str | None = None
