"""组织与人员领域实体。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class College:
    college_id: int
    college_code: str
    college_name: str
    status: str
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True)
class Major:
    major_id: int
    college_id: int
    major_code: str
    major_name: str
    degree: str | None
    duration_years: int
    status: str
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True)
class ClassGroup:
    class_id: int
    major_id: int
    class_code: str
    class_name: str
    grade_year: int
    expected_graduation_year: int | None
    status: str
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True)
class Student:
    student_id: int
    person_id: int
    student_no: str
    major_id: int
    current_class_id: int | None
    admission_year: int
    study_status: str
    graduation_date: date | None
    status: str
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True)
class Counselor:
    counselor_id: int
    person_id: int
    employee_no: str
    title: str | None
    hire_date: date | None
    status: str
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True)
class Teacher:
    teacher_id: int
    person_id: int
    employee_no: str
    title: str | None
    college_id: int | None
    legacy_department: str | None
    hire_date: date | None
    status: str
    created_at: datetime | None
    updated_at: datetime | None


@dataclass(frozen=True)
class StudentClassMembership:
    membership_id: int
    student_id: int
    class_id: int
    start_date: date
    end_date: date | None
    is_current: bool
    change_reason: str | None
    created_at: datetime | None


@dataclass(frozen=True)
class CounselorAssignment:
    assignment_id: int
    counselor_id: int
    class_id: int
    start_date: date
    end_date: date | None
    is_current: bool
    reason: str | None
    created_at: datetime | None
