from __future__ import annotations

import base64
import unittest
from decimal import Decimal

from academic_backend.interfaces.dto.academic import (
    EnterGradesRequest,
    GradeEntryItem,
)
from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.identity import CreateAccountRequest
from academic_backend.interfaces.dto.teaching import (
    CreateClassroomRequest,
    CreateSemesterRequest,
)
from academic_backend.interfaces.errors import ValidationError

from academic_http.codec import decode_value, describe_type


class CodecTestCase(unittest.TestCase):
    def test_decode_page_request(self) -> None:
        page = decode_value({"page": 2, "page_size": 10}, PageRequest)
        self.assertIsInstance(page, PageRequest)
        self.assertEqual(page.offset, 10)

    def test_decode_nested_tuple_and_decimal(self) -> None:
        payload = {
            "offering_id": 7,
            "entries": [
                {
                    "enrollment_id": 1,
                    "usual_score": "80.5",
                    "exam_score": 90,
                }
            ],
            "idempotency_key": None,
        }
        request = decode_value(payload, EnterGradesRequest)
        self.assertIsInstance(request, EnterGradesRequest)
        self.assertIsInstance(request.entries[0], GradeEntryItem)
        self.assertEqual(request.entries[0].usual_score, Decimal("80.5"))
        self.assertEqual(request.entries[0].exam_score, Decimal("90"))
        self.assertIsNone(request.idempotency_key)

    def test_decode_dates_and_optional_fields(self) -> None:
        payload = {
            "semester_code": "2026-1",
            "academic_year": "2026-2027",
            "term": 1,
            "start_date": "2026-09-01",
            "end_date": "2027-01-15",
            "selection_start": None,
            "selection_end": None,
            "grade_entry_start": None,
            "grade_entry_end": None,
            "is_current": True,
        }
        request = decode_value(payload, CreateSemesterRequest)
        self.assertEqual(request.start_date.isoformat(), "2026-09-01")
        self.assertIsNone(request.selection_start)
        self.assertTrue(request.is_current)

    def test_decode_defaults_and_tuple_of_strings(self) -> None:
        request = decode_value(
            {
                "person_id": 1,
                "username": "alice",
                "password": "Password1",
                "role_codes": ["student"],
            },
            CreateAccountRequest,
        )
        self.assertEqual(request.role_codes, ("student",))

    def test_unknown_field_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            decode_value(
                {"building": "A", "room_number": "101", "capacity": 30, "unknown": 1},
                CreateClassroomRequest,
            )

    def test_missing_required_field_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            decode_value(
                {"building": "A", "room_number": "101"}, CreateClassroomRequest
            )

    def test_type_mismatch_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            decode_value(
                {"building": "A", "room_number": "101", "capacity": "30"},
                CreateClassroomRequest,
            )

    def test_describe_type(self) -> None:
        self.assertEqual(describe_type(PageRequest), "PageRequest")
        self.assertIn("int", describe_type(int | None))

    def test_decode_bytes_from_base64(self) -> None:
        raw = b"PK\x03\x04zip-demo"
        self.assertEqual(
            decode_value(base64.b64encode(raw).decode("ascii"), bytes),
            raw,
        )
        self.assertEqual(decode_value(raw, bytes), raw)
        with self.assertRaises(ValidationError):
            decode_value("this is not base64!", bytes)


if __name__ == "__main__":
    unittest.main()
