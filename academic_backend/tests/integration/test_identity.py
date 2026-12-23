from __future__ import annotations

import os
import secrets
import unittest

from academic_backend.app import create_backend
from academic_backend.config.settings import AppConfig
from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.identity import (
    AccountAccessDTO,
    AccountQueryRequest,
    AccountStatusRequest,
    AuditQueryRequest,
    ChangePasswordRequest,
    CreateAccountRequest,
    CreatePersonRequest,
    CreateRoleRequest,
    LoginRequest,
    PersonQueryRequest,
    RegistrationQueryRequest,
    RegistrationReviewRequest,
    RegistrationSubmitRequest,
    RoleRequestQueryRequest,
    RoleRequestReviewRequest,
    RoleRequestSubmitRequest,
)
from academic_backend.interfaces.errors import (
    AuthenticationError,
    BusinessRuleError,
    PermissionDeniedError,
)

RUN_INTEGRATION = os.environ.get("ACADEMIC_RUN_INTEGRATION") == "1"


@unittest.skipUnless(RUN_INTEGRATION, "设置 ACADEMIC_RUN_INTEGRATION=1 后运行 WKGDB 集成测试")
class IdentityIntegrationTestCase(unittest.TestCase):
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
        cls.suffix = secrets.token_hex(4)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.backend.close()

    def _create_student(self, username: str) -> tuple[int, int, object]:
        person_id = self.backend.admin.create_person(
            self.admin.session_token, CreatePersonRequest(full_name="测试学生")
        ).resource_id
        account_id = self.backend.admin.create_account(
            self.admin.session_token,
            CreateAccountRequest(
                person_id=person_id,
                username=username,
                password="Student123!",
                role_codes=("student",),
            ),
        ).resource_id
        session = self.backend.auth.login(
            LoginRequest(username=username, password="Student123!")
        )
        return int(person_id), int(account_id), session

    def test_admin_login_and_audit(self) -> None:
        roles = {role.role_code for role in self.backend.admin.list_roles(self.admin.session_token)}
        self.assertTrue({"admin", "student", "teacher", "counselor"}.issubset(roles))
        self.assertTrue(self.backend.admin.get_person(self.admin.session_token, 1))
        with self.assertRaises(AuthenticationError):
            self.backend.auth.login(LoginRequest(username="it_admin", password="wrong-pass1"))
        with self.assertRaises(AuthenticationError):
            self.backend.auth.login(LoginRequest(username="no-such-user", password="anything1"))
        audit = self.backend.admin.list_audit(
            self.admin.session_token,
            AuditQueryRequest(page=PageRequest(1, 50), actor_username="it_admin", result="failed"),
        )
        self.assertGreaterEqual(audit.total, 1)

    def test_account_creation_permission_and_disable(self) -> None:
        username = f"stu_{self.suffix}_a"
        _, account_id, session = self._create_student(username)
        self.assertEqual(session.roles, ("student",))
        with self.assertRaises(PermissionDeniedError):
            self.backend.admin.create_person(
                session.session_token, CreatePersonRequest(full_name="越权")
            )
        with self.assertRaises(BusinessRuleError):
            self.backend.admin.set_account_status(
                self.admin.session_token,
                AccountStatusRequest(account_id=self.admin.account_id, enabled=False),
            )
        self.backend.admin.set_account_status(
            self.admin.session_token, AccountStatusRequest(account_id=account_id, enabled=False)
        )
        with self.assertRaises(AuthenticationError):
            self.backend.auth.current_user(session.session_token)

    def test_registration_review_and_role_request(self) -> None:
        username = f"reg_{self.suffix}"
        submitted = self.backend.auth.submit_registration(
            RegistrationSubmitRequest(
                applicant_name="注册用户",
                desired_username=username,
                password="RegUser123!",
            )
        )
        pending = self.backend.admin.list_registration_requests(
            self.admin.session_token,
            RegistrationQueryRequest(page=PageRequest(1, 100), status="pending"),
        )
        target = next(item for item in pending.items if item.request_id == submitted.resource_id)
        self.assertEqual(target.desired_username, username)
        reviewed = self.backend.admin.review_registration(
            self.admin.session_token,
            RegistrationReviewRequest(
                request_id=target.request_id,
                approved=True,
                role_codes=("student",),
                idempotency_key=f"review-reg-{self.suffix}",
            ),
        )
        repeated = self.backend.admin.review_registration(
            self.admin.session_token,
            RegistrationReviewRequest(
                request_id=target.request_id,
                approved=True,
                role_codes=("student",),
                idempotency_key=f"review-reg-{self.suffix}",
            ),
        )
        self.assertEqual(reviewed.status, "approved")
        self.assertEqual(reviewed.resource_id, repeated.resource_id)
        session = self.backend.auth.login(
            LoginRequest(username=username, password="RegUser123!")
        )
        self.assertEqual(session.roles, ("student",))
        self.backend.auth.submit_role_request(
            session.session_token, RoleRequestSubmitRequest(role_code="teacher", reason="任课")
        )
        requests = self.backend.admin.list_role_requests(
            self.admin.session_token,
            RoleRequestQueryRequest(page=PageRequest(1, 100), status="pending"),
        )
        role_request = next(
            item
            for item in requests.items
            if item.account_id == session.account_id and item.role_code == "teacher"
        )
        role_review = self.backend.admin.review_role_request(
            self.admin.session_token,
            RoleRequestReviewRequest(
                request_id=role_request.request_id,
                approved=True,
                idempotency_key=f"review-role-{self.suffix}",
            ),
        )
        repeated_role_review = self.backend.admin.review_role_request(
            self.admin.session_token,
            RoleRequestReviewRequest(
                request_id=role_request.request_id,
                approved=True,
                idempotency_key=f"review-role-{self.suffix}",
            ),
        )
        self.assertEqual(role_review.resource_id, repeated_role_review.resource_id)
        permissions = self.backend.auth.get_permissions(session.session_token).permissions
        self.assertIn("teacher.self", permissions)

    def test_password_change_invalidates_session(self) -> None:
        username = f"pwd_{self.suffix}"
        _, account_id, session = self._create_student(username)
        result = self.backend.auth.change_password(
            session.session_token,
            ChangePasswordRequest(
                old_password="Student123!", new_password="Student456!"
            ),
        )
        self.assertEqual(result.status, "success")
        with self.assertRaises(AuthenticationError):
            self.backend.auth.current_user(session.session_token)
        new_session = self.backend.auth.login(
            LoginRequest(username=username, password="Student456!")
        )
        self.assertEqual(new_session.account_id, account_id)

    def test_role_creation_and_access_listing(self) -> None:
        role_code = f"assistant_{self.suffix}"
        self.backend.admin.create_role(
            self.admin.session_token,
            CreateRoleRequest(role_code=role_code, role_name="助教"),
        )
        accounts = self.backend.admin.list_accounts(
            self.admin.session_token, AccountQueryRequest(page=PageRequest(1, 5))
        )
        self.assertGreaterEqual(accounts.total, 1)
        access: AccountAccessDTO = self.backend.admin.get_account_access(
            self.admin.session_token, self.admin.account_id
        )
        self.assertIn("admin", access.roles)
        persons = self.backend.admin.list_persons(
            self.admin.session_token, PersonQueryRequest(page=PageRequest(1, 5))
        )
        self.assertGreaterEqual(persons.total, 1)


if __name__ == "__main__":
    unittest.main()
