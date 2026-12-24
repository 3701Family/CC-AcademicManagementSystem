"""学业过程 Repository。"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from academic_backend.domain.academic.entities import (
    CourseEvaluation,
    Enrollment,
    EnrollmentStatusChange,
    Grade,
    GradeChange,
)
from academic_backend.infrastructure.repositories.base import BaseRepository
from academic_backend.infrastructure.repositories.mapping import (
    to_bool,
    to_datetime,
    to_decimal,
    to_int,
)
from academic_backend.interfaces.dto.common import PageRequest

_ENROLLMENT_SELECT = """
SELECT e.*, o.semester_id, o.course_id, o.course_code_snapshot, o.course_name_snapshot,
       o.credits_snapshot, o.section_no, o.status AS offering_status,
       sem.semester_code, g.usual_score, g.exam_score, g.final_score, g.grade_point,
       g.status AS grade_status
FROM enrollment e
JOIN course_offering o ON o.offering_id = e.offering_id
JOIN semester sem ON sem.semester_id = o.semester_id
LEFT JOIN grade g ON g.enrollment_id = e.enrollment_id
"""

_GRADE_SELECT = """
SELECT g.*, o.course_code_snapshot, o.course_name_snapshot, o.credits_snapshot,
       o.semester_id, sem.semester_code, e.status AS enrollment_status
FROM grade g
JOIN enrollment e ON e.enrollment_id = g.enrollment_id
JOIN course_offering o ON o.offering_id = g.offering_id
LEFT JOIN semester sem ON sem.semester_id = o.semester_id
"""

_ROSTER_SELECT = """
SELECT e.enrollment_id, e.student_id, e.status AS enrollment_status,
       s.student_no, p.full_name, cg.class_code,
       g.grade_id, g.usual_score, g.exam_score, g.final_score, g.grade_point,
       g.status AS grade_status, g.version AS grade_version
FROM enrollment e
JOIN student s ON s.student_id = e.student_id
JOIN person p ON p.person_id = s.person_id
LEFT JOIN class_group cg ON cg.class_id = s.current_class_id
LEFT JOIN grade g ON g.enrollment_id = e.enrollment_id
"""

_GRADE_CHANGE_SELECT = """
SELECT gc.*, g.student_id, g.offering_id, s.student_no, p.full_name AS student_name,
       o.course_code_snapshot, o.course_name_snapshot
FROM grade_change gc
JOIN grade g ON g.grade_id = gc.grade_id
JOIN enrollment e ON e.enrollment_id = g.enrollment_id
JOIN student s ON s.student_id = g.student_id
JOIN person p ON p.person_id = s.person_id
JOIN course_offering o ON o.offering_id = g.offering_id
"""


class AcademicRepository(BaseRepository):
    # ------------------------------------------------------------- enrollment
    def get_enrollment(self, enrollment_id: int) -> Enrollment | None:
        row = self._query_one("SELECT * FROM enrollment WHERE enrollment_id = $1", (enrollment_id,))
        return self._enrollment(row) if row else None

    def get_enrollment_by_student_offering(
        self, student_id: int, offering_id: int
    ) -> Enrollment | None:
        row = self._query_one(
            "SELECT * FROM enrollment WHERE student_id = $1 AND offering_id = $2",
            (student_id, offering_id),
        )
        return self._enrollment(row) if row else None

    def insert_enrollment(self, student_id: int, offering_id: int) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO enrollment (student_id, offering_id) VALUES ($1, $2) "
                "RETURNING enrollment_id",
                (student_id, offering_id),
            )
        )

    def update_enrollment_status(
        self,
        enrollment_id: int,
        status: str,
        *,
        dropped_at: datetime | None = None,
        drop_reason: str | None = None,
    ) -> None:
        self._execute(
            "UPDATE enrollment SET status = $1, dropped_at = $2, drop_reason = $3, "
            "status_updated_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP "
            "WHERE enrollment_id = $4",
            (status, dropped_at, drop_reason, enrollment_id),
        )

    def insert_enrollment_status_change(
        self,
        enrollment_id: int,
        from_status: str | None,
        to_status: str,
        reason: str | None,
        changed_by: int | None,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO enrollment_status_change "
                "(enrollment_id, from_status, to_status, reason, changed_by) "
                "VALUES ($1, $2, $3, $4, $5) RETURNING change_id",
                (enrollment_id, from_status, to_status, reason, changed_by),
            )
        )

    def list_enrollment_status_changes(
        self, enrollment_id: int
    ) -> list[EnrollmentStatusChange]:
        rows = self._query(
            "SELECT * FROM enrollment_status_change WHERE enrollment_id = $1 "
            "ORDER BY change_id",
            (enrollment_id,),
        )
        return [self._status_change(row) for row in rows]

    def list_student_offering_ids(self, student_id: int) -> list[int]:
        rows = self._query(
            "SELECT offering_id FROM enrollment WHERE student_id = $1 "
            "AND status IN ('enrolled', 'completed')",
            (student_id,),
        )
        return [int(row["offering_id"]) for row in rows]

    def list_student_schedule_conflicts(
        self,
        student_id: int,
        *,
        semester_id: int,
        weekday: int,
        start_period: int,
        end_period: int,
        start_week: int,
        end_week: int,
    ) -> list[dict[str, Any]]:
        """active（enrolled）选课中与指定星期/节次/周次重叠的排课。"""

        return self._query(
            "SELECT s.schedule_id, s.offering_id, s.weekday, s.start_period, "
            "       s.end_period, s.start_week, s.end_week, "
            "       o.course_code_snapshot, o.course_name_snapshot, o.section_no "
            "FROM schedule s "
            "JOIN course_offering o ON o.offering_id = s.offering_id "
            "JOIN enrollment e ON e.offering_id = o.offering_id "
            "WHERE e.student_id = $1 AND o.semester_id = $2 "
            "  AND e.status = 'enrolled' AND s.weekday = $3 "
            "  AND s.start_period <= $5 AND s.end_period >= $4 "
            "  AND s.start_week <= $7 AND s.end_week >= $6 "
            "ORDER BY s.schedule_id",
            (
                student_id,
                semester_id,
                weekday,
                start_period,
                end_period,
                start_week,
                end_week,
            ),
        )

    def list_student_enrollment_rows(
        self,
        student_id: int,
        page: PageRequest,
        semester_id: int | None = None,
        active_only: bool = True,
    ) -> tuple[list[dict[str, Any]], int]:
        conditions = ["e.student_id = $1"]
        params: list[Any] = [student_id]
        if active_only:
            conditions.append("e.status IN ('enrolled', 'completed')")
        if semester_id is not None:
            params.append(semester_id)
            conditions.append(f"o.semester_id = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}"
        total = int(
            self._scalar(
                "SELECT COUNT(*) FROM enrollment e JOIN course_offering o "
                f"ON o.offering_id = e.offering_id{where}",
                tuple(params),
                0,
            )
        )
        rows = self._query(
            f"{_ENROLLMENT_SELECT}{where} ORDER BY e.enrollment_id DESC "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return rows, total

    def list_active_enrollment_grades(self, offering_id: int) -> list[dict[str, Any]]:
        return self._query(
            "SELECT e.enrollment_id, e.student_id, e.status AS enrollment_status, "
            "g.grade_id, g.final_score, g.status AS grade_status "
            "FROM enrollment e LEFT JOIN grade g ON g.enrollment_id = e.enrollment_id "
            "WHERE e.offering_id = $1 AND e.status = 'enrolled' ORDER BY e.enrollment_id",
            (offering_id,),
        )

    def complete_enrollments_for_offering(self, offering_id: int) -> int:
        result = self._execute(
            "UPDATE enrollment SET status = 'completed', dropped_at = NULL, "
            "status_updated_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP "
            "WHERE offering_id = $1 AND status = 'enrolled'",
            (offering_id,),
        )
        return int(result.affected_rows or 0)

    # ------------------------------------------------------------------ grade
    def insert_grade(self, enrollment_id: int, student_id: int, offering_id: int) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO grade (enrollment_id, student_id, offering_id) "
                "VALUES ($1, $2, $3) RETURNING grade_id",
                (enrollment_id, student_id, offering_id),
            )
        )

    def get_grade(self, grade_id: int) -> Grade | None:
        row = self._query_one("SELECT * FROM grade WHERE grade_id = $1", (grade_id,))
        return self._grade(row) if row else None

    def get_grade_by_enrollment(self, enrollment_id: int) -> Grade | None:
        row = self._query_one("SELECT * FROM grade WHERE enrollment_id = $1", (enrollment_id,))
        return self._grade(row) if row else None

    def update_grade_scores(
        self,
        grade_id: int,
        *,
        usual_score: Decimal,
        exam_score: Decimal,
        final_score: Decimal,
        grade_point: Decimal,
        status: str,
        entered_by: int,
    ) -> None:
        self._execute(
            "UPDATE grade SET usual_score = $1, exam_score = $2, final_score = $3, "
            "grade_point = $4, status = $5, entered_by = $6, entered_at = CURRENT_TIMESTAMP, "
            "updated_at = CURRENT_TIMESTAMP, version = version + 1 WHERE grade_id = $7",
            (
                usual_score,
                exam_score,
                final_score,
                grade_point,
                status,
                entered_by,
                grade_id,
            ),
        )

    def update_grade_status(self, grade_id: int, status: str) -> None:
        self._execute(
            "UPDATE grade SET status = $1, updated_at = CURRENT_TIMESTAMP WHERE grade_id = $2",
            (status, grade_id),
        )

    def update_grade_final(
        self, grade_id: int, final_score: Decimal, grade_point: Decimal
    ) -> None:
        self._execute(
            "UPDATE grade SET final_score = $1, grade_point = $2, updated_at = CURRENT_TIMESTAMP, "
            "version = version + 1 WHERE grade_id = $3",
            (final_score, grade_point, grade_id),
        )

    def list_student_grade_rows(
        self,
        student_id: int,
        page: PageRequest,
        semester_id: int | None = None,
        only_published: bool = True,
    ) -> tuple[list[dict[str, Any]], int]:
        conditions = ["g.student_id = $1"]
        params: list[Any] = [student_id]
        if only_published:
            conditions.append("g.status = 'published'")
        if semester_id is not None:
            params.append(semester_id)
            conditions.append(f"o.semester_id = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}"
        total = int(
            self._scalar(
                "SELECT COUNT(*) FROM grade g JOIN enrollment e ON e.enrollment_id = g.enrollment_id "
                f"JOIN course_offering o ON o.offering_id = g.offering_id{where}",
                tuple(params),
                0,
            )
        )
        rows = self._query(
            f"{_GRADE_SELECT}{where} ORDER BY g.grade_id DESC "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return rows, total

    def list_passed_course_scores(self, student_id: int) -> list[dict[str, Any]]:
        return self._query(
            "SELECT o.course_id, g.final_score FROM grade g "
            "JOIN enrollment e ON e.enrollment_id = g.enrollment_id "
            "JOIN course_offering o ON o.offering_id = g.offering_id "
            "WHERE g.student_id = $1 AND g.status = 'published' AND e.status = 'completed' "
            "AND g.final_score IS NOT NULL",
            (student_id,),
        )

    # ------------------------------------------------------------- grade change
    def insert_grade_change(
        self,
        grade_id: int,
        old_score: Decimal | None,
        new_score: Decimal,
        reason: str,
        requested_by: int | None,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO grade_change (grade_id, old_score, new_score, reason, requested_by) "
                "VALUES ($1, $2, $3, $4, $5) RETURNING change_id",
                (grade_id, old_score, new_score, reason, requested_by),
            )
        )

    def get_grade_change(self, change_id: int) -> GradeChange | None:
        row = self._query_one("SELECT * FROM grade_change WHERE change_id = $1", (change_id,))
        return self._grade_change(row) if row else None

    def get_pending_grade_change(self, grade_id: int) -> GradeChange | None:
        row = self._query_one(
            "SELECT * FROM grade_change WHERE grade_id = $1 AND request_status = 'pending' "
            "ORDER BY change_id DESC",
            (grade_id,),
        )
        return self._grade_change(row) if row else None

    def review_grade_change(
        self,
        change_id: int,
        status: str,
        reviewed_by: int | None,
        remark: str | None,
    ) -> None:
        self._execute(
            "UPDATE grade_change SET request_status = $1, reviewed_by = $2, "
            "reviewed_at = CURRENT_TIMESTAMP, review_remark = $3 WHERE change_id = $4",
            (status, reviewed_by, remark, change_id),
        )

    def list_grade_change_rows(
        self,
        page: PageRequest,
        grade_id: int | None = None,
        offering_id: int | None = None,
        status: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        conditions: list[str] = []
        params: list[Any] = []
        if grade_id is not None:
            params.append(grade_id)
            conditions.append(f"gc.grade_id = ${len(params)}")
        if offering_id is not None:
            params.append(offering_id)
            conditions.append(f"g.offering_id = ${len(params)}")
        if status:
            params.append(status)
            conditions.append(f"gc.request_status = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(
            self._scalar(
                "SELECT COUNT(*) FROM grade_change gc JOIN grade g ON g.grade_id = gc.grade_id"
                f"{where}",
                tuple(params),
                0,
            )
        )
        rows = self._query(
            f"{_GRADE_CHANGE_SELECT}{where} ORDER BY gc.change_id DESC "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return rows, total

    # -------------------------------------------------------------- evaluation
    def get_evaluation(self, student_id: int, offering_id: int) -> CourseEvaluation | None:
        row = self._query_one(
            "SELECT * FROM course_evaluation WHERE student_id = $1 AND offering_id = $2",
            (student_id, offering_id),
        )
        return self._evaluation(row) if row else None

    def insert_evaluation(
        self,
        *,
        student_id: int,
        offering_id: int,
        enrollment_id: int,
        teaching_score: int,
        content_score: int,
        workload_score: int,
        comment_text: str | None,
        anonymous: bool,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO course_evaluation (student_id, offering_id, enrollment_id, "
                "teaching_score, content_score, workload_score, comment_text, anonymous) "
                "VALUES ($1, $2, $3, $4, $5, $6, $7, $8) RETURNING evaluation_id",
                (
                    student_id,
                    offering_id,
                    enrollment_id,
                    teaching_score,
                    content_score,
                    workload_score,
                    comment_text,
                    anonymous,
                ),
            )
        )

    # ---------------------------------------------------------------- roster
    def list_roster_rows(
        self, offering_id: int, page: PageRequest
    ) -> tuple[list[dict[str, Any]], int]:
        total = int(
            self._scalar(
                "SELECT COUNT(*) FROM enrollment e WHERE e.offering_id = $1 "
                "AND e.status IN ('enrolled', 'completed')",
                (offering_id,),
                0,
            )
        )
        rows = self._query(
            f"{_ROSTER_SELECT} WHERE e.offering_id = $1 "
            "AND e.status IN ('enrolled', 'completed') ORDER BY s.student_no "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            (offering_id,),
        )
        return rows, total

    def list_all_roster_rows(self, offering_id: int) -> list[dict[str, Any]]:
        return self._query(
            f"{_ROSTER_SELECT} WHERE e.offering_id = $1 "
            "AND e.status IN ('enrolled', 'completed') ORDER BY s.student_no",
            (offering_id,),
        )

    # --------------------------------------------------------------- mapping
    @staticmethod
    def _enrollment(row: dict[str, Any]) -> Enrollment:
        return Enrollment(
            enrollment_id=int(row["enrollment_id"]),
            student_id=int(row["student_id"]),
            offering_id=int(row["offering_id"]),
            status=str(row["status"]),
            enrolled_at=to_datetime(row.get("enrolled_at")),
            dropped_at=to_datetime(row.get("dropped_at")),
            drop_reason=row.get("drop_reason"),
            status_updated_at=to_datetime(row.get("status_updated_at")),
            created_at=to_datetime(row.get("created_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )

    @staticmethod
    def _status_change(row: dict[str, Any]) -> EnrollmentStatusChange:
        return EnrollmentStatusChange(
            change_id=int(row["change_id"]),
            enrollment_id=int(row["enrollment_id"]),
            from_status=row.get("from_status"),
            to_status=str(row["to_status"]),
            reason=row.get("reason"),
            changed_by=to_int(row.get("changed_by")),
            changed_at=to_datetime(row.get("changed_at")),
        )

    @staticmethod
    def _grade(row: dict[str, Any]) -> Grade:
        return Grade(
            grade_id=int(row["grade_id"]),
            enrollment_id=int(row["enrollment_id"]),
            student_id=int(row["student_id"]),
            offering_id=int(row["offering_id"]),
            usual_score=to_decimal(row.get("usual_score")),
            exam_score=to_decimal(row.get("exam_score")),
            final_score=to_decimal(row.get("final_score")),
            grade_point=to_decimal(row.get("grade_point")),
            status=str(row["status"]),
            entered_by=to_int(row.get("entered_by")),
            entered_at=to_datetime(row.get("entered_at")),
            updated_at=to_datetime(row.get("updated_at")),
            version=int(row.get("version", 1)),
        )

    @staticmethod
    def _grade_change(row: dict[str, Any]) -> GradeChange:
        return GradeChange(
            change_id=int(row["change_id"]),
            grade_id=int(row["grade_id"]),
            old_score=to_decimal(row.get("old_score")),
            new_score=to_decimal(row["new_score"]),
            reason=str(row["reason"]),
            request_status=str(row["request_status"]),
            requested_by=to_int(row.get("requested_by")),
            requested_at=to_datetime(row.get("requested_at")),
            reviewed_by=to_int(row.get("reviewed_by")),
            reviewed_at=to_datetime(row.get("reviewed_at")),
            review_remark=row.get("review_remark"),
        )

    @staticmethod
    def _evaluation(row: dict[str, Any]) -> CourseEvaluation:
        return CourseEvaluation(
            evaluation_id=int(row["evaluation_id"]),
            student_id=int(row["student_id"]),
            offering_id=int(row["offering_id"]),
            enrollment_id=int(row["enrollment_id"]),
            teaching_score=int(row["teaching_score"]),
            content_score=int(row["content_score"]),
            workload_score=int(row["workload_score"]),
            comment_text=row.get("comment_text"),
            anonymous=to_bool(row.get("anonymous")),
            submitted_at=to_datetime(row.get("submitted_at")),
        )
