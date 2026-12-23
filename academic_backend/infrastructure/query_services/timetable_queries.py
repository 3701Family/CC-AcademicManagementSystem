"""课表与当前归属只读查询服务。"""

from __future__ import annotations

from typing import Any

from academic_backend.infrastructure.query_services.base import BaseQueryService
from academic_backend.infrastructure.repositories.mapping import to_decimal
from academic_backend.infrastructure.repositories.organization import OrganizationRepository
from academic_backend.infrastructure.repositories.teaching import TeachingRepository
from academic_backend.interfaces.dto.timetable import (
    StudentAffiliationDTO,
    TimetableEntryDTO,
    TimetableQueryRequest,
)
from academic_backend.interfaces.errors import NotFoundError, ValidationError

_TIMETABLE_SELECT = """
SELECT sc.schedule_id, sc.offering_id, o.semester_id, sem.semester_code,
       o.course_id, o.course_code_snapshot, o.course_name_snapshot, o.section_no,
       o.credits_snapshot, o.status AS offering_status, pp.full_name AS teacher_name,
       sc.classroom_id, cr.building, cr.room_number, sc.weekday, sc.start_period,
       sc.end_period, sc.start_week, sc.end_week, sc.schedule_type
FROM schedule sc
JOIN course_offering o ON o.offering_id = sc.offering_id
JOIN semester sem ON sem.semester_id = o.semester_id
JOIN classroom cr ON cr.classroom_id = sc.classroom_id
LEFT JOIN teacher pt ON pt.teacher_id = o.primary_teacher_id
LEFT JOIN person pp ON pp.person_id = pt.person_id
"""


def _entry(row: dict[str, Any]) -> TimetableEntryDTO:
    return TimetableEntryDTO(
        schedule_id=int(row["schedule_id"]),
        offering_id=int(row["offering_id"]),
        semester_id=int(row["semester_id"]),
        semester_code=row.get("semester_code"),
        course_id=int(row["course_id"]),
        course_code=str(row["course_code_snapshot"]),
        course_name=str(row["course_name_snapshot"]),
        section_no=str(row["section_no"]),
        credits=to_decimal(row["credits_snapshot"]),
        offering_status=str(row["offering_status"]),
        teacher_name=row.get("teacher_name"),
        classroom_id=int(row["classroom_id"]),
        building=str(row["building"]),
        room_number=str(row["room_number"]),
        weekday=int(row["weekday"]),
        start_period=int(row["start_period"]),
        end_period=int(row["end_period"]),
        start_week=int(row["start_week"]),
        end_week=int(row["end_week"]),
        schedule_type=row.get("schedule_type"),
    )


class TimetableQueryService(BaseQueryService):
    def _resolve_semester(self, semester_id: int | None) -> int:
        if semester_id is not None:
            semester = TeachingRepository(self._uow).get_semester(semester_id)
            if semester is None:
                raise NotFoundError("学期不存在", {"semester_id": semester_id})
            return semester.semester_id
        semester = TeachingRepository(self._uow).get_current_semester()
        if semester is None:
            raise NotFoundError("尚未设置当前学期")
        return semester.semester_id

    @staticmethod
    def _weekday(weekday: int | None) -> int | None:
        if weekday is None:
            return None
        if not 1 <= weekday <= 7:
            raise ValidationError("weekday 必须在 1-7 之间")
        return weekday

    def student_timetable(
        self, student_id: int, request: TimetableQueryRequest
    ) -> list[TimetableEntryDTO]:
        semester_id = self._resolve_semester(request.semester_id)
        weekday = self._weekday(request.weekday)
        conditions = [
            "e.student_id = $1",
            "e.status IN ('enrolled', 'completed')",
            "o.semester_id = $2",
        ]
        params: list[Any] = [student_id, semester_id]
        if weekday is not None:
            params.append(weekday)
            conditions.append(f"sc.weekday = ${len(params)}")
        rows = self._query(
            f"{_TIMETABLE_SELECT} JOIN enrollment e ON e.offering_id = o.offering_id "
            f"WHERE {' AND '.join(conditions)} "
            "ORDER BY sc.weekday, sc.start_period, sc.start_week, sc.schedule_id",
            tuple(params),
        )
        return [_entry(row) for row in rows]

    def teacher_timetable(
        self, teacher_id: int, request: TimetableQueryRequest
    ) -> list[TimetableEntryDTO]:
        semester_id = self._resolve_semester(request.semester_id)
        weekday = self._weekday(request.weekday)
        conditions = [
            "ot.teacher_id = $1",
            "o.semester_id = $2",
            "o.status <> 'cancelled'",
        ]
        params: list[Any] = [teacher_id, semester_id]
        if weekday is not None:
            params.append(weekday)
            conditions.append(f"sc.weekday = ${len(params)}")
        rows = self._query(
            f"{_TIMETABLE_SELECT} JOIN offering_teacher ot ON ot.offering_id = o.offering_id "
            f"WHERE {' AND '.join(conditions)} "
            "ORDER BY sc.weekday, sc.start_period, sc.start_week, sc.schedule_id",
            tuple(params),
        )
        return [_entry(row) for row in rows]

    def classroom_timetable(
        self, classroom_id: int, request: TimetableQueryRequest
    ) -> list[TimetableEntryDTO]:
        semester_id = self._resolve_semester(request.semester_id)
        weekday = self._weekday(request.weekday)
        conditions = [
            "sc.classroom_id = $1",
            "o.semester_id = $2",
            "o.status <> 'cancelled'",
        ]
        params: list[Any] = [classroom_id, semester_id]
        if weekday is not None:
            params.append(weekday)
            conditions.append(f"sc.weekday = ${len(params)}")
        rows = self._query(
            f"{_TIMETABLE_SELECT} WHERE {' AND '.join(conditions)} "
            "ORDER BY sc.weekday, sc.start_period, sc.start_week, sc.schedule_id",
            tuple(params),
        )
        return [_entry(row) for row in rows]

    def student_affiliation(self, student_id: int) -> StudentAffiliationDTO:
        row = OrganizationRepository(self._uow).get_student_row(student_id)
        if row is None:
            raise NotFoundError("学生不存在", {"student_id": student_id})
        return StudentAffiliationDTO(
            student_id=int(row["student_id"]),
            student_no=str(row["student_no"]),
            full_name=str(row["full_name"]),
            college_id=int(row["college_id"]) if row.get("college_id") is not None else None,
            college_name=row.get("college_name"),
            major_id=int(row["major_id"]),
            major_name=row.get("major_name"),
            class_id=(
                int(row["current_class_id"])
                if row.get("current_class_id") is not None
                else None
            ),
            class_code=row.get("class_code"),
            class_name=row.get("class_name"),
            grade_year=int(row["grade_year"]) if row.get("grade_year") is not None else None,
            admission_year=int(row["admission_year"]),
            expected_graduation_year=(
                int(row["expected_graduation_year"])
                if row.get("expected_graduation_year") is not None
                else None
            ),
            study_status=str(row["study_status"]),
        )
