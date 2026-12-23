from __future__ import annotations

import unittest
from decimal import Decimal

from academic_backend.domain.academic import rules


class AcademicRulesTestCase(unittest.TestCase):
    def test_final_score_and_grade_point(self) -> None:
        final = rules.compute_final_score(
            Decimal("80"), Decimal("90"), 40, 60
        )
        self.assertEqual(final, Decimal("86.00"))
        self.assertEqual(rules.compute_grade_point(final), Decimal("3.70"))
        self.assertEqual(rules.compute_grade_point(Decimal("59.99")), Decimal("0.00"))
        self.assertTrue(rules.is_passed(Decimal("60.00")))
        self.assertFalse(rules.is_passed(Decimal("59.99")))

    def test_enrollment_transitions(self) -> None:
        self.assertTrue(rules.can_change_enrollment_status("dropped", "enrolled").allowed)
        self.assertFalse(rules.can_change_enrollment_status("completed", "enrolled").allowed)
        self.assertTrue(rules.can_drop_enrollment("enrolled").allowed)
        self.assertFalse(rules.can_drop_enrollment("completed").allowed)

    def test_grade_states(self) -> None:
        self.assertTrue(rules.can_transition_grade("draft", "submitted").allowed)
        self.assertTrue(rules.can_transition_grade("locked", "published").allowed)
        self.assertFalse(rules.can_transition_grade("published", "draft").allowed)
        self.assertTrue(rules.can_modify_grade("draft").allowed)
        self.assertFalse(rules.can_modify_grade("locked").allowed)

    def test_prerequisites(self) -> None:
        self.assertTrue(
            rules.prerequisites_satisfied(
                [(1, Decimal("60")), (2, Decimal("70"))],
                {1: Decimal("80"), 2: Decimal("75")},
            ).allowed
        )
        self.assertFalse(
            rules.prerequisites_satisfied([(1, Decimal("60"))], {}).allowed
        )
        self.assertFalse(
            rules.prerequisites_satisfied(
                [(1, Decimal("60"))], {1: Decimal("50")}
            ).allowed
        )

    def test_grade_change_and_evaluation_validation(self) -> None:
        self.assertTrue(
            rules.validate_grade_change(Decimal("80"), "复核后更正").allowed
        )
        self.assertFalse(rules.validate_grade_change(Decimal("80"), "").allowed)
        self.assertTrue(rules.can_request_grade_change("published", Decimal("80")).allowed)
        self.assertFalse(rules.can_request_grade_change("draft", Decimal("80")).allowed)
        self.assertTrue(rules.validate_evaluation_scores(5, 4, 3).allowed)
        self.assertFalse(rules.validate_evaluation_scores(6, 4, 3).allowed)
        self.assertTrue(rules.capacity_available(39, 40).allowed)
        self.assertFalse(rules.capacity_available(40, 40).allowed)


if __name__ == "__main__":
    unittest.main()
