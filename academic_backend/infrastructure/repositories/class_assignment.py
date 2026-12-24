"""行政班课程分配持久化。"""

from __future__ import annotations

from typing import Any

from academic_backend.infrastructure.repositories.base import BaseRepository


class ClassCourseAssignmentRepository(BaseRepository):
    def get_for_class_offering(
        self, class_id: int, offering_id: int
    ) -> dict[str, Any] | None:
        return self._query_one(
            "SELECT * FROM class_course_assignment "
            "WHERE class_id = $1 AND offering_id = $2",
            (class_id, offering_id),
        )

    def insert(
        self, *, class_id: int, offering_id: int, assigned_by: int | None
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO class_course_assignment "
                "(class_id, offering_id, assigned_by) VALUES ($1, $2, $3) "
                "RETURNING assignment_id",
                (class_id, offering_id, assigned_by),
            )
        )
