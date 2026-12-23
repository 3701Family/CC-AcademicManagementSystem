from __future__ import annotations

import unittest

from academic_backend.domain.identity import rules
from academic_backend.infrastructure.security.password import PasswordHasher
from academic_backend.interfaces.dto.identity import LoginRequest


class IdentityRulesTestCase(unittest.TestCase):
    def test_username_normalization_and_validation(self) -> None:
        self.assertEqual(rules.normalize_username("  Alice.01 "), "alice.01")
        self.assertTrue(rules.validate_username("alice.01").allowed)
        self.assertFalse(rules.validate_username("a").allowed)
        self.assertFalse(rules.validate_username("bad name").allowed)

    def test_password_policy(self) -> None:
        self.assertFalse(rules.validate_password("short1").allowed)
        self.assertFalse(rules.validate_password("onlyletters").allowed)
        self.assertFalse(rules.validate_password("12345678").allowed)
        self.assertTrue(rules.validate_password("Password1").allowed)

    def test_login_eligibility(self) -> None:
        self.assertTrue(rules.can_login("active", "active").allowed)
        self.assertFalse(rules.can_login("disabled", "active").allowed)
        self.assertFalse(rules.can_login("active", "inactive").allowed)

    def test_account_protection(self) -> None:
        self.assertFalse(
            rules.can_disable_account(
                is_self=True, target_is_admin=False, active_admin_count=3
            ).allowed
        )
        self.assertFalse(
            rules.can_disable_account(
                is_self=False, target_is_admin=True, active_admin_count=1
            ).allowed
        )
        self.assertTrue(
            rules.can_disable_account(
                is_self=False, target_is_admin=True, active_admin_count=2
            ).allowed
        )
        self.assertFalse(rules.can_modify_role_permissions("admin").allowed)
        self.assertTrue(rules.can_modify_role_permissions("teacher").allowed)


class PasswordHasherTestCase(unittest.TestCase):
    def test_hash_is_salted_and_verifiable(self) -> None:
        hasher = PasswordHasher()
        first = hasher.hash("Password1")
        second = hasher.hash("Password1")
        self.assertNotEqual(first, second)
        self.assertTrue(first.startswith("scrypt$"))
        self.assertTrue(hasher.verify("Password1", first))
        self.assertFalse(hasher.verify("Password2", first))
        self.assertFalse(hasher.verify("Password1", "broken"))

    def test_sensitive_dto_field_not_serialized(self) -> None:
        payload = LoginRequest(username="alice", password="Password1").to_dict()
        self.assertNotIn("password", payload)
        self.assertNotIn("Password1", str(payload))


if __name__ == "__main__":
    unittest.main()
