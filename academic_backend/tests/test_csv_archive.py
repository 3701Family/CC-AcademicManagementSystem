from __future__ import annotations

import io
import unittest
import zipfile
from unittest.mock import patch

from academic_backend.application.admin import csv_archive_service as archive_module
from academic_backend.application.admin.csv_service import CSV_DATASET_ORDER
from academic_backend.application.admin.csv_archive_service import read_csv_archive
from academic_backend.interfaces.errors import ValidationError


def _zip_bytes(files: dict[str, bytes | str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


class CsvArchiveParsingTestCase(unittest.TestCase):
    def test_members_are_sorted_in_dependency_order(self) -> None:
        archive = _zip_bytes(
            {
                "pack/Students.CSV": "student_no\nS1\n",
                "Teacher.csv": "employee_no\nT1\n",
                "accounts.csv": "username\ns1\n",
                "colleges.csv": "college_code\nC1\n",
            }
        )
        contents = read_csv_archive(archive)
        expected = [
            dataset
            for dataset in CSV_DATASET_ORDER
            if dataset in {"colleges", "accounts", "teachers", "students"}
        ]
        self.assertEqual(
            [member.dataset for member in contents.members],
            expected,
        )
        # 以路径 basename 识别，保留原始（规范化后）的相对路径。
        self.assertEqual(contents.members[0].file_name, "colleges.csv")
        self.assertEqual(contents.members[2].file_name, "Teacher.csv")
        self.assertEqual(contents.members[3].file_name, "pack/Students.CSV")

    def test_non_csv_and_platform_metadata_are_ignored(self) -> None:
        archive = _zip_bytes(
            {
                "README.txt": "not csv",
                "folder/": b"",
                "colleges.csv": "college_code,college_name\nC1,Demo\n",
                "__MACOSX/._students.csv": "resource fork",
                "folder/.hidden.csv": "hidden",
            }
        )
        contents = read_csv_archive(archive)
        self.assertEqual([member.dataset for member in contents.members], ["colleges"])
        self.assertEqual(
            contents.ignored_files,
            ("README.txt", "__MACOSX/._students.csv", "folder/.hidden.csv"),
        )

    def test_system_export_and_template_file_names_are_accepted(self) -> None:
        archive = _zip_bytes(
            {
                "students-20261224-120000.csv": "student_no\nS1\n",
                "Teachers-template.csv": "employee_no\nT1\n",
                "colleges.csv": "college_code\nC1\n",
            }
        )
        contents = read_csv_archive(archive)
        self.assertEqual(
            [member.dataset for member in contents.members],
            ["colleges", "teachers", "students"],
        )
        self.assertEqual(contents.members[1].file_name, "Teachers-template.csv")
        self.assertEqual(
            contents.members[2].file_name,
            "students-20261224-120000.csv",
        )

    def test_unknown_csv_name_is_rejected(self) -> None:
        archive = _zip_bytes(
            {
                "colleges.csv": "college_code,college_name\nC1,Demo\n",
                "orphan.csv": "x\n1\n",
            }
        )
        with self.assertRaises(ValidationError) as raised:
            read_csv_archive(archive)
        self.assertEqual(raised.exception.details.get("files"), ["orphan.csv"])

    def test_duplicate_dataset_after_case_folding_is_rejected(self) -> None:
        archive = _zip_bytes(
            {
                "Teacher.csv": "employee_no\nT1\n",
                "folder/students.csv": "student_no\nS1\n",
                "folder/teachers.CSV": "employee_no\nT2\n",
            }
        )
        with self.assertRaises(ValidationError) as raised:
            read_csv_archive(archive)
        self.assertEqual(raised.exception.details.get("dataset"), "teachers")
        self.assertEqual(
            raised.exception.details.get("files"),
            ["Teacher.csv", "folder/teachers.CSV"],
        )

    def test_empty_or_non_zip_payload_is_rejected(self) -> None:
        for payload in (b"", b"not a zip", b"PK\x03\x04broken"):
            with self.subTest(payload=payload):
                with self.assertRaises(ValidationError):
                    read_csv_archive(payload)
        with self.assertRaises(ValidationError):
            read_csv_archive(bytearray(b"not a zip"))

    def test_path_traversal_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            read_csv_archive(_zip_bytes({"../students.csv": "student_no\nS1\n"}))

    def test_no_recognized_csv_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValidationError, "没有可识别的 CSV"):
            read_csv_archive(_zip_bytes({"README.md": "demo"}))

    def test_member_size_limit_is_enforced(self) -> None:
        archive = _zip_bytes({"colleges.csv": b"12345"})
        with patch.object(archive_module, "MAX_ARCHIVE_MEMBER_BYTES", 4):
            with self.assertRaisesRegex(ValidationError, "文件过大"):
                read_csv_archive(archive)

    def test_total_uncompressed_size_limit_is_enforced(self) -> None:
        archive = _zip_bytes(
            {
                "colleges.csv": b"12345",
                "majors.csv": b"12345",
            }
        )
        with patch.object(archive_module, "MAX_ARCHIVE_MEMBER_BYTES", 100):
            with patch.object(archive_module, "MAX_ARCHIVE_TOTAL_BYTES", 6):
                with self.assertRaisesRegex(ValidationError, "总大小过大"):
                    read_csv_archive(archive)

    def test_entry_count_limit_is_enforced(self) -> None:
        archive = _zip_bytes({"colleges.csv": "college_code\nC1\n"})
        with patch.object(archive_module, "MAX_ARCHIVE_ENTRIES", 0):
            with self.assertRaisesRegex(ValidationError, "条目过多"):
                read_csv_archive(archive)


if __name__ == "__main__":
    unittest.main()
