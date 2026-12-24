"""CSV 批量导入/导出的查询服务。"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any

from academic_backend.infrastructure.repositories.identity import IdentityRepository
from academic_backend.infrastructure.unit_of_work import UnitOfWork
from academic_backend.interfaces.errors import ValidationError

_EXPORT_SQL: dict[str, str] = {
    "colleges": """
        SELECT college_id, college_code, college_name, status
        FROM college
        ORDER BY college_id
    """,
    "majors": """
        SELECT m.major_id, c.college_code, m.major_code, m.major_name,
               m.degree, m.duration_years, m.status
        FROM major m
        JOIN college c ON c.college_id = m.college_id
        ORDER BY m.major_id
    """,
    "classes": """
        SELECT cg.class_id, m.major_code, cg.class_code, cg.class_name,
               cg.grade_year, cg.expected_graduation_year, cg.status
        FROM class_group cg
        JOIN major m ON m.major_id = cg.major_id
        ORDER BY cg.class_id
    """,
    "persons": """
        SELECT person_id, full_name, gender, birth_date, phone, email, id_number, status
        FROM person
        ORDER BY person_id
    """,
    "accounts": """
        SELECT a.account_id, a.username, a.person_id,
               p.full_name AS person_full_name,
               p.id_number AS person_id_number,
               p.email AS person_email,
               a.status
        FROM user_account a
        JOIN person p ON p.person_id = a.person_id
        ORDER BY a.account_id
    """,
    "counselors": """
        SELECT c.counselor_id, c.employee_no, c.person_id,
               p.full_name, p.id_number AS person_id_number,
               p.email AS person_email, c.title, c.hire_date, c.status
        FROM counselor c
        JOIN person p ON p.person_id = c.person_id
        ORDER BY c.counselor_id
    """,
    "teachers": """
        SELECT t.teacher_id, t.employee_no, t.person_id,
               p.full_name, p.id_number AS person_id_number,
               p.email AS person_email, t.title, c.college_code,
               t.hire_date, t.status
        FROM teacher t
        JOIN person p ON p.person_id = t.person_id
        LEFT JOIN college c ON c.college_id = t.college_id
        ORDER BY t.teacher_id
    """,
    "students": """
        SELECT s.student_id, s.student_no, s.person_id,
               p.full_name, p.id_number AS person_id_number,
               p.email AS person_email, m.major_code,
               s.admission_year, cg.class_code, s.study_status, s.status
        FROM student s
        JOIN person p ON p.person_id = s.person_id
        JOIN major m ON m.major_id = s.major_id
        LEFT JOIN class_group cg ON cg.class_id = s.current_class_id
        ORDER BY s.student_id
    """,
    "courses": """
        SELECT c.course_id, c.course_code, c.course_name,
               cl.college_code, c.credits, c.total_hours,
               c.course_type, c.description, c.status
        FROM course c
        JOIN college cl ON cl.college_id = c.college_id
        ORDER BY c.course_id
    """,
    "prerequisites": """
        SELECT c.course_code, pc.course_code AS prerequisite_course_code,
               p.min_score
        FROM prerequisite p
        JOIN course c ON c.course_id = p.course_id
        JOIN course pc ON pc.course_id = p.prerequisite_course_id
        ORDER BY p.prerequisite_id
    """,
    "semesters": """
        SELECT semester_id, semester_code, academic_year, term,
               start_date, end_date, selection_start, selection_end,
               grade_entry_start, grade_entry_end, status, is_current
        FROM semester
        ORDER BY semester_id
    """,
    "classrooms": """
        SELECT classroom_id, building, room_number, capacity, room_type, status
        FROM classroom
        ORDER BY classroom_id
    """,
    "offerings": """
        SELECT o.offering_id, s.semester_code, c.course_code, o.section_no,
               o.capacity, o.enrolled_count,
               t.employee_no AS primary_teacher_employee_no,
               o.primary_teacher_id, o.status,
               o.usual_weight_percent, o.exam_weight_percent,
               o.min_students, o.exam_type, o.remark
        FROM course_offering o
        JOIN semester s ON s.semester_id = o.semester_id
        JOIN course c ON c.course_id = o.course_id
        LEFT JOIN teacher t ON t.teacher_id = o.primary_teacher_id
        ORDER BY o.offering_id
    """,
    "offering_teachers": """
        SELECT s.semester_code, c.course_code, o.section_no,
               t.employee_no AS teacher_employee_no, ot.teacher_id,
               o.primary_teacher_id AS offering_primary_teacher_id,
               ot.teaching_role, ot.workload_hours
        FROM offering_teacher ot
        JOIN course_offering o ON o.offering_id = ot.offering_id
        JOIN semester s ON s.semester_id = o.semester_id
        JOIN course c ON c.course_id = o.course_id
        JOIN teacher t ON t.teacher_id = ot.teacher_id
        ORDER BY ot.offering_teacher_id
    """,
    "schedules": """
        SELECT s.semester_code, c.course_code, o.section_no,
               cl.building, cl.room_number, sc.weekday,
               sc.start_period, sc.end_period, sc.start_week, sc.end_week,
               sc.schedule_type
        FROM schedule sc
        JOIN course_offering o ON o.offering_id = sc.offering_id
        JOIN semester s ON s.semester_id = o.semester_id
        JOIN course c ON c.course_id = o.course_id
        JOIN classroom cl ON cl.classroom_id = sc.classroom_id
        ORDER BY sc.schedule_id
    """,
}


@dataclass
class CsvLookups:
    colleges_by_code: dict[str, int]
    majors_by_code: dict[str, int]
    classes_by_code: dict[str, int]
    courses_by_code: dict[str, int]
    semesters_by_code: dict[str, int]
    classrooms_by_key: dict[tuple[str, str], int]
    students_by_no: dict[str, dict[str, Any]]
    students_by_person_id: dict[int, dict[str, Any]]
    teachers_by_employee_no: dict[str, dict[str, Any]]
    teachers_by_id: dict[int, dict[str, Any]]
    counselors_by_employee_no: dict[str, dict[str, Any]]
    offerings_by_key: dict[tuple[str, str, str], dict[str, Any]]
    persons_by_id: dict[int, dict[str, Any]]
    persons_by_id_number: dict[str, int]
    persons_by_email: dict[str, int]
    persons_by_full_name: dict[str, int]
    ambiguous_id_numbers: set[str]
    ambiguous_emails: set[str]
    ambiguous_full_names: set[str]
    accounts_by_username: set[str]
    account_person_ids: set[int]
    roles: set[str]
    prerequisites: set[tuple[int, int]]
    offering_teachers: set[tuple[int, int]]
    schedules: set[tuple[int, int, int, int]]


class CsvTransferQueryService:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    def export_rows(self, dataset: str) -> list[dict[str, Any]]:
        sql = _EXPORT_SQL.get(dataset)
        if sql is None:
            raise ValidationError("不支持的 CSV 数据集")
        rows = self._uow.query(sql)
        if dataset == "accounts":
            repo = IdentityRepository(self._uow)
            for row in rows:
                row["role_codes"] = ";".join(
                    role.role_code for role in repo.list_account_roles(int(row["account_id"]))
                )
        elif dataset == "offering_teachers":
            for row in rows:
                row["is_primary"] = (
                    row.get("offering_primary_teacher_id") == row.get("teacher_id")
                )
        return rows

    def load_lookups(self) -> CsvLookups:
        colleges = self._uow.query(
            "SELECT college_id, college_code FROM college"
        )
        majors = self._uow.query("SELECT major_id, major_code FROM major")
        classes = self._uow.query("SELECT class_id, class_code FROM class_group")
        courses = self._uow.query("SELECT course_id, course_code FROM course")
        semesters = self._uow.query("SELECT semester_id, semester_code FROM semester")
        classrooms = self._uow.query(
            "SELECT classroom_id, building, room_number FROM classroom"
        )
        students = self._uow.query(
            """
            SELECT student_id, student_no, person_id, major_id,
                   current_class_id, status, study_status
            FROM student
            """
        )
        teachers = self._uow.query(
            "SELECT teacher_id, employee_no, person_id, status FROM teacher"
        )
        counselors = self._uow.query(
            "SELECT counselor_id, employee_no, person_id, status FROM counselor"
        )
        offerings = self._uow.query(
            """
            SELECT o.offering_id, s.semester_code, c.course_code, o.section_no,
                   o.semester_id, o.course_id, o.status, o.capacity, o.enrolled_count
            FROM course_offering o
            JOIN semester s ON s.semester_id = o.semester_id
            JOIN course c ON c.course_id = o.course_id
            """
        )
        persons = self._uow.query(
            "SELECT person_id, full_name, id_number, email, status FROM person"
        )
        accounts = self._uow.query("SELECT username, person_id FROM user_account")
        roles = self._uow.query("SELECT role_code FROM sys_role")
        prerequisites = self._uow.query(
            "SELECT course_id, prerequisite_course_id FROM prerequisite"
        )
        offering_teachers = self._uow.query(
            "SELECT offering_id, teacher_id FROM offering_teacher"
        )
        schedules = self._uow.query(
            "SELECT offering_id, weekday, start_period, start_week FROM schedule"
        )

        persons_by_id_number, ambiguous_id_numbers = self._unique_map(
            persons, "id_number", "person_id", normalize="text"
        )
        persons_by_email, ambiguous_emails = self._unique_map(
            persons, "email", "person_id", normalize="lower"
        )
        persons_by_full_name, ambiguous_full_names = self._unique_map(
            persons, "full_name", "person_id", normalize="text"
        )

        return CsvLookups(
            colleges_by_code={
                str(row["college_code"]).strip(): int(row["college_id"])
                for row in colleges
            },
            majors_by_code={
                str(row["major_code"]).strip(): int(row["major_id"])
                for row in majors
            },
            classes_by_code={
                str(row["class_code"]).strip(): int(row["class_id"])
                for row in classes
            },
            courses_by_code={
                str(row["course_code"]).strip(): int(row["course_id"])
                for row in courses
            },
            semesters_by_code={
                str(row["semester_code"]).strip(): int(row["semester_id"])
                for row in semesters
            },
            classrooms_by_key={
                (str(row["building"]).strip(), str(row["room_number"]).strip()): int(
                    row["classroom_id"]
                )
                for row in classrooms
            },
            students_by_no={
                str(row["student_no"]).strip(): row for row in students
            },
            students_by_person_id={
                int(row["person_id"]): row for row in students
            },
            teachers_by_employee_no={
                str(row["employee_no"]).strip(): row for row in teachers
            },
            teachers_by_id={int(row["teacher_id"]): row for row in teachers},
            counselors_by_employee_no={
                str(row["employee_no"]).strip(): row for row in counselors
            },
            offerings_by_key={
                (
                    str(row["semester_code"]).strip(),
                    str(row["course_code"]).strip(),
                    str(row["section_no"]).strip(),
                ): row
                for row in offerings
            },
            persons_by_id={int(row["person_id"]): row for row in persons},
            persons_by_id_number=persons_by_id_number,
            persons_by_email=persons_by_email,
            persons_by_full_name=persons_by_full_name,
            ambiguous_id_numbers=ambiguous_id_numbers,
            ambiguous_emails=ambiguous_emails,
            ambiguous_full_names=ambiguous_full_names,
            accounts_by_username={
                str(row["username"]).strip().lower() for row in accounts
            },
            account_person_ids={int(row["person_id"]) for row in accounts},
            roles={str(row["role_code"]).strip() for row in roles},
            prerequisites={
                (int(row["course_id"]), int(row["prerequisite_course_id"]))
                for row in prerequisites
            },
            offering_teachers={
                (int(row["offering_id"]), int(row["teacher_id"]))
                for row in offering_teachers
            },
            schedules={
                (
                    int(row["offering_id"]),
                    int(row["weekday"]),
                    int(row["start_period"]),
                    int(row["start_week"]),
                )
                for row in schedules
            },
        )

    @staticmethod
    def _unique_map(
        rows: list[dict[str, Any]],
        key_field: str,
        value_field: str,
        *,
        normalize: str,
    ) -> tuple[dict[str, int], set[str]]:
        def normalize_value(value: Any) -> str:
            text = str(value).strip()
            return text.lower() if normalize == "lower" else text

        counts: Counter[str] = Counter()
        for row in rows:
            value = row.get(key_field)
            if value is None or not str(value).strip():
                continue
            counts[normalize_value(value)] += 1
        mapping: dict[str, int] = {}
        ambiguous: set[str] = set()
        for row in rows:
            value = row.get(key_field)
            if value is None or not str(value).strip():
                continue
            normalized = normalize_value(value)
            if counts[normalized] > 1:
                ambiguous.add(normalized)
            else:
                mapping[normalized] = int(row[value_field])
        return mapping, ambiguous
