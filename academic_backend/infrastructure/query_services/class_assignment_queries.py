"""行政班课程分配只读查询。"""

from __future__ import annotations

from typing import Any

from academic_backend.infrastructure.query_services.base import BaseQueryService
from academic_backend.infrastructure.repositories.mapping import to_datetime, to_int
from academic_backend.interfaces.dto.class_assignment import (
    ClassCourseAssignmentDTO,
    ClassCourseAssignmentQueryRequest,
)
from academic_backend.interfaces.dto.common import PageResult


def _dto(row: dict[str, Any]) -> ClassCourseAssignmentDTO:
    return ClassCourseAssignmentDTO(
        assignment_id=int(row["assignment_id"]),
        class_id=int(row["class_id"]),
        class_code=row.get("class_code"),
        class_name=row.get("class_name"),
        offering_id=int(row["offering_id"]),
        course_id=int(row["course_id"]),
        course_code=str(row["course_code_snapshot"]),
        course_name=str(row["course_name_snapshot"]),
        section_no=str(row["section_no"]),
        semester_id=int(row["semester_id"]),
        semester_code=row.get("semester_code"),
        assigned_by=to_int(row.get("assigned_by")),
        assigned_at=to_datetime(row.get("assigned_at")),
    )


class ClassCourseAssignmentQueryService(BaseQueryService):
    def list_assignments(
        self, request: ClassCourseAssignmentQueryRequest
    ) -> PageResult[ClassCourseAssignmentDTO]:
        conditions: list[str] = []
        params: list[Any] = []
        if request.class_id is not None:
            params.append(int(request.class_id))
            conditions.append(f"a.class_id = ${len(params)}")
        if request.offering_id is not None:
            params.append(int(request.offering_id))
            conditions.append(f"a.offering_id = ${len(params)}")
        if request.semester_id is not None:
            params.append(int(request.semester_id))
            conditions.append(f"o.semester_id = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(
            self._scalar(
                "SELECT COUNT(*) FROM class_course_assignment a "
                "JOIN course_offering o ON o.offering_id = a.offering_id"
                + where,
                tuple(params),
                0,
            )
        )
        rows = self._query(
            "SELECT a.*, cg.class_code, cg.class_name, o.course_id, "
            "       o.course_code_snapshot, o.course_name_snapshot, o.section_no, "
            "       o.semester_id, s.semester_code "
            "FROM class_course_assignment a "
            "JOIN class_group cg ON cg.class_id = a.class_id "
            "JOIN course_offering o ON o.offering_id = a.offering_id "
            "JOIN semester s ON s.semester_id = o.semester_id"
            + where
            + f" ORDER BY a.assignment_id DESC LIMIT {request.page.limit} "
            f"OFFSET {request.page.offset}",
            tuple(params),
        )
        return PageResult.of([_dto(row) for row in rows], total, request.page)
