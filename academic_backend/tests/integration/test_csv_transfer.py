from __future__ import annotations

import csv
import io
import os
import secrets
import unittest

from academic_backend.app import create_backend
from academic_backend.config.settings import AppConfig
from academic_backend.interfaces.dto.data_transfer import (
    CsvExportRequest,
    CsvImportRequest,
)
from academic_backend.interfaces.dto.identity import LoginRequest
from academic_backend.interfaces.dto.organization import TeacherQueryRequest
from academic_backend.interfaces.errors import (
    PermissionDeniedError,
    ValidationError,
)

RUN_INTEGRATION = os.environ.get("ACADEMIC_RUN_INTEGRATION") == "1"


def _csv_text(headers: list[str], rows: list[list[str]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows(rows)
    return buffer.getvalue()


@unittest.skipUnless(RUN_INTEGRATION, "设置 ACADEMIC_RUN_INTEGRATION=1 后运行 WKGDB 集成测试")
class CsvTransferIntegrationTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        config = AppConfig.from_env()
        config.validate()
        cls.backend = create_backend(config)
        cls.backend.initialize_database(
            admin_username="it_admin", admin_password="ItAdmin123!"
        )
        cls.admin = cls.backend.auth.login(
            LoginRequest(username="it_admin", password="ItAdmin123!")
        )
        cls.token = cls.admin.session_token
        cls.suffix = secrets.token_hex(4)
        cls.import_results = {}
        cls.student_username = f"csvst{cls.suffix}"
        cls.student_password = "CsvStudent123!"

        cls._import(
            "colleges",
            ["college_code", "college_name"],
            [[f"CC{cls.suffix}", f"CSV College {cls.suffix}"]],
        )
        cls._import(
            "majors",
            ["college_code", "major_code", "major_name", "duration_years"],
            [[f"CC{cls.suffix}", f"MM{cls.suffix}", f"CSV Major {cls.suffix}", "4"]],
        )
        cls._import(
            "classes",
            ["major_code", "class_code", "class_name", "grade_year"],
            [[f"MM{cls.suffix}", f"KK{cls.suffix}", f"CSV Class {cls.suffix}", "2026"]],
        )
        cls._import(
            "persons",
            ["full_name", "gender", "id_number", "email"],
            [
                [
                    f"CSV Teacher One {cls.suffix}",
                    "male",
                    f"IDT1-{cls.suffix}",
                    f"teacher1-{cls.suffix}@example.com",
                ],
                [
                    f"CSV Teacher Two {cls.suffix}",
                    "female",
                    f"IDT2-{cls.suffix}",
                    f"teacher2-{cls.suffix}@example.com",
                ],
                [
                    f"CSV Student {cls.suffix}",
                    "female",
                    f"IDS-{cls.suffix}",
                    f"student-{cls.suffix}@example.com",
                ],
                [
                    f"CSV Counselor {cls.suffix}",
                    "male",
                    f"IDC-{cls.suffix}",
                    f"counselor-{cls.suffix}@example.com",
                ],
            ],
        )
        cls._import(
            "accounts",
            ["username", "password", "person_id_number", "role_codes"],
            [
                [
                    f"csvt1{cls.suffix}",
                    "CsvTeacher123!",
                    f"IDT1-{cls.suffix}",
                    "teacher",
                ],
                [
                    f"csvt2{cls.suffix}",
                    "CsvTeacher123!",
                    f"IDT2-{cls.suffix}",
                    "teacher",
                ],
                [
                    cls.student_username,
                    cls.student_password,
                    f"IDS-{cls.suffix}",
                    "student",
                ],
                [
                    f"csvc{cls.suffix}",
                    "CsvCounselor123!",
                    f"IDC-{cls.suffix}",
                    "counselor",
                ],
            ],
        )
        cls._import(
            "teachers",
            ["employee_no", "person_id_number", "title", "college_code"],
            [
                [f"TE1{cls.suffix}", f"IDT1-{cls.suffix}", "讲师", f"CC{cls.suffix}"],
                [f"TE2{cls.suffix}", f"IDT2-{cls.suffix}", "助教", f"CC{cls.suffix}"],
            ],
        )
        cls._import(
            "counselors",
            ["employee_no", "person_id_number", "title"],
            [[f"CS{cls.suffix}", f"IDC-{cls.suffix}", "辅导员"]],
        )
        cls._import(
            "students",
            [
                "student_no",
                "person_id_number",
                "major_code",
                "admission_year",
                "class_code",
            ],
            [[f"SN{cls.suffix}", f"IDS-{cls.suffix}", f"MM{cls.suffix}", "2026", f"KK{cls.suffix}"]],
        )
        cls._import(
            "courses",
            [
                "course_code",
                "course_name",
                "college_code",
                "credits",
                "total_hours",
            ],
            [
                [f"CO1{cls.suffix}", f"CSV Course One {cls.suffix}", f"CC{cls.suffix}", "3.0", "48"],
                [f"CO2{cls.suffix}", f"CSV Course Two {cls.suffix}", f"CC{cls.suffix}", "2.0", "32"],
            ],
        )
        cls._import(
            "prerequisites",
            ["course_code", "prerequisite_course_code", "min_score"],
            [[f"CO2{cls.suffix}", f"CO1{cls.suffix}", "60"]],
        )
        cls._import(
            "semesters",
            ["semester_code", "academic_year", "term", "start_date", "end_date"],
            [[f"SE{cls.suffix}", "2026-2027", "1", "2026-09-01", "2027-01-15"]],
        )
        cls._import(
            "classrooms",
            ["building", "room_number", "capacity"],
            [[f"CSV Building {cls.suffix}", "101", "40"]],
        )
        cls._import(
            "offerings",
            [
                "semester_code",
                "course_code",
                "section_no",
                "capacity",
                "primary_teacher_employee_no",
            ],
            [[f"SE{cls.suffix}", f"CO1{cls.suffix}", "01", "40", f"TE1{cls.suffix}"]],
        )
        cls._import(
            "offering_teachers",
            [
                "semester_code",
                "course_code",
                "section_no",
                "teacher_employee_no",
                "teaching_role",
                "workload_hours",
            ],
            [[f"SE{cls.suffix}", f"CO1{cls.suffix}", "01", f"TE2{cls.suffix}", "assistant", "2.0"]],
        )
        cls._import(
            "schedules",
            [
                "semester_code",
                "course_code",
                "section_no",
                "building",
                "room_number",
                "weekday",
                "start_period",
                "end_period",
                "start_week",
                "end_week",
            ],
            [
                [
                    f"SE{cls.suffix}",
                    f"CO1{cls.suffix}",
                    "01",
                    f"CSV Building {cls.suffix}",
                    "101",
                    "1",
                    "1",
                    "2",
                    "1",
                    "16",
                ]
            ],
        )

    @classmethod
    def _import(cls, dataset: str, headers: list[str], rows: list[list[str]]):
        result = cls.backend.admin.import_csv(
            cls.token,
            CsvImportRequest(dataset=dataset, content=_csv_text(headers, rows)),
        )
        cls.import_results[dataset] = result
        return result

    @classmethod
    def tearDownClass(cls) -> None:
        cls.backend.close()

    def test_import_results_have_no_errors(self) -> None:
        self.assertEqual(len(self.import_results), 15)
        for dataset, result in self.import_results.items():
            with self.subTest(dataset=dataset):
                self.assertEqual(result.error_rows, 0)
                self.assertGreaterEqual(result.created_rows, 1)
                self.assertEqual(result.total_rows, result.created_rows + result.skipped_rows)

    def test_list_datasets(self) -> None:
        datasets = self.backend.admin.list_csv_datasets(self.token)
        self.assertEqual(len(datasets), 15)
        names = {dataset.name for dataset in datasets}
        self.assertIn("colleges", names)
        self.assertIn("students", names)
        self.assertIn("schedules", names)
        accounts = next(dataset for dataset in datasets if dataset.name == "accounts")
        self.assertIn("password", accounts.import_columns)
        self.assertNotIn("password", accounts.export_columns)

    def test_every_dataset_exports(self) -> None:
        datasets = self.backend.admin.list_csv_datasets(self.token)
        for dataset in datasets:
            with self.subTest(dataset=dataset.name):
                exported = self.backend.admin.export_csv(
                    self.token, CsvExportRequest(dataset=dataset.name)
                )
                self.assertEqual(exported.dataset, dataset.name)
                self.assertGreaterEqual(exported.row_count, 1)
                self.assertEqual(exported.columns, dataset.export_columns)
                self.assertTrue(exported.content.startswith("\ufeff"))
                self.assertIn(",".join(dataset.export_columns), exported.content)

    def test_accounts_export_never_contains_password(self) -> None:
        exported = self.backend.admin.export_csv(
            self.token, CsvExportRequest(dataset="accounts")
        )
        self.assertNotIn("password", exported.content.lower())
        self.assertNotIn("CsvTeacher123!", exported.content)
        self.assertNotIn(self.student_password, exported.content)

    def test_template_export(self) -> None:
        template = self.backend.admin.export_csv(
            self.token, CsvExportRequest(dataset="accounts", template=True)
        )
        self.assertEqual(template.row_count, 0)
        self.assertIn("password", template.columns)
        self.assertIn("password", template.content)
        self.assertEqual(template.file_name, "accounts-template.csv")

    def test_teacher_csv_links_existing_college(self) -> None:
        teachers = self.backend.admin.list_teachers(
            self.token, TeacherQueryRequest(keyword=f"TE1{self.suffix}")
        )
        self.assertEqual(teachers.total, 1)
        teacher = teachers.items[0]
        self.assertIsNotNone(teacher.college_id)
        self.assertEqual(teacher.college_name, f"CSV College {self.suffix}")
        exported = self.backend.admin.export_csv(
            self.token, CsvExportRequest(dataset="teachers")
        )
        self.assertIn("college_code", exported.columns)
        self.assertIn(f"CC{self.suffix}", exported.content)

    def test_duplicate_skip_and_fail_modes(self) -> None:
        content = _csv_text(
            ["college_code", "college_name"],
            [[f"CC{self.suffix}", "duplicate"]],
        )
        skipped = self.backend.admin.import_csv(
            self.token,
            CsvImportRequest(
                dataset="colleges", content=content, mode="skip_existing"
            ),
        )
        self.assertEqual(skipped.skipped_rows, 1)
        self.assertEqual(skipped.created_rows, 0)
        self.assertEqual(skipped.error_rows, 0)
        failed = self.backend.admin.import_csv(
            self.token,
            CsvImportRequest(
                dataset="colleges", content=content, mode="fail_existing"
            ),
        )
        self.assertEqual(failed.error_rows, 1)
        self.assertEqual(failed.created_rows, 0)
        self.assertIn("已存在", failed.errors[0].message)

    def test_row_errors_continue_and_report_rows(self) -> None:
        unique_code = f"ERR{self.suffix}"
        valid_code = f"OK{self.suffix}"
        content = _csv_text(
            ["college_code", "college_name"],
            [[unique_code, ""], [valid_code, "Valid College"]],
        )
        result = self.backend.admin.import_csv(
            self.token, CsvImportRequest(dataset="colleges", content=content)
        )
        self.assertEqual(result.total_rows, 2)
        self.assertEqual(result.created_rows, 1)
        self.assertEqual(result.error_rows, 1)
        self.assertEqual(result.errors[0].row, 2)
        self.assertEqual(result.errors[0].field, "college_name")

    def test_missing_required_column_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            self.backend.admin.import_csv(
                self.token,
                CsvImportRequest(
                    dataset="colleges", content="college_code\nX\n"
                ),
            )

    def test_unknown_dataset_and_mode_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            self.backend.admin.export_csv(
                self.token, CsvExportRequest(dataset="not-a-dataset")
            )
        with self.assertRaises(ValidationError):
            self.backend.admin.import_csv(
                self.token,
                CsvImportRequest(
                    dataset="colleges",
                    content="college_code,college_name\nX,Y\n",
                    mode="bad-mode",
                ),
            )

    def test_non_admin_cannot_use_csv_transfer(self) -> None:
        session = self.backend.auth.login(
            LoginRequest(
                username=self.student_username, password=self.student_password
            )
        )
        with self.assertRaises(PermissionDeniedError):
            self.backend.admin.list_csv_datasets(session.session_token)
        with self.assertRaises(PermissionDeniedError):
            self.backend.admin.export_csv(
                session.session_token, CsvExportRequest(dataset="colleges")
            )
        with self.assertRaises(PermissionDeniedError):
            self.backend.admin.import_csv(
                session.session_token,
                CsvImportRequest(
                    dataset="colleges",
                    content="college_code,college_name\nX,Y\n",
                ),
            )


if __name__ == "__main__":
    unittest.main()
