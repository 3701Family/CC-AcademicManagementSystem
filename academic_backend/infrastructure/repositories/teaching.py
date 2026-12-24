"""教学资源 Repository。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from academic_backend.domain.teaching.entities import (
    Classroom,
    Course,
    CourseOffering,
    OfferingTeacher,
    Prerequisite,
    Schedule,
    Semester,
)
from academic_backend.infrastructure.repositories.base import BaseRepository
from academic_backend.infrastructure.repositories.mapping import (
    to_bool,
    to_date,
    to_datetime,
    to_decimal,
)
from academic_backend.interfaces.dto.common import PageRequest

_COURSE_SELECT = """
SELECT c.*, col.college_name FROM course c
JOIN college col ON col.college_id = c.college_id
"""

_OFFERING_SELECT = """
SELECT o.*, s.semester_code, t.employee_no AS primary_teacher_no,
       p.full_name AS primary_teacher_name
FROM course_offering o
JOIN semester s ON s.semester_id = o.semester_id
JOIN course c ON c.course_id = o.course_id
LEFT JOIN teacher t ON t.teacher_id = o.primary_teacher_id
LEFT JOIN person p ON p.person_id = t.person_id
"""

_SCHEDULE_SELECT = """
SELECT sc.*, o.course_code_snapshot, o.course_name_snapshot,
       cr.building, cr.room_number
FROM schedule sc
JOIN course_offering o ON o.offering_id = sc.offering_id
JOIN classroom cr ON cr.classroom_id = sc.classroom_id
"""


class TeachingRepository(BaseRepository):
    # ----------------------------------------------------------------- course
    def insert_course(
        self,
        *,
        course_code: str,
        course_name: str,
        college_id: int,
        credits: Decimal,
        total_hours: int,
        course_type: str | None,
        description: str | None,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO course (course_code, course_name, college_id, credits, "
                "total_hours, course_type, description) VALUES ($1, $2, $3, $4, $5, $6, $7) "
                "RETURNING course_id",
                (
                    course_code,
                    course_name,
                    college_id,
                    credits,
                    total_hours,
                    course_type,
                    description,
                ),
            )
        )

    def get_course(self, course_id: int) -> Course | None:
        row = self._query_one("SELECT * FROM course WHERE course_id = $1", (course_id,))
        return self._course(row) if row else None

    def get_course_by_code(self, course_code: str) -> Course | None:
        row = self._query_one("SELECT * FROM course WHERE course_code = $1", (course_code,))
        return self._course(row) if row else None

    def get_course_row(self, course_id: int) -> dict[str, Any] | None:
        return self._query_one(f"{_COURSE_SELECT} WHERE c.course_id = $1", (course_id,))

    def list_course_rows(
        self,
        page: PageRequest,
        keyword: str | None = None,
        college_id: int | None = None,
        status: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        conditions: list[str] = []
        params: list[Any] = []
        if keyword:
            params.append(f"%{keyword.strip().lower()}%")
            index = len(params)
            conditions.append(
                f"(LOWER(c.course_name) LIKE ${index} OR LOWER(c.course_code) LIKE ${index})"
            )
        if college_id is not None:
            params.append(college_id)
            conditions.append(f"c.college_id = ${len(params)}")
        if status:
            params.append(status)
            conditions.append(f"c.status = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(self._scalar(f"SELECT COUNT(*) FROM course c{where}", tuple(params), 0))
        rows = self._query(
            f"{_COURSE_SELECT}{where} ORDER BY c.course_id "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return rows, total

    # ---------------------------------------------------------- prerequisite
    def insert_prerequisite(
        self, course_id: int, prerequisite_course_id: int, min_score: Decimal
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO prerequisite (course_id, prerequisite_course_id, min_score) "
                "VALUES ($1, $2, $3) RETURNING prerequisite_id",
                (course_id, prerequisite_course_id, min_score),
            )
        )

    def get_prerequisite(
        self, course_id: int, prerequisite_course_id: int
    ) -> Prerequisite | None:
        row = self._query_one(
            "SELECT * FROM prerequisite WHERE course_id = $1 AND prerequisite_course_id = $2",
            (course_id, prerequisite_course_id),
        )
        return self._prerequisite(row) if row else None

    def list_prerequisite_rows(self, course_id: int) -> list[dict[str, Any]]:
        return self._query(
            "SELECT p.*, c.course_code, c.course_name, "
            "pc.course_code AS prerequisite_course_code, "
            "pc.course_name AS prerequisite_course_name "
            "FROM prerequisite p JOIN course c ON c.course_id = p.course_id "
            "JOIN course pc ON pc.course_id = p.prerequisite_course_id "
            "WHERE p.course_id = $1 ORDER BY p.prerequisite_id",
            (course_id,),
        )

    # --------------------------------------------------------------- semester
    def insert_semester(
        self,
        *,
        semester_code: str,
        academic_year: str,
        term: int,
        start_date: date,
        end_date: date,
        selection_start: date | None,
        selection_end: date | None,
        grade_entry_start: date | None,
        grade_entry_end: date | None,
        is_current: bool,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO semester (semester_code, academic_year, term, start_date, "
                "end_date, selection_start, selection_end, grade_entry_start, grade_entry_end, "
                "is_current) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10) "
                "RETURNING semester_id",
                (
                    semester_code,
                    academic_year,
                    term,
                    start_date,
                    end_date,
                    selection_start,
                    selection_end,
                    grade_entry_start,
                    grade_entry_end,
                    is_current,
                ),
            )
        )

    def get_semester(self, semester_id: int) -> Semester | None:
        row = self._query_one("SELECT * FROM semester WHERE semester_id = $1", (semester_id,))
        return self._semester(row) if row else None

    def get_semester_by_code(self, semester_code: str) -> Semester | None:
        row = self._query_one(
            "SELECT * FROM semester WHERE semester_code = $1", (semester_code,)
        )
        return self._semester(row) if row else None

    def get_current_semester(self) -> Semester | None:
        row = self._query_one("SELECT * FROM semester WHERE is_current = true ORDER BY semester_id DESC")
        return self._semester(row) if row else None

    def list_semester_rows(
        self,
        page: PageRequest,
        status: str | None = None,
        is_current: bool | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        conditions: list[str] = []
        params: list[Any] = []
        if status:
            params.append(status)
            conditions.append(f"status = ${len(params)}")
        if is_current is not None:
            params.append(is_current)
            conditions.append(f"is_current = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(self._scalar(f"SELECT COUNT(*) FROM semester{where}", tuple(params), 0))
        rows = self._query(
            f"SELECT * FROM semester{where} ORDER BY semester_id DESC "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return rows, total

    def clear_current_semesters(self) -> None:
        self._execute("UPDATE semester SET is_current = false, updated_at = CURRENT_TIMESTAMP WHERE is_current = true")

    def set_current_semester(self, semester_id: int) -> None:
        self._execute(
            "UPDATE semester SET is_current = true, updated_at = CURRENT_TIMESTAMP "
            "WHERE semester_id = $1",
            (semester_id,),
        )

    def update_semester_status(self, semester_id: int, status: str) -> None:
        self._execute(
            "UPDATE semester SET status = $1, updated_at = CURRENT_TIMESTAMP "
            "WHERE semester_id = $2",
            (status, semester_id),
        )

    # -------------------------------------------------------------- classroom
    def insert_classroom(
        self, building: str, room_number: str, capacity: int, room_type: str | None
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO classroom (building, room_number, capacity, room_type) "
                "VALUES ($1, $2, $3, $4) RETURNING classroom_id",
                (building, room_number, capacity, room_type),
            )
        )

    def get_classroom(self, classroom_id: int) -> Classroom | None:
        row = self._query_one("SELECT * FROM classroom WHERE classroom_id = $1", (classroom_id,))
        return self._classroom(row) if row else None

    def get_classroom_by_room(self, building: str, room_number: str) -> Classroom | None:
        row = self._query_one(
            "SELECT * FROM classroom WHERE building = $1 AND room_number = $2",
            (building, room_number),
        )
        return self._classroom(row) if row else None

    def list_classroom_rows(
        self,
        page: PageRequest,
        keyword: str | None = None,
        status: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        conditions: list[str] = []
        params: list[Any] = []
        if keyword:
            params.append(f"%{keyword.strip().lower()}%")
            index = len(params)
            conditions.append(
                f"(LOWER(building) LIKE ${index} OR LOWER(room_number) LIKE ${index})"
            )
        if status:
            params.append(status)
            conditions.append(f"status = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(self._scalar(f"SELECT COUNT(*) FROM classroom{where}", tuple(params), 0))
        rows = self._query(
            f"SELECT * FROM classroom{where} ORDER BY classroom_id "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return rows, total

    def list_active_classroom_rows(self) -> list[dict[str, Any]]:
        return self._query(
            "SELECT * FROM classroom WHERE status = 'active' ORDER BY classroom_id"
        )

    # --------------------------------------------------------------- offering
    def insert_offering(
        self,
        *,
        semester_id: int,
        course_id: int,
        section_no: str,
        capacity: int,
        primary_teacher_id: int | None,
        usual_weight_percent: int,
        exam_weight_percent: int,
        min_students: int,
        exam_type: str | None,
        course_code_snapshot: str,
        course_name_snapshot: str,
        credits_snapshot: Decimal,
        course_type_snapshot: str | None,
        remark: str | None,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO course_offering (semester_id, course_id, section_no, capacity, "
                "primary_teacher_id, usual_weight_percent, exam_weight_percent, min_students, "
                "exam_type, course_code_snapshot, course_name_snapshot, credits_snapshot, "
                "course_type_snapshot, remark) "
                "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14) "
                "RETURNING offering_id",
                (
                    semester_id,
                    course_id,
                    section_no,
                    capacity,
                    primary_teacher_id,
                    usual_weight_percent,
                    exam_weight_percent,
                    min_students,
                    exam_type,
                    course_code_snapshot,
                    course_name_snapshot,
                    credits_snapshot,
                    course_type_snapshot,
                    remark,
                ),
            )
        )

    def get_offering(self, offering_id: int) -> CourseOffering | None:
        row = self._query_one(
            "SELECT * FROM course_offering WHERE offering_id = $1", (offering_id,)
        )
        return self._offering(row) if row else None

    def get_offering_by_section(
        self, semester_id: int, course_id: int, section_no: str
    ) -> CourseOffering | None:
        row = self._query_one(
            "SELECT * FROM course_offering WHERE semester_id = $1 AND course_id = $2 "
            "AND section_no = $3",
            (semester_id, course_id, section_no),
        )
        return self._offering(row) if row else None

    def get_offering_row(self, offering_id: int) -> dict[str, Any] | None:
        return self._query_one(f"{_OFFERING_SELECT} WHERE o.offering_id = $1", (offering_id,))

    def list_offering_rows(
        self,
        page: PageRequest,
        semester_id: int | None = None,
        course_id: int | None = None,
        teacher_id: int | None = None,
        status: str | None = None,
        keyword: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        conditions: list[str] = []
        params: list[Any] = []
        if semester_id is not None:
            params.append(semester_id)
            conditions.append(f"o.semester_id = ${len(params)}")
        if course_id is not None:
            params.append(course_id)
            conditions.append(f"o.course_id = ${len(params)}")
        if teacher_id is not None:
            params.append(teacher_id)
            conditions.append(
                f"EXISTS (SELECT 1 FROM offering_teacher ot WHERE ot.offering_id = o.offering_id "
                f"AND ot.teacher_id = ${len(params)})"
            )
        if status:
            params.append(status)
            conditions.append(f"o.status = ${len(params)}")
        if keyword:
            params.append(f"%{keyword.strip().lower()}%")
            index = len(params)
            conditions.append(
                f"(LOWER(o.course_name_snapshot) LIKE ${index} OR LOWER(o.course_code_snapshot) LIKE ${index})"
            )
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(
            self._scalar(f"SELECT COUNT(*) FROM course_offering o{where}", tuple(params), 0)
        )
        rows = self._query(
            f"{_OFFERING_SELECT}{where} ORDER BY o.offering_id "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return rows, total

    def list_open_offering_rows(self, semester_id: int) -> list[dict[str, Any]]:
        return self._query(
            f"{_OFFERING_SELECT} WHERE o.semester_id = $1 AND o.status = 'open' "
            "ORDER BY o.offering_id",
            (semester_id,),
        )

    def update_offering_status(self, offering_id: int, status: str) -> None:
        self._execute(
            "UPDATE course_offering SET status = $1, updated_at = CURRENT_TIMESTAMP "
            "WHERE offering_id = $2",
            (status, offering_id),
        )

    def update_offering_primary_teacher(
        self, offering_id: int, teacher_id: int | None
    ) -> None:
        self._execute(
            "UPDATE course_offering SET primary_teacher_id = $1, updated_at = CURRENT_TIMESTAMP "
            "WHERE offering_id = $2",
            (teacher_id, offering_id),
        )

    def increment_offering_enrolled(self, offering_id: int) -> int:
        result = self._execute(
            "UPDATE course_offering SET enrolled_count = enrolled_count + 1, "
            "updated_at = CURRENT_TIMESTAMP WHERE offering_id = $1 "
            "AND enrolled_count < capacity",
            (offering_id,),
        )
        return int(result.affected_rows or 0)

    def decrement_offering_enrolled(self, offering_id: int) -> int:
        result = self._execute(
            "UPDATE course_offering SET enrolled_count = enrolled_count - 1, "
            "updated_at = CURRENT_TIMESTAMP WHERE offering_id = $1 AND enrolled_count > 0",
            (offering_id,),
        )
        return int(result.affected_rows or 0)

    # -------------------------------------------------------- offering teacher
    def insert_offering_teacher(
        self,
        offering_id: int,
        teacher_id: int,
        teaching_role: str,
        workload_hours: Decimal,
        assigned_by: int | None,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO offering_teacher (offering_id, teacher_id, teaching_role, "
                "workload_hours, assigned_by) VALUES ($1, $2, $3, $4, $5) "
                "RETURNING offering_teacher_id",
                (offering_id, teacher_id, teaching_role, workload_hours, assigned_by),
            )
        )

    def get_offering_teacher(self, offering_id: int, teacher_id: int) -> OfferingTeacher | None:
        row = self._query_one(
            "SELECT * FROM offering_teacher WHERE offering_id = $1 AND teacher_id = $2",
            (offering_id, teacher_id),
        )
        return self._offering_teacher(row) if row else None

    def update_offering_teacher(
        self, offering_teacher_id: int, teaching_role: str, workload_hours: Decimal
    ) -> None:
        self._execute(
            "UPDATE offering_teacher SET teaching_role = $1, workload_hours = $2 "
            "WHERE offering_teacher_id = $3",
            (teaching_role, workload_hours, offering_teacher_id),
        )

    def list_offering_teacher_rows(self, offering_id: int) -> list[dict[str, Any]]:
        return self._query(
            "SELECT ot.*, t.employee_no, p.full_name AS teacher_name, "
            "o.primary_teacher_id FROM offering_teacher ot "
            "JOIN teacher t ON t.teacher_id = ot.teacher_id "
            "JOIN person p ON p.person_id = t.person_id "
            "JOIN course_offering o ON o.offering_id = ot.offering_id "
            "WHERE ot.offering_id = $1 ORDER BY ot.offering_teacher_id",
            (offering_id,),
        )

    def list_offering_teacher_ids(self, offering_id: int) -> list[int]:
        rows = self._query(
            "SELECT teacher_id FROM offering_teacher WHERE offering_id = $1",
            (offering_id,),
        )
        return [int(row["teacher_id"]) for row in rows]

    # ---------------------------------------------------------------- schedule
    def insert_schedule(
        self,
        *,
        offering_id: int,
        classroom_id: int,
        weekday: int,
        start_period: int,
        end_period: int,
        start_week: int,
        end_week: int,
        schedule_type: str | None,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO schedule (offering_id, classroom_id, weekday, start_period, "
                "end_period, start_week, end_week, schedule_type) "
                "VALUES ($1, $2, $3, $4, $5, $6, $7, $8) RETURNING schedule_id",
                (
                    offering_id,
                    classroom_id,
                    weekday,
                    start_period,
                    end_period,
                    start_week,
                    end_week,
                    schedule_type,
                ),
            )
        )

    def get_schedule(self, schedule_id: int) -> Schedule | None:
        row = self._query_one("SELECT * FROM schedule WHERE schedule_id = $1", (schedule_id,))
        return self._schedule(row) if row else None

    def list_schedule_rows(self, offering_id: int) -> list[dict[str, Any]]:
        return self._query(
            f"{_SCHEDULE_SELECT} WHERE sc.offering_id = $1 "
            "ORDER BY sc.weekday, sc.start_period, sc.start_week",
            (offering_id,),
        )

    def list_classroom_conflicts(
        self,
        *,
        classroom_id: int,
        semester_id: int,
        weekday: int,
        start_period: int,
        end_period: int,
        start_week: int,
        end_week: int,
    ) -> list[dict[str, Any]]:
        return self._query(
            "SELECT sc.*, o.course_code_snapshot, o.course_name_snapshot, o.semester_id "
            "FROM schedule sc JOIN course_offering o ON o.offering_id = sc.offering_id "
            "WHERE sc.classroom_id = $1 AND o.semester_id = $2 AND sc.weekday = $3 "
            "AND sc.start_week <= $7 AND sc.end_week >= $6 "
            "AND sc.start_period <= $5 AND sc.end_period >= $4",
            (
                classroom_id,
                semester_id,
                weekday,
                start_period,
                end_period,
                start_week,
                end_week,
            ),
        )

    def list_teacher_conflicts(
        self,
        *,
        teacher_id: int,
        semester_id: int,
        weekday: int,
        start_period: int,
        end_period: int,
        start_week: int,
        end_week: int,
    ) -> list[dict[str, Any]]:
        return self._query(
            "SELECT sc.*, o.course_code_snapshot, o.course_name_snapshot, o.semester_id "
            "FROM schedule sc JOIN course_offering o ON o.offering_id = sc.offering_id "
            "JOIN offering_teacher ot ON ot.offering_id = o.offering_id "
            "WHERE ot.teacher_id = $1 AND o.semester_id = $2 AND sc.weekday = $3 "
            "AND sc.start_week <= $7 AND sc.end_week >= $6 "
            "AND sc.start_period <= $5 AND sc.end_period >= $4",
            (
                teacher_id,
                semester_id,
                weekday,
                start_period,
                end_period,
                start_week,
                end_week,
            ),
        )

    # ------------------------------------------------------------- mapping
    @staticmethod
    def _course(row: dict[str, Any]) -> Course:
        return Course(
            course_id=int(row["course_id"]),
            course_code=str(row["course_code"]),
            course_name=str(row["course_name"]),
            college_id=int(row["college_id"]),
            credits=to_decimal(row["credits"]),
            total_hours=int(row["total_hours"]),
            course_type=row.get("course_type"),
            description=row.get("description"),
            status=str(row["status"]),
            created_at=to_datetime(row.get("created_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )

    @staticmethod
    def _prerequisite(row: dict[str, Any]) -> Prerequisite:
        return Prerequisite(
            prerequisite_id=int(row["prerequisite_id"]),
            course_id=int(row["course_id"]),
            prerequisite_course_id=int(row["prerequisite_course_id"]),
            min_score=to_decimal(row["min_score"]),
            created_at=to_datetime(row.get("created_at")),
        )

    @staticmethod
    def _semester(row: dict[str, Any]) -> Semester:
        return Semester(
            semester_id=int(row["semester_id"]),
            semester_code=str(row["semester_code"]),
            academic_year=str(row["academic_year"]),
            term=int(row["term"]),
            start_date=to_date(row["start_date"]),
            end_date=to_date(row["end_date"]),
            selection_start=to_date(row.get("selection_start")),
            selection_end=to_date(row.get("selection_end")),
            grade_entry_start=to_date(row.get("grade_entry_start")),
            grade_entry_end=to_date(row.get("grade_entry_end")),
            status=str(row["status"]),
            is_current=to_bool(row.get("is_current")),
            created_at=to_datetime(row.get("created_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )

    @staticmethod
    def _classroom(row: dict[str, Any]) -> Classroom:
        return Classroom(
            classroom_id=int(row["classroom_id"]),
            building=str(row["building"]),
            room_number=str(row["room_number"]),
            capacity=int(row["capacity"]),
            room_type=row.get("room_type"),
            status=str(row["status"]),
            created_at=to_datetime(row.get("created_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )

    @staticmethod
    def _offering(row: dict[str, Any]) -> CourseOffering:
        return CourseOffering(
            offering_id=int(row["offering_id"]),
            semester_id=int(row["semester_id"]),
            course_id=int(row["course_id"]),
            section_no=str(row["section_no"]),
            capacity=int(row["capacity"]),
            enrolled_count=int(row["enrolled_count"]),
            primary_teacher_id=(
                int(row["primary_teacher_id"])
                if row.get("primary_teacher_id") is not None
                else None
            ),
            status=str(row["status"]),
            usual_weight_percent=int(row["usual_weight_percent"]),
            exam_weight_percent=int(row["exam_weight_percent"]),
            min_students=int(row["min_students"]),
            exam_type=row.get("exam_type"),
            course_code_snapshot=str(row["course_code_snapshot"]),
            course_name_snapshot=str(row["course_name_snapshot"]),
            credits_snapshot=to_decimal(row["credits_snapshot"]),
            course_type_snapshot=row.get("course_type_snapshot"),
            remark=row.get("remark"),
            created_at=to_datetime(row.get("created_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )

    @staticmethod
    def _offering_teacher(row: dict[str, Any]) -> OfferingTeacher:
        return OfferingTeacher(
            offering_teacher_id=int(row["offering_teacher_id"]),
            offering_id=int(row["offering_id"]),
            teacher_id=int(row["teacher_id"]),
            teaching_role=str(row["teaching_role"]),
            workload_hours=to_decimal(row.get("workload_hours")),
            assigned_at=to_datetime(row.get("assigned_at")),
            assigned_by=(
                int(row["assigned_by"]) if row.get("assigned_by") is not None else None
            ),
        )

    @staticmethod
    def _schedule(row: dict[str, Any]) -> Schedule:
        return Schedule(
            schedule_id=int(row["schedule_id"]),
            offering_id=int(row["offering_id"]),
            classroom_id=int(row["classroom_id"]),
            weekday=int(row["weekday"]),
            start_period=int(row["start_period"]),
            end_period=int(row["end_period"]),
            start_week=int(row["start_week"]),
            end_week=int(row["end_week"]),
            schedule_type=row.get("schedule_type"),
            created_at=to_datetime(row.get("created_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )
