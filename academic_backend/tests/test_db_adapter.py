from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from academic_backend.infrastructure.db_adapter.client import DbResult, encode_param
from academic_backend.infrastructure.db_adapter.errors import DbHttpError, translate_db_error
from academic_backend.interfaces.errors import (
    BusinessRuleError,
    ConflictError,
    DatabaseError,
    ErrorCode,
    ServiceUnavailableError,
    ValidationError,
)


class ParameterEncodingTestCase(unittest.TestCase):
    def test_scalar_types(self) -> None:
        self.assertIsNone(encode_param(None))
        self.assertTrue(encode_param(True))
        self.assertEqual(encode_param(12), 12)
        self.assertEqual(encode_param("text"), "text")
        self.assertEqual(encode_param(Decimal("12.30")), "12.30")
        self.assertEqual(encode_param(date(2026, 9, 1)), "2026-09-01")

    def test_nested_value_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            encode_param({"nested": 1})


class ResultDecodingTestCase(unittest.TestCase):
    def test_rows_and_command(self) -> None:
        result = DbResult.from_payload(
            {
                "kind": "rows",
                "columns": [
                    {"name": "id", "type_code": "INT", "type_name": "integer"},
                    {"name": "name", "type_code": "TEXT", "type_name": "text"},
                ],
                "rows": [[1, "alice"], [2, None]],
                "affected_rows": None,
                "truncated": False,
                "tx_state": "none",
            }
        )
        self.assertEqual(result.kind, "rows")
        self.assertEqual(result.as_dicts()[1], {"id": 2, "name": None})
        self.assertFalse(result.truncated)


class ErrorTranslationTestCase(unittest.TestCase):
    def test_unique_violation(self) -> None:
        error = translate_db_error(
            DbHttpError(400, "SQL_ERROR", "23505", "duplicate key")
        )
        self.assertIsInstance(error, ConflictError)
        self.assertEqual(error.details["sqlstate"], "23505")

    def test_check_violation(self) -> None:
        error = translate_db_error(DbHttpError(400, "SQL_ERROR", "23514", "check failed"))
        self.assertIsInstance(error, BusinessRuleError)

    def test_unknown_sql_error(self) -> None:
        error = translate_db_error(DbHttpError(400, "SQL_ERROR", "42601", "syntax error"))
        self.assertIsInstance(error, DatabaseError)

    def test_service_unavailable(self) -> None:
        error = translate_db_error(DbHttpError(503, "SERVICE_UNAVAILABLE", None, "not ready"))
        self.assertIsInstance(error, ServiceUnavailableError)
        self.assertEqual(error.code, ErrorCode.SERVICE_UNAVAILABLE)

    def test_auth_failure(self) -> None:
        error = translate_db_error(DbHttpError(401, "AUTH_FAILED", "28P01", "auth failed"))
        self.assertIsInstance(error, ServiceUnavailableError)


if __name__ == "__main__":
    unittest.main()
