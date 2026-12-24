"""组织与人员 Repository。"""

from __future__ import annotations

from datetime import date
from typing import Any

from academic_backend.domain.organization.entities import (
    ClassGroup,
    College,
    Counselor,
    CounselorAssignment,
    Major,
    Student,
    StudentClassMembership,
    Teacher,
)
from academic_backend.infrastructure.repositories.base import BaseRepository
from academic_backend.infrastructure.repositories.mapping import (
    to_bool,
    to_date,
    to_datetime,
    to_int,
)
from academic_backend.interfaces.dto.common import PageRequest

_STUDENT_SELECT = """
SELECT s.*, p.full_name, p.gender, p.birth_date, p.phone, p.email,
       m.major_name, m.college_id, c.college_name,
       cg.class_code, cg.class_name, cg.grade_year, cg.expected_graduation_year
FROM student s
JOIN person p ON p.person_id = s.person_id
JOIN major m ON m.major_id = s.major_id
JOIN college c ON c.college_id = m.college_id
LEFT JOIN class_group cg ON cg.class_id = s.current_class_id
"""

_CLASS_SELECT = """
SELECT cg.*, m.major_name, m.college_id, c.college_name, cp.full_name AS counselor_name
FROM class_group cg
JOIN major m ON m.major_id = cg.major_id
JOIN college c ON c.college_id = m.college_id
LEFT JOIN counselor_assignment ca ON ca.class_id = cg.class_id AND ca.is_current = true
LEFT JOIN counselor co ON co.counselor_id = ca.counselor_id
LEFT JOIN person cp ON cp.person_id = co.person_id
"""

_TEACHER_SELECT = """
SELECT t.*, p.full_name, c.college_code, c.college_name
FROM teacher t
JOIN person p ON p.person_id = t.person_id
LEFT JOIN college c ON c.college_id = t.college_id
"""

_COUNSELOR_SELECT = """
SELECT c.*, p.full_name FROM counselor c JOIN person p ON p.person_id = c.person_id
"""


class OrganizationRepository(BaseRepository):
    # --------------------------------------------------------------- college
    def insert_college(self, code: str, name: str) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO college (college_code, college_name) VALUES ($1, $2) "
                "RETURNING college_id",
                (code, name),
            )
        )

    def get_college(self, college_id: int) -> College | None:
        row = self._query_one("SELECT * FROM college WHERE college_id = $1", (college_id,))
        return self._college(row) if row else None

    def get_college_by_code(self, code: str) -> College | None:
        row = self._query_one("SELECT * FROM college WHERE college_code = $1", (code,))
        return self._college(row) if row else None

    def find_colleges_by_name_or_code(self, value: str) -> list[College]:
        rows = self._query(
            "SELECT * FROM college "
            "WHERE LOWER(college_name) = LOWER($1) OR LOWER(college_code) = LOWER($1) "
            "ORDER BY college_id",
            (value.strip(),),
        )
        return [self._college(row) for row in rows]

    def list_college_rows(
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
                f"(LOWER(college_name) LIKE ${index} OR LOWER(college_code) LIKE ${index})"
            )
        if status:
            params.append(status)
            conditions.append(f"status = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(self._scalar(f"SELECT COUNT(*) FROM college{where}", tuple(params), 0))
        rows = self._query(
            f"SELECT * FROM college{where} ORDER BY college_id "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return rows, total

    # ----------------------------------------------------------------- major
    def insert_major(
        self, college_id: int, code: str, name: str, degree: str | None, duration_years: int
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO major (college_id, major_code, major_name, degree, duration_years) "
                "VALUES ($1, $2, $3, $4, $5) RETURNING major_id",
                (college_id, code, name, degree, duration_years),
            )
        )

    def get_major(self, major_id: int) -> Major | None:
        row = self._query_one("SELECT * FROM major WHERE major_id = $1", (major_id,))
        return self._major(row) if row else None

    def get_major_by_code(self, code: str) -> Major | None:
        row = self._query_one("SELECT * FROM major WHERE major_code = $1", (code,))
        return self._major(row) if row else None

    def list_major_rows(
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
                f"(LOWER(m.major_name) LIKE ${index} OR LOWER(m.major_code) LIKE ${index})"
            )
        if college_id is not None:
            params.append(college_id)
            conditions.append(f"m.college_id = ${len(params)}")
        if status:
            params.append(status)
            conditions.append(f"m.status = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(
            self._scalar(f"SELECT COUNT(*) FROM major m{where}", tuple(params), 0)
        )
        rows = self._query(
            "SELECT m.*, c.college_name FROM major m "
            f"JOIN college c ON c.college_id = m.college_id{where} ORDER BY m.major_id "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return rows, total

    # ----------------------------------------------------------------- class
    def insert_class(
        self,
        major_id: int,
        code: str,
        name: str,
        grade_year: int,
        expected_graduation_year: int | None,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO class_group "
                "(major_id, class_code, class_name, grade_year, expected_graduation_year) "
                "VALUES ($1, $2, $3, $4, $5) RETURNING class_id",
                (major_id, code, name, grade_year, expected_graduation_year),
            )
        )

    def get_class(self, class_id: int) -> ClassGroup | None:
        row = self._query_one("SELECT * FROM class_group WHERE class_id = $1", (class_id,))
        return self._class(row) if row else None

    def get_class_by_code(self, code: str) -> ClassGroup | None:
        row = self._query_one("SELECT * FROM class_group WHERE class_code = $1", (code,))
        return self._class(row) if row else None

    def list_class_rows(
        self,
        page: PageRequest,
        keyword: str | None = None,
        major_id: int | None = None,
        grade_year: int | None = None,
        status: str | None = None,
        counselor_id: int | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        conditions: list[str] = []
        params: list[Any] = []
        if keyword:
            params.append(f"%{keyword.strip().lower()}%")
            index = len(params)
            conditions.append(
                f"(LOWER(cg.class_name) LIKE ${index} OR LOWER(cg.class_code) LIKE ${index})"
            )
        if major_id is not None:
            params.append(major_id)
            conditions.append(f"cg.major_id = ${len(params)}")
        if grade_year is not None:
            params.append(grade_year)
            conditions.append(f"cg.grade_year = ${len(params)}")
        if status:
            params.append(status)
            conditions.append(f"cg.status = ${len(params)}")
        if counselor_id is not None:
            params.append(counselor_id)
            conditions.append(
                f"EXISTS (SELECT 1 FROM counselor_assignment x WHERE x.class_id = cg.class_id "
                f"AND x.counselor_id = ${len(params)} AND x.is_current = true)"
            )
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(
            self._scalar(f"SELECT COUNT(*) FROM class_group cg{where}", tuple(params), 0)
        )
        rows = self._query(
            f"{_CLASS_SELECT}{where} ORDER BY cg.class_id "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return rows, total

    def get_class_row(self, class_id: int) -> dict[str, Any] | None:
        return self._query_one(f"{_CLASS_SELECT} WHERE cg.class_id = $1", (class_id,))

    def is_class_assigned_to_counselor(self, class_id: int, counselor_id: int) -> bool:
        return (
            self._query_one(
                "SELECT assignment_id FROM counselor_assignment "
                "WHERE class_id = $1 AND counselor_id = $2 AND is_current = true",
                (class_id, counselor_id),
            )
            is not None
        )

    # --------------------------------------------------------------- student
    def insert_student(
        self,
        person_id: int,
        student_no: str,
        major_id: int,
        admission_year: int,
        current_class_id: int | None,
        study_status: str = "active",
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO student "
                "(person_id, student_no, major_id, current_class_id, admission_year, study_status) "
                "VALUES ($1, $2, $3, $4, $5, $6) RETURNING student_id",
                (person_id, student_no, major_id, current_class_id, admission_year, study_status),
            )
        )

    def get_student(self, student_id: int) -> Student | None:
        row = self._query_one("SELECT * FROM student WHERE student_id = $1", (student_id,))
        return self._student(row) if row else None

    def get_student_by_person(self, person_id: int) -> Student | None:
        row = self._query_one("SELECT * FROM student WHERE person_id = $1", (person_id,))
        return self._student(row) if row else None

    def get_student_by_no(self, student_no: str) -> Student | None:
        row = self._query_one("SELECT * FROM student WHERE student_no = $1", (student_no,))
        return self._student(row) if row else None

    def list_active_students_by_class(self, class_id: int) -> list[Student]:
        rows = self._query(
            "SELECT * FROM student WHERE current_class_id = $1 "
            "AND status = 'active' AND study_status = 'active' "
            "ORDER BY student_id",
            (class_id,),
        )
        return [self._student(row) for row in rows]

    def get_student_row(self, student_id: int) -> dict[str, Any] | None:
        return self._query_one(f"{_STUDENT_SELECT} WHERE s.student_id = $1", (student_id,))

    def get_student_row_by_person(self, person_id: int) -> dict[str, Any] | None:
        return self._query_one(f"{_STUDENT_SELECT} WHERE s.person_id = $1", (person_id,))

    def list_student_rows(
        self,
        page: PageRequest,
        keyword: str | None = None,
        class_id: int | None = None,
        major_id: int | None = None,
        study_status: str | None = None,
        status: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        conditions: list[str] = []
        params: list[Any] = []
        if keyword:
            params.append(f"%{keyword.strip().lower()}%")
            index = len(params)
            conditions.append(
                f"(LOWER(s.student_no) LIKE ${index} OR LOWER(p.full_name) LIKE ${index})"
            )
        if class_id is not None:
            params.append(class_id)
            conditions.append(f"s.current_class_id = ${len(params)}")
        if major_id is not None:
            params.append(major_id)
            conditions.append(f"s.major_id = ${len(params)}")
        if study_status:
            params.append(study_status)
            conditions.append(f"s.study_status = ${len(params)}")
        if status:
            params.append(status)
            conditions.append(f"s.status = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(
            self._scalar(
                "SELECT COUNT(*) FROM student s JOIN person p ON p.person_id = s.person_id"
                f"{where}",
                tuple(params),
                0,
            )
        )
        rows = self._query(
            f"{_STUDENT_SELECT}{where} ORDER BY s.student_id "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return rows, total

    def update_student_current_class(self, student_id: int, class_id: int | None) -> None:
        self._execute(
            "UPDATE student SET current_class_id = $1, updated_at = CURRENT_TIMESTAMP "
            "WHERE student_id = $2",
            (class_id, student_id),
        )

    def update_student_study_status(
        self,
        student_id: int,
        study_status: str,
        graduation_date: date | None = None,
    ) -> None:
        if graduation_date is not None:
            self._execute(
                "UPDATE student SET study_status = $1, graduation_date = $2, "
                "updated_at = CURRENT_TIMESTAMP WHERE student_id = $3",
                (study_status, graduation_date, student_id),
            )
        else:
            self._execute(
                "UPDATE student SET study_status = $1, updated_at = CURRENT_TIMESTAMP "
                "WHERE student_id = $2",
                (study_status, student_id),
            )

    # -------------------------------------------------------------- counselor
    def insert_counselor(
        self,
        person_id: int,
        employee_no: str,
        title: str | None,
        hire_date: date | None,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO counselor (person_id, employee_no, title, hire_date) "
                "VALUES ($1, $2, $3, $4) RETURNING counselor_id",
                (person_id, employee_no, title, hire_date),
            )
        )

    def get_counselor(self, counselor_id: int) -> Counselor | None:
        row = self._query_one("SELECT * FROM counselor WHERE counselor_id = $1", (counselor_id,))
        return self._counselor(row) if row else None

    def get_counselor_by_person(self, person_id: int) -> Counselor | None:
        row = self._query_one("SELECT * FROM counselor WHERE person_id = $1", (person_id,))
        return self._counselor(row) if row else None

    def get_counselor_by_employee_no(self, employee_no: str) -> Counselor | None:
        row = self._query_one("SELECT * FROM counselor WHERE employee_no = $1", (employee_no,))
        return self._counselor(row) if row else None

    def list_counselor_rows(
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
                f"(LOWER(c.employee_no) LIKE ${index} OR LOWER(p.full_name) LIKE ${index})"
            )
        if status:
            params.append(status)
            conditions.append(f"c.status = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(
            self._scalar(
                f"SELECT COUNT(*) FROM counselor c JOIN person p ON p.person_id = c.person_id{where}",
                tuple(params),
                0,
            )
        )
        rows = self._query(
            f"{_COUNSELOR_SELECT}{where} ORDER BY c.counselor_id "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return rows, total

    def get_counselor_row_by_person(self, person_id: int) -> dict[str, Any] | None:
        return self._query_one(f"{_COUNSELOR_SELECT} WHERE c.person_id = $1", (person_id,))

    # ---------------------------------------------------------------- teacher
    def insert_teacher(
        self,
        person_id: int,
        employee_no: str,
        title: str | None,
        college_id: int | None,
        hire_date: date | None,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO teacher (person_id, employee_no, title, college_id, hire_date) "
                "VALUES ($1, $2, $3, $4, $5) RETURNING teacher_id",
                (person_id, employee_no, title, college_id, hire_date),
            )
        )

    def get_teacher(self, teacher_id: int) -> Teacher | None:
        row = self._query_one("SELECT * FROM teacher WHERE teacher_id = $1", (teacher_id,))
        return self._teacher(row) if row else None

    def get_teacher_by_person(self, person_id: int) -> Teacher | None:
        row = self._query_one("SELECT * FROM teacher WHERE person_id = $1", (person_id,))
        return self._teacher(row) if row else None

    def get_teacher_by_employee_no(self, employee_no: str) -> Teacher | None:
        row = self._query_one("SELECT * FROM teacher WHERE employee_no = $1", (employee_no,))
        return self._teacher(row) if row else None

    def list_teacher_rows(
        self,
        page: PageRequest,
        keyword: str | None = None,
        status: str | None = None,
        college_id: int | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        conditions: list[str] = []
        params: list[Any] = []
        if keyword:
            params.append(f"%{keyword.strip().lower()}%")
            index = len(params)
            conditions.append(
                f"(LOWER(t.employee_no) LIKE ${index} OR LOWER(p.full_name) LIKE ${index} "
                f"OR LOWER(COALESCE(c.college_name, t.legacy_department, '')) LIKE ${index})"
            )
        if status:
            params.append(status)
            conditions.append(f"t.status = ${len(params)}")
        if college_id is not None:
            params.append(college_id)
            conditions.append(f"t.college_id = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(
            self._scalar(
                "SELECT COUNT(*) FROM teacher t "
                "JOIN person p ON p.person_id = t.person_id "
                "LEFT JOIN college c ON c.college_id = t.college_id"
                f"{where}",
                tuple(params),
                0,
            )
        )
        rows = self._query(
            f"{_TEACHER_SELECT}{where} ORDER BY t.teacher_id "
            f"LIMIT {page.limit} OFFSET {page.offset}",
            tuple(params),
        )
        return rows, total

    def get_teacher_row_by_person(self, person_id: int) -> dict[str, Any] | None:
        return self._query_one(f"{_TEACHER_SELECT} WHERE t.person_id = $1", (person_id,))

    # ------------------------------------------------------------ membership
    def insert_membership(
        self,
        student_id: int,
        class_id: int,
        start_date: date,
        reason: str | None,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO student_class_membership "
                "(student_id, class_id, start_date, is_current, change_reason) "
                "VALUES ($1, $2, $3, true, $4) RETURNING membership_id",
                (student_id, class_id, start_date, reason),
            )
        )

    def close_current_memberships(self, student_id: int, end_date: date | None) -> int:
        result = self._execute(
            "UPDATE student_class_membership SET is_current = false, end_date = $1 "
            "WHERE student_id = $2 AND is_current = true",
            (end_date, student_id),
        )
        return int(result.affected_rows or 0)

    def list_membership_rows(self, student_id: int) -> list[dict[str, Any]]:
        return self._query(
            "SELECT scm.*, cg.class_code, cg.class_name "
            "FROM student_class_membership scm "
            "JOIN class_group cg ON cg.class_id = scm.class_id "
            "WHERE scm.student_id = $1 ORDER BY scm.start_date DESC, scm.membership_id DESC",
            (student_id,),
        )

    def get_membership(self, membership_id: int) -> StudentClassMembership | None:
        row = self._query_one(
            "SELECT * FROM student_class_membership WHERE membership_id = $1", (membership_id,)
        )
        return self._membership(row) if row else None

    # ------------------------------------------------------ counselor assignment
    def insert_counselor_assignment(
        self,
        counselor_id: int,
        class_id: int,
        start_date: date,
        reason: str | None,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO counselor_assignment "
                "(counselor_id, class_id, start_date, is_current, reason) "
                "VALUES ($1, $2, $3, true, $4) RETURNING assignment_id",
                (counselor_id, class_id, start_date, reason),
            )
        )

    def close_current_counselor_assignments(self, class_id: int, end_date: date | None) -> int:
        result = self._execute(
            "UPDATE counselor_assignment SET is_current = false, end_date = $1 "
            "WHERE class_id = $2 AND is_current = true",
            (end_date, class_id),
        )
        return int(result.affected_rows or 0)

    def get_current_counselor_assignment(self, class_id: int) -> CounselorAssignment | None:
        row = self._query_one(
            "SELECT * FROM counselor_assignment WHERE class_id = $1 AND is_current = true",
            (class_id,),
        )
        return self._assignment(row) if row else None

    def list_assignment_rows(self, class_id: int) -> list[dict[str, Any]]:
        return self._query(
            "SELECT ca.*, cp.full_name AS counselor_name, cg.class_code, cg.class_name "
            "FROM counselor_assignment ca "
            "JOIN counselor c ON c.counselor_id = ca.counselor_id "
            "JOIN person cp ON cp.person_id = c.person_id "
            "JOIN class_group cg ON cg.class_id = ca.class_id "
            "WHERE ca.class_id = $1 ORDER BY ca.start_date DESC, ca.assignment_id DESC",
            (class_id,),
        )

    # ------------------------------------------------------------- mapping
    @staticmethod
    def _college(row: dict[str, Any]) -> College:
        return College(
            college_id=int(row["college_id"]),
            college_code=str(row["college_code"]),
            college_name=str(row["college_name"]),
            status=str(row["status"]),
            created_at=to_datetime(row.get("created_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )

    @staticmethod
    def _major(row: dict[str, Any]) -> Major:
        return Major(
            major_id=int(row["major_id"]),
            college_id=int(row["college_id"]),
            major_code=str(row["major_code"]),
            major_name=str(row["major_name"]),
            degree=row.get("degree"),
            duration_years=int(row["duration_years"]),
            status=str(row["status"]),
            created_at=to_datetime(row.get("created_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )

    @staticmethod
    def _class(row: dict[str, Any]) -> ClassGroup:
        return ClassGroup(
            class_id=int(row["class_id"]),
            major_id=int(row["major_id"]),
            class_code=str(row["class_code"]),
            class_name=str(row["class_name"]),
            grade_year=int(row["grade_year"]),
            expected_graduation_year=(
                int(row["expected_graduation_year"])
                if row.get("expected_graduation_year") is not None
                else None
            ),
            status=str(row["status"]),
            created_at=to_datetime(row.get("created_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )

    @staticmethod
    def _student(row: dict[str, Any]) -> Student:
        return Student(
            student_id=int(row["student_id"]),
            person_id=int(row["person_id"]),
            student_no=str(row["student_no"]),
            major_id=int(row["major_id"]),
            current_class_id=(
                int(row["current_class_id"]) if row.get("current_class_id") is not None else None
            ),
            admission_year=int(row["admission_year"]),
            study_status=str(row["study_status"]),
            graduation_date=to_date(row.get("graduation_date")),
            status=str(row["status"]),
            created_at=to_datetime(row.get("created_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )

    @staticmethod
    def _counselor(row: dict[str, Any]) -> Counselor:
        return Counselor(
            counselor_id=int(row["counselor_id"]),
            person_id=int(row["person_id"]),
            employee_no=str(row["employee_no"]),
            title=row.get("title"),
            hire_date=to_date(row.get("hire_date")),
            status=str(row["status"]),
            created_at=to_datetime(row.get("created_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )

    @staticmethod
    def _teacher(row: dict[str, Any]) -> Teacher:
        return Teacher(
            teacher_id=int(row["teacher_id"]),
            person_id=int(row["person_id"]),
            employee_no=str(row["employee_no"]),
            title=row.get("title"),
            college_id=to_int(row.get("college_id")),
            legacy_department=row.get("legacy_department"),
            hire_date=to_date(row.get("hire_date")),
            status=str(row["status"]),
            created_at=to_datetime(row.get("created_at")),
            updated_at=to_datetime(row.get("updated_at")),
        )

    @staticmethod
    def _membership(row: dict[str, Any]) -> StudentClassMembership:
        return StudentClassMembership(
            membership_id=int(row["membership_id"]),
            student_id=int(row["student_id"]),
            class_id=int(row["class_id"]),
            start_date=to_date(row.get("start_date")),
            end_date=to_date(row.get("end_date")),
            is_current=to_bool(row.get("is_current")),
            change_reason=row.get("change_reason"),
            created_at=to_datetime(row.get("created_at")),
        )

    @staticmethod
    def _assignment(row: dict[str, Any]) -> CounselorAssignment:
        return CounselorAssignment(
            assignment_id=int(row["assignment_id"]),
            counselor_id=int(row["counselor_id"]),
            class_id=int(row["class_id"]),
            start_date=to_date(row.get("start_date")),
            end_date=to_date(row.get("end_date")),
            is_current=to_bool(row.get("is_current")),
            reason=row.get("reason"),
            created_at=to_datetime(row.get("created_at")),
        )
