from __future__ import annotations

import csv
import io
import os
import secrets
import unittest
import zipfile

from academic_backend.app import create_backend
from academic_backend.application.admin.csv_service import CSV_DATASET_ORDER
from academic_backend.config.settings import AppConfig
from academic_backend.interfaces.dto.data_transfer import (
    CsvArchiveImportRequest,
)
from academic_backend.interfaces.dto.identity import LoginRequest
from academic_backend.interfaces.dto.organization import (
    CollegeQueryRequest,
    StudentQueryRequest,
    TeacherQueryRequest,
)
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


def _zip_csv_files(files: list[tuple[str, str | bytes]]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files:
            archive.writestr(name, content)
    return buffer.getvalue()


def _full_archive_files(suffix: str) -> list[tuple[str, str]]:
    """构造覆盖全部 15 个数据集的压缩包，并以逆依赖顺序写入 ZIP。"""

    files: dict[str, str] = {}
    files["colleges"] = _csv_text(
        ["college_code", "college_name"],
        [[f"CC{suffix}", f"ZIP College {suffix}"]],
    )
    files["majors"] = _csv_text(
        ["college_code", "major_code", "major_name", "duration_years"],
        [[f"CC{suffix}", f"MM{suffix}", f"ZIP Major {suffix}", "4"]],
    )
    files["classes"] = _csv_text(
        ["major_code", "class_code", "class_name", "grade_year"],
        [[f"MM{suffix}", f"KK{suffix}", f"ZIP Class {suffix}", "2026"]],
    )
    files["persons"] = _csv_text(
        ["full_name", "gender", "id_number", "email"],
        [
            [f"ZIP Teacher {suffix}", "male", f"ZIDT-{suffix}", f"zt-{suffix}@example.com"],
            [f"ZIP Assistant {suffix}", "female", f"ZIDA-{suffix}", f"za-{suffix}@example.com"],
            [f"ZIP Student {suffix}", "female", f"ZIDS-{suffix}", f"zs-{suffix}@example.com"],
            [f"ZIP Counselor {suffix}", "male", f"ZIDC-{suffix}", f"zc-{suffix}@example.com"],
        ],
    )
    files["accounts"] = _csv_text(
        ["username", "password", "person_id_number", "role_codes"],
        [[f"csvzip{suffix}", "ZipStudent123!", f"ZIDS-{suffix}", "student"]],
    )
    files["counselors"] = _csv_text(
        ["employee_no", "person_id_number", "title"],
        [[f"CS{suffix}", f"ZIDC-{suffix}", "辅导员"]],
    )
    files["teachers"] = _csv_text(
        ["employee_no", "person_id_number", "title", "college_code"],
        [
            [f"TE1{suffix}", f"ZIDT-{suffix}", "讲师", f"CC{suffix}"],
            [f"TE2{suffix}", f"ZIDA-{suffix}", "助教", f"CC{suffix}"],
        ],
    )
    files["students"] = _csv_text(
        [
            "student_no",
            "person_id_number",
            "major_code",
            "admission_year",
            "class_code",
        ],
        [[f"SN{suffix}", f"ZIDS-{suffix}", f"MM{suffix}", "2026", f"KK{suffix}"]],
    )
    files["courses"] = _csv_text(
        ["course_code", "course_name", "college_code", "credits", "total_hours"],
        [
            [f"CO1{suffix}", f"ZIP Course One {suffix}", f"CC{suffix}", "3.0", "48"],
            [f"CO2{suffix}", f"ZIP Course Two {suffix}", f"CC{suffix}", "2.0", "32"],
        ],
    )
    files["prerequisites"] = _csv_text(
        ["course_code", "prerequisite_course_code", "min_score"],
        [[f"CO2{suffix}", f"CO1{suffix}", "60"]],
    )
    files["semesters"] = _csv_text(
        ["semester_code", "academic_year", "term", "start_date", "end_date"],
        [[f"SE{suffix}", "2026-2027", "1", "2026-09-01", "2027-01-15"]],
    )
    files["classrooms"] = _csv_text(
        ["building", "room_number", "capacity"],
        [[f"ZIP Building {suffix}", "101", "40"]],
    )
    files["offerings"] = _csv_text(
        [
            "semester_code",
            "course_code",
            "section_no",
            "capacity",
            "primary_teacher_employee_no",
        ],
        [[f"SE{suffix}", f"CO1{suffix}", "01", "40", f"TE1{suffix}"]],
    )
    files["offering_teachers"] = _csv_text(
        [
            "semester_code",
            "course_code",
            "section_no",
            "teacher_employee_no",
            "teaching_role",
            "workload_hours",
        ],
        [[f"SE{suffix}", f"CO1{suffix}", "01", f"TE2{suffix}", "assistant", "2.0"]],
    )
    files["schedules"] = _csv_text(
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
                f"SE{suffix}",
                f"CO1{suffix}",
                "01",
                f"ZIP Building {suffix}",
                "101",
                "1",
                "1",
                "2",
                "1",
                "16",
            ]
        ],
    )
    assert set(files) == set(CSV_DATASET_ORDER)
    # 故意逆序写入 ZIP，验证导入顺序由数据集依赖决定而不是压缩包条目顺序。
    return [(f"{dataset}.csv", files[dataset]) for dataset in reversed(CSV_DATASET_ORDER)]


@unittest.skipUnless(RUN_INTEGRATION, "设置 ACADEMIC_RUN_INTEGRATION=1 后运行 WKGDB 集成测试")
class CsvArchiveImportIntegrationTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        config = AppConfig.from_env()
        config.validate()
        cls.backend = create_backend(config)
        cls.backend.initialize_database(
            admin_username="it_admin", admin_password="ItAdmin123!"
        )
        cls.token = cls.backend.auth.login(
            LoginRequest(username="it_admin", password="ItAdmin123!")
        ).session_token
        cls.suffix = secrets.token_hex(4)
        cls.student_username = f"csvzip{cls.suffix}"
        cls.student_password = "ZipStudent123!"
        cls.archive = _zip_csv_files(_full_archive_files(cls.suffix))
        cls.result = cls.backend.admin.import_csv_archive(
            cls.token, CsvArchiveImportRequest(archive=cls.archive)
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.backend.close()

    def test_archive_imports_all_fifteen_datasets_in_dependency_order(self) -> None:
        result = self.result
        self.assertEqual(result.mode, "skip_existing")
        self.assertEqual(result.total_files, 15)
        self.assertEqual(result.completed_files, 15)
        self.assertEqual(result.failed_files, 0)
        self.assertEqual(result.error_rows, 0)
        self.assertEqual(result.ignored_files, ())
        self.assertGreater(result.created_rows, 0)
        self.assertEqual(result.total_rows, result.created_rows + result.skipped_rows)
        self.assertIsNotNone(result.audit_id)
        self.assertEqual(
            [item.dataset for item in result.files],
            list(CSV_DATASET_ORDER),
        )
        for item in result.files:
            with self.subTest(dataset=item.dataset):
                self.assertEqual(item.status, "completed")
                self.assertIsNotNone(item.result)
                self.assertEqual(item.result.error_rows, 0)
                self.assertGreaterEqual(item.result.created_rows, 1)

    def test_imported_entities_and_account_are_visible(self) -> None:
        students = self.backend.admin.list_students(
            self.token,
            StudentQueryRequest(keyword=f"SN{self.suffix}"),
        )
        self.assertEqual(students.total, 1)
        self.assertEqual(students.items[0].student_no, f"SN{self.suffix}")
        self.assertEqual(students.items[0].class_code, f"KK{self.suffix}")
        teachers = self.backend.admin.list_teachers(
            self.token,
            TeacherQueryRequest(keyword=f"TE1{self.suffix}"),
        )
        self.assertEqual(teachers.total, 1)
        self.assertEqual(teachers.items[0].employee_no, f"TE1{self.suffix}")
        session = self.backend.auth.login(
            LoginRequest(
                username=self.student_username,
                password=self.student_password,
            )
        )
        self.assertEqual(session.username, self.student_username)

    def test_skip_and_fail_existing_modes_for_archive(self) -> None:
        suffix = secrets.token_hex(4)
        code = f"ZC{suffix}"
        archive = _zip_csv_files(
            [("colleges.csv", _csv_text(
                ["college_code", "college_name"], [[code, "ZIP Duplicate College"]]
            ))]
        )
        first = self.backend.admin.import_csv_archive(
            self.token, CsvArchiveImportRequest(archive=archive)
        )
        self.assertEqual((first.created_rows, first.error_rows), (1, 0))
        skipped = self.backend.admin.import_csv_archive(
            self.token,
            CsvArchiveImportRequest(archive=archive, mode="skip_existing"),
        )
        self.assertEqual(skipped.completed_files, 1)
        self.assertEqual(skipped.skipped_rows, 1)
        self.assertEqual(skipped.created_rows, 0)
        self.assertEqual(skipped.error_rows, 0)
        failed = self.backend.admin.import_csv_archive(
            self.token,
            CsvArchiveImportRequest(archive=archive, mode="fail_existing"),
        )
        self.assertEqual(failed.completed_files, 1)
        self.assertEqual(failed.files[0].status, "completed_with_errors")
        self.assertEqual(failed.error_rows, 1)
        self.assertEqual(failed.created_rows, 0)
        self.assertIn("已存在", failed.files[0].result.errors[0].message)

    def test_bad_file_is_reported_and_other_files_continue(self) -> None:
        suffix = secrets.token_hex(4)
        code = f"ZC{suffix}"
        archive = _zip_csv_files(
            [
                ("colleges.csv", _csv_text(
                    ["college_code", "college_name"], [[code, "ZIP Continue College"]]
                )),
                ("majors.csv", "college_code\n" + code + "\n"),
                ("courses.csv", b"\xff\xfe\x00broken"),
            ]
        )
        result = self.backend.admin.import_csv_archive(
            self.token, CsvArchiveImportRequest(archive=archive)
        )
        self.assertEqual(result.total_files, 3)
        self.assertEqual(result.completed_files, 1)
        self.assertEqual(result.failed_files, 2)
        self.assertEqual(result.created_rows, 1)
        self.assertEqual(result.files[0].status, "completed")
        self.assertEqual(result.files[1].status, "failed")
        self.assertIn("缺少必填列", result.files[1].error)
        self.assertEqual(result.files[2].status, "failed")
        self.assertIn("UTF-8", result.files[2].error)
        colleges = self.backend.admin.list_colleges(
            self.token, CollegeQueryRequest(keyword=code)
        )
        self.assertEqual(colleges.total, 1)

    def test_unknown_file_rejects_archive_before_any_import(self) -> None:
        suffix = secrets.token_hex(4)
        code = f"ZC{suffix}"
        archive = _zip_csv_files(
            [
                ("colleges.csv", _csv_text(
                    ["college_code", "college_name"], [[code, "ZIP Unknown College"]]
                )),
                ("not-a-dataset.csv", "x\n1\n"),
            ]
        )
        with self.assertRaises(ValidationError) as raised:
            self.backend.admin.import_csv_archive(
                self.token, CsvArchiveImportRequest(archive=archive)
            )
        self.assertIn("not-a-dataset.csv", raised.exception.message)
        colleges = self.backend.admin.list_colleges(
            self.token, CollegeQueryRequest(keyword=code)
        )
        self.assertEqual(colleges.total, 0)

    def test_non_admin_and_bad_archive_are_rejected(self) -> None:
        student_token = self.backend.auth.login(
            LoginRequest(
                username=self.student_username,
                password=self.student_password,
            )
        ).session_token
        with self.assertRaises(PermissionDeniedError):
            self.backend.admin.import_csv_archive(
                student_token, CsvArchiveImportRequest(archive=self.archive)
            )
        with self.assertRaises(ValidationError):
            self.backend.admin.import_csv_archive(
                self.token, CsvArchiveImportRequest(archive=b"not a zip")
            )
        with self.assertRaises(ValidationError):
            self.backend.admin.import_csv_archive(
                self.token,
                CsvArchiveImportRequest(archive=self.archive, mode="bad-mode"),
            )


if __name__ == "__main__":
    unittest.main()
