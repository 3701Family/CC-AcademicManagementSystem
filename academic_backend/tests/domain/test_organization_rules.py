from __future__ import annotations

import unittest

from academic_backend.domain.organization import rules


class OrganizationRulesTestCase(unittest.TestCase):
    def test_code_and_number_validation(self) -> None:
        self.assertTrue(rules.validate_code("CS-01", "学院编码").allowed)
        self.assertFalse(rules.validate_code("", "学院编码").allowed)
        self.assertTrue(rules.validate_number("20240001", "学号").allowed)
        self.assertFalse(rules.validate_number("a", "学号").allowed)

    def test_year_validation(self) -> None:
        self.assertTrue(rules.validate_years(2024, 2028, 4).allowed)
        self.assertFalse(rules.validate_years(2024, 2025, 4).allowed)
        self.assertFalse(rules.validate_years(2024, 2029, 4).allowed)

    def test_study_status_transition(self) -> None:
        self.assertTrue(rules.can_change_study_status("active", "graduated").allowed)
        self.assertTrue(rules.can_change_study_status("active", "leave").allowed)
        self.assertFalse(rules.can_change_study_status("graduated", "active").allowed)
        self.assertFalse(rules.can_change_study_status("active", "unknown").allowed)

    def test_membership_and_assignment_targets(self) -> None:
        self.assertTrue(rules.validate_membership_target("active", "active").allowed)
        self.assertFalse(rules.validate_membership_target("graduated", "active").allowed)
        self.assertFalse(rules.validate_membership_target("active", "inactive").allowed)
        self.assertFalse(rules.validate_counselor_assignment("inactive", "active").allowed)
        self.assertTrue(rules.validate_counselor_assignment("active", "active").allowed)


if __name__ == "__main__":
    unittest.main()
