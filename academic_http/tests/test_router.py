from __future__ import annotations

import unittest

from academic_backend.interfaces.dto.identity import LoginResult
from academic_backend.interfaces.errors import (
    AuthenticationError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)

from academic_http.router import FacadeRouter
from academic_http.tests.support import FakeBackend


class RouterTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.router = FacadeRouter(FakeBackend())

    def test_login_accepts_direct_dto_and_named_dto(self) -> None:
        direct = self.router.call(
            "auth",
            "login",
            {"username": "admin", "password": "secret"},
            None,
        )
        named = self.router.call(
            "auth",
            "login",
            {"request": {"username": "admin", "password": "secret"}},
            None,
        )
        self.assertIsInstance(direct, LoginResult)
        self.assertEqual(direct.session_token, "admin-token")
        self.assertEqual(named.session_token, "admin-token")

    def test_token_is_required_for_tokenized_methods(self) -> None:
        with self.assertRaises(AuthenticationError):
            self.router.call("admin", "list_roles", {}, None)

    def test_permission_denied_from_facade_is_preserved(self) -> None:
        with self.assertRaises(PermissionDeniedError):
            self.router.call("admin", "list_roles", {}, "student-token")

    def test_primitive_parameter_is_decoded(self) -> None:
        person = self.router.call(
            "admin", "get_person", {"person_id": 7}, "admin-token"
        )
        self.assertEqual(person.person_id, 7)

    def test_direct_and_named_document_dto(self) -> None:
        direct = self.router.call(
            "admin",
            "create_college",
            {"college_code": "CS", "college_name": "计算机学院"},
            "admin-token",
        )
        named = self.router.call(
            "admin",
            "create_college",
            {"request": {"college_code": "CS", "college_name": "计算机学院"}},
            "admin-token",
        )
        self.assertEqual(direct.resource_id, named.resource_id)

    def test_nested_dto_tuple_is_decoded(self) -> None:
        result = self.router.call(
            "teacher",
            "enter_grades",
            {
                "offering_id": 10,
                "entries": [
                    {
                        "enrollment_id": 1,
                        "usual_score": "80",
                        "exam_score": "90",
                    }
                ],
            },
            "admin-token",
        )
        self.assertEqual(result.data["entry_count"], 1)

    def test_optional_fields_and_list_response(self) -> None:
        result = self.router.call(
            "student",
            "enroll",
            {"offering_id": 10, "idempotency_key": "k1"},
            "student-token",
        )
        self.assertEqual(result.data["idempotency_key"], "k1")

        timetable = self.router.call(
            "student",
            "timetable",
            {"semester_id": 1, "weekday": 2},
            "student-token",
        )
        self.assertEqual(timetable[0].weekday, 2)

    def test_unknown_route_is_rejected(self) -> None:
        with self.assertRaises(NotFoundError):
            self.router.call("nope", "method", {}, None)
        with self.assertRaises(NotFoundError):
            self.router.call("auth", "missing", {}, None)

    def test_unknown_parameter_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            self.router.call(
                "admin", "list_roles", {"unexpected": 1}, "admin-token"
            )
        with self.assertRaises(ValidationError):
            self.router.call(
                "admin",
                "get_person",
                {"person_id": 1, "unexpected": 1},
                "admin-token",
            )

    def test_body_for_no_parameter_method_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            self.router.call("admin", "list_roles", {"x": 1}, "admin-token")

    def test_catalog_lists_public_methods_and_signatures(self) -> None:
        catalog = self.router.catalog()
        self.assertFalse(catalog["facades"]["auth"]["login"]["token_required"])
        self.assertTrue(catalog["facades"]["admin"]["list_roles"]["token_required"])
        params = catalog["facades"]["admin"]["create_college"]["params"]
        self.assertEqual(params[0]["name"], "request")
        self.assertEqual(params[0]["type"], "CreateCollegeRequest")
        self.assertNotIn("_require_admin", catalog["facades"]["admin"])


if __name__ == "__main__":
    unittest.main()
