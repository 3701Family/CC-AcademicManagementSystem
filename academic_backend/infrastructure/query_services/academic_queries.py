"""学业过程只读查询服务。"""

from __future__ import annotations

from typing import Any

from academic_backend.infrastructure.query_services.base import BaseQueryService
from academic_backend.infrastructure.repositories.academic import AcademicRepository
from academic_backend.infrastructure.repositories.mapping import to_datetime, to_decimal
from academic_backend.interfaces.dto.academic import (
    EnrollmentDetailDTO,
    GradeChangeDTO,
    GradeChangeQueryRequest,
    RosterQueryRequest,
    RosterStudentDTO,
    StudentCourseQueryRequest,
    StudentGradeDTO,
)
from academic_backend.interfaces.dto.common import PageResult


def _enrollment_detail(row: dict[str, Any]) -> EnrollmentDetailDTO:
    return EnrollmentDetailDTO(
        enrollment_id=int(row["enrollment_id"]),
        student_id=int(row["student_id"]),
        offering_id=int(row["offering_id"]),
        semester_id=int(row["semester_id"]),
        semester_code=row.get("semester_code"),
        course_id=int(row["course_id"]),
        course_code=str(row["course_code_snapshot"]),
        course_name=str(row["course_name_snapshot"]),
        section_no=str(row["section_no"]),
        credits=to_decimal(row["credits_snapshot"]),
        offering_status=str(row["offering_status"]),
        enrollment_status=str(row["status"]),
        enrolled_at=to_datetime(row.get("enrolled_at")),
        dropped_at=to_datetime(row.get("dropped_at")),
        drop_reason=row.get("drop_reason"),
        usual_score=to_decimal(row.get("usual_score")),
        exam_score=to_decimal(row.get("exam_score")),
        final_score=to_decimal(row.get("final_score")),
        grade_point=to_decimal(row.get("grade_point")),
        grade_status=row.get("grade_status"),
    )


def _student_grade(row: dict[str, Any]) -> StudentGradeDTO:
    return StudentGradeDTO(
        grade_id=int(row["grade_id"]),
        offering_id=int(row["offering_id"]),
        semester_id=int(row["semester_id"]) if row.get("semester_id") is not None else None,
        semester_code=row.get("semester_code"),
        course_code=str(row["course_code_snapshot"]),
        course_name=str(row["course_name_snapshot"]),
        credits=to_decimal(row["credits_snapshot"]),
        usual_score=to_decimal(row.get("usual_score")),
        exam_score=to_decimal(row.get("exam_score")),
        final_score=to_decimal(row.get("final_score")),
        grade_point=to_decimal(row.get("grade_point")),
        grade_status=str(row["status"]),
        enrollment_status=str(row["enrollment_status"]),
    )


def _roster_student(row: dict[str, Any]) -> RosterStudentDTO:
    return RosterStudentDTO(
        enrollment_id=int(row["enrollment_id"]),
        student_id=int(row["student_id"]),
        student_no=str(row["student_no"]),
        full_name=str(row["full_name"]),
        class_code=row.get("class_code"),
        enrollment_status=str(row["enrollment_status"]),
        grade_id=int(row["grade_id"]) if row.get("grade_id") is not None else None,
        usual_score=to_decimal(row.get("usual_score")),
        exam_score=to_decimal(row.get("exam_score")),
        final_score=to_decimal(row.get("final_score")),
        grade_point=to_decimal(row.get("grade_point")),
        grade_status=row.get("grade_status"),
        grade_version=(
            int(row["grade_version"]) if row.get("grade_version") is not None else None
        ),
    )


def _grade_change(row: dict[str, Any]) -> GradeChangeDTO:
    return GradeChangeDTO(
        change_id=int(row["change_id"]),
        grade_id=int(row["grade_id"]),
        student_id=int(row["student_id"]),
        student_no=row.get("student_no"),
        student_name=row.get("student_name"),
        offering_id=int(row["offering_id"]),
        course_code=row.get("course_code_snapshot"),
        course_name=row.get("course_name_snapshot"),
        old_score=to_decimal(row.get("old_score")),
        new_score=to_decimal(row["new_score"]),
        reason=str(row["reason"]),
        request_status=str(row["request_status"]),
        requested_by=(
            int(row["requested_by"]) if row.get("requested_by") is not None else None
        ),
        requested_at=to_datetime(row.get("requested_at")),
        reviewed_by=(
            int(row["reviewed_by"]) if row.get("reviewed_by") is not None else None
        ),
        reviewed_at=to_datetime(row.get("reviewed_at")),
        review_remark=row.get("review_remark"),
    )


class AcademicQueryService(BaseQueryService):
    def list_student_enrollments(
        self, student_id: int, request: StudentCourseQueryRequest
    ) -> PageResult[EnrollmentDetailDTO]:
        rows, total = AcademicRepository(self._uow).list_student_enrollment_rows(
            student_id, request.page, request.semester_id, active_only=True
        )
        return PageResult.of([_enrollment_detail(row) for row in rows], total, request.page)

    def list_student_grades(
        self, student_id: int, request: StudentCourseQueryRequest
    ) -> PageResult[StudentGradeDTO]:
        rows, total = AcademicRepository(self._uow).list_student_grade_rows(
            student_id, request.page, request.semester_id, only_published=True
        )
        return PageResult.of([_student_grade(row) for row in rows], total, request.page)

    def list_roster(self, request: RosterQueryRequest) -> PageResult[RosterStudentDTO]:
        rows, total = AcademicRepository(self._uow).list_roster_rows(
            request.offering_id, request.page
        )
        return PageResult.of([_roster_student(row) for row in rows], total, request.page)

    def list_grade_changes(
        self, request: GradeChangeQueryRequest
    ) -> PageResult[GradeChangeDTO]:
        rows, total = AcademicRepository(self._uow).list_grade_change_rows(
            request.page, request.grade_id, request.offering_id, request.status
        )
        return PageResult.of([_grade_change(row) for row in rows], total, request.page)
