"""组织与人员只读查询服务。"""

from __future__ import annotations

from typing import Any

from academic_backend.infrastructure.query_services.base import BaseQueryService
from academic_backend.infrastructure.repositories.mapping import to_date, to_datetime
from academic_backend.infrastructure.repositories.organization import OrganizationRepository
from academic_backend.interfaces.dto.common import PageRequest, PageResult
from academic_backend.interfaces.dto.organization import (
    ClassGroupDTO,
    ClassQueryRequest,
    CollegeDTO,
    CollegeQueryRequest,
    CounselorAssignmentDTO,
    CounselorDTO,
    CounselorQueryRequest,
    MajorDTO,
    MajorQueryRequest,
    StudentClassMembershipDTO,
    StudentDTO,
    StudentProfileDTO,
    StudentQueryRequest,
    TeacherDTO,
    TeacherQueryRequest,
)
from academic_backend.interfaces.errors import NotFoundError


def _student_dto(row: dict[str, Any]) -> StudentDTO:
    return StudentDTO(
        student_id=int(row["student_id"]),
        person_id=int(row["person_id"]),
        student_no=str(row["student_no"]),
        full_name=str(row["full_name"]),
        major_id=int(row["major_id"]),
        major_name=row.get("major_name"),
        college_id=int(row["college_id"]) if row.get("college_id") is not None else None,
        college_name=row.get("college_name"),
        current_class_id=(
            int(row["current_class_id"]) if row.get("current_class_id") is not None else None
        ),
        class_code=row.get("class_code"),
        class_name=row.get("class_name"),
        grade_year=int(row["grade_year"]) if row.get("grade_year") is not None else None,
        admission_year=int(row["admission_year"]),
        study_status=str(row["study_status"]),
        graduation_date=to_date(row.get("graduation_date")),
        status=str(row["status"]),
    )


def _student_profile_dto(row: dict[str, Any]) -> StudentProfileDTO:
    return StudentProfileDTO(
        student_id=int(row["student_id"]),
        person_id=int(row["person_id"]),
        student_no=str(row["student_no"]),
        full_name=str(row["full_name"]),
        gender=row.get("gender"),
        birth_date=to_date(row.get("birth_date")),
        phone=row.get("phone"),
        email=row.get("email"),
        admission_year=int(row["admission_year"]),
        study_status=str(row["study_status"]),
        graduation_date=to_date(row.get("graduation_date")),
        major_id=int(row["major_id"]),
        major_name=row.get("major_name"),
        college_id=int(row["college_id"]) if row.get("college_id") is not None else None,
        college_name=row.get("college_name"),
        class_id=(
            int(row["current_class_id"]) if row.get("current_class_id") is not None else None
        ),
        class_code=row.get("class_code"),
        class_name=row.get("class_name"),
        grade_year=int(row["grade_year"]) if row.get("grade_year") is not None else None,
        expected_graduation_year=(
            int(row["expected_graduation_year"])
            if row.get("expected_graduation_year") is not None
            else None
        ),
        status=str(row["status"]),
    )


def _class_dto(row: dict[str, Any]) -> ClassGroupDTO:
    return ClassGroupDTO(
        class_id=int(row["class_id"]),
        major_id=int(row["major_id"]),
        major_name=row.get("major_name"),
        college_id=int(row["college_id"]) if row.get("college_id") is not None else None,
        college_name=row.get("college_name"),
        class_code=str(row["class_code"]),
        class_name=str(row["class_name"]),
        grade_year=int(row["grade_year"]),
        expected_graduation_year=(
            int(row["expected_graduation_year"])
            if row.get("expected_graduation_year") is not None
            else None
        ),
        counselor_name=row.get("counselor_name"),
        status=str(row["status"]),
    )


def _teacher_dto(row: dict[str, Any]) -> TeacherDTO:
    college_name = row.get("college_name")
    return TeacherDTO(
        teacher_id=int(row["teacher_id"]),
        person_id=int(row["person_id"]),
        full_name=row.get("full_name"),
        employee_no=str(row["employee_no"]),
        title=row.get("title"),
        college_id=(
            int(row["college_id"]) if row.get("college_id") is not None else None
        ),
        college_name=college_name,
        department=college_name or row.get("legacy_department"),
        hire_date=to_date(row.get("hire_date")),
        status=str(row["status"]),
    )


def _counselor_dto(row: dict[str, Any]) -> CounselorDTO:
    return CounselorDTO(
        counselor_id=int(row["counselor_id"]),
        person_id=int(row["person_id"]),
        full_name=row.get("full_name"),
        employee_no=str(row["employee_no"]),
        title=row.get("title"),
        hire_date=to_date(row.get("hire_date")),
        status=str(row["status"]),
    )


def _membership_dto(row: dict[str, Any]) -> StudentClassMembershipDTO:
    return StudentClassMembershipDTO(
        membership_id=int(row["membership_id"]),
        student_id=int(row["student_id"]),
        class_id=int(row["class_id"]),
        class_code=row.get("class_code"),
        class_name=row.get("class_name"),
        start_date=to_date(row.get("start_date")),
        end_date=to_date(row.get("end_date")),
        is_current=bool(row.get("is_current")),
        change_reason=row.get("change_reason"),
    )


def _assignment_dto(row: dict[str, Any]) -> CounselorAssignmentDTO:
    return CounselorAssignmentDTO(
        assignment_id=int(row["assignment_id"]),
        counselor_id=int(row["counselor_id"]),
        counselor_name=row.get("counselor_name"),
        class_id=int(row["class_id"]),
        class_code=row.get("class_code"),
        class_name=row.get("class_name"),
        start_date=to_date(row.get("start_date")),
        end_date=to_date(row.get("end_date")),
        is_current=bool(row.get("is_current")),
        reason=row.get("reason"),
    )


class OrganizationQueryService(BaseQueryService):
    def list_colleges(self, request: CollegeQueryRequest) -> PageResult[CollegeDTO]:
        rows, total = OrganizationRepository(self._uow).list_college_rows(
            request.page, request.keyword, request.status
        )
        items = [
            CollegeDTO(
                college_id=int(row["college_id"]),
                college_code=str(row["college_code"]),
                college_name=str(row["college_name"]),
                status=str(row["status"]),
            )
            for row in rows
        ]
        return PageResult.of(items, total, request.page)

    def list_majors(self, request: MajorQueryRequest) -> PageResult[MajorDTO]:
        rows, total = OrganizationRepository(self._uow).list_major_rows(
            request.page, request.keyword, request.college_id, request.status
        )
        items = [
            MajorDTO(
                major_id=int(row["major_id"]),
                college_id=int(row["college_id"]),
                college_name=row.get("college_name"),
                major_code=str(row["major_code"]),
                major_name=str(row["major_name"]),
                degree=row.get("degree"),
                duration_years=int(row["duration_years"]),
                status=str(row["status"]),
            )
            for row in rows
        ]
        return PageResult.of(items, total, request.page)

    def list_classes(
        self, request: ClassQueryRequest, counselor_id: int | None = None
    ) -> PageResult[ClassGroupDTO]:
        rows, total = OrganizationRepository(self._uow).list_class_rows(
            request.page,
            request.keyword,
            request.major_id,
            request.grade_year,
            request.status,
            counselor_id=counselor_id,
        )
        return PageResult.of([_class_dto(row) for row in rows], total, request.page)

    def get_class(self, class_id: int) -> ClassGroupDTO:
        row = OrganizationRepository(self._uow).get_class_row(class_id)
        if row is None:
            raise NotFoundError("班级不存在", {"class_id": class_id})
        return _class_dto(row)

    def list_students(self, request: StudentQueryRequest) -> PageResult[StudentDTO]:
        rows, total = OrganizationRepository(self._uow).list_student_rows(
            request.page,
            request.keyword,
            request.class_id,
            request.major_id,
            request.study_status,
            request.status,
        )
        return PageResult.of([_student_dto(row) for row in rows], total, request.page)

    def get_student(self, student_id: int) -> StudentDTO:
        row = OrganizationRepository(self._uow).get_student_row(student_id)
        if row is None:
            raise NotFoundError("学生不存在", {"student_id": student_id})
        return _student_dto(row)

    def get_student_by_person(self, person_id: int) -> StudentDTO:
        row = OrganizationRepository(self._uow).get_student_row_by_person(person_id)
        if row is None:
            raise NotFoundError("当前账号未关联学生档案")
        return _student_dto(row)

    def get_student_profile(self, student_id: int) -> StudentProfileDTO:
        row = OrganizationRepository(self._uow).get_student_row(student_id)
        if row is None:
            raise NotFoundError("学生不存在", {"student_id": student_id})
        return _student_profile_dto(row)

    def get_student_profile_by_person(self, person_id: int) -> StudentProfileDTO:
        row = OrganizationRepository(self._uow).get_student_row_by_person(person_id)
        if row is None:
            raise NotFoundError("当前账号未关联学生档案")
        return _student_profile_dto(row)

    def list_teachers(self, request: TeacherQueryRequest) -> PageResult[TeacherDTO]:
        rows, total = OrganizationRepository(self._uow).list_teacher_rows(
            request.page, request.keyword, request.status, request.college_id
        )
        return PageResult.of([_teacher_dto(row) for row in rows], total, request.page)

    def get_teacher_by_person(self, person_id: int) -> TeacherDTO:
        row = OrganizationRepository(self._uow).get_teacher_row_by_person(person_id)
        if row is None:
            raise NotFoundError("当前账号未关联教师档案")
        return _teacher_dto(row)

    def list_counselors(self, request: CounselorQueryRequest) -> PageResult[CounselorDTO]:
        rows, total = OrganizationRepository(self._uow).list_counselor_rows(
            request.page, request.keyword, request.status
        )
        return PageResult.of([_counselor_dto(row) for row in rows], total, request.page)

    def get_counselor_by_person(self, person_id: int) -> CounselorDTO:
        row = OrganizationRepository(self._uow).get_counselor_row_by_person(person_id)
        if row is None:
            raise NotFoundError("当前账号未关联辅导员档案")
        return _counselor_dto(row)

    def list_memberships(self, student_id: int) -> list[StudentClassMembershipDTO]:
        rows = OrganizationRepository(self._uow).list_membership_rows(student_id)
        return [_membership_dto(row) for row in rows]

    def list_assignments(self, class_id: int) -> list[CounselorAssignmentDTO]:
        rows = OrganizationRepository(self._uow).list_assignment_rows(class_id)
        return [_assignment_dto(row) for row in rows]

    def list_students_in_class(
        self, class_id: int, page: PageRequest
    ) -> PageResult[StudentDTO]:
        return self.list_students(
            StudentQueryRequest(page=page, class_id=class_id, status="active")
        )
