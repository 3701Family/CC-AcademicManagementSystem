from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from academic_backend.domain.teaching import rules


class TeachingRulesTestCase(unittest.TestCase):
    def test_credits_and_hours(self) -> None:
        self.assertTrue(rules.validate_credits(Decimal("3.0")).allowed)
        self.assertFalse(rules.validate_credits(Decimal("0")).allowed)
        self.assertTrue(rules.validate_hours(48).allowed)
        self.assertFalse(rules.validate_hours(0).allowed)

    def test_semester_dates(self) -> None:
        self.assertTrue(
            rules.validate_semester_dates(
                start_date=date(2026, 9, 1),
                end_date=date(2027, 1, 15),
                selection_start=date(2026, 8, 20),
                selection_end=date(2026, 9, 10),
                grade_entry_start=date(2027, 1, 10),
                grade_entry_end=date(2027, 1, 31),
            ).allowed
        )
        self.assertFalse(
            rules.validate_semester_dates(
                start_date=date(2026, 9, 1),
                end_date=date(2027, 1, 15),
                selection_start=date(2026, 9, 20),
                selection_end=date(2026, 9, 10),
                grade_entry_start=None,
                grade_entry_end=None,
            ).allowed
        )

    def test_status_transitions(self) -> None:
        self.assertTrue(rules.can_change_semester_status("planned", "active").allowed)
        self.assertFalse(rules.can_change_semester_status("archived", "active").allowed)
        self.assertTrue(rules.can_change_offering_status("draft", "open").allowed)
        self.assertFalse(rules.can_change_offering_status("finished", "open").allowed)

    def test_schedule_conflict(self) -> None:
        self.assertFalse(
            rules.schedules_conflict(
                weekday_a=1,
                start_period_a=1,
                end_period_a=2,
                start_week_a=1,
                end_week_a=16,
                weekday_b=1,
                start_period_b=2,
                end_period_b=3,
                start_week_b=8,
                end_week_b=18,
            ).allowed
        )
        self.assertTrue(
            rules.schedules_conflict(
                weekday_a=1,
                start_period_a=1,
                end_period_a=2,
                start_week_a=1,
                end_week_a=16,
                weekday_b=2,
                start_period_b=1,
                end_period_b=2,
                start_week_b=1,
                end_week_b=16,
            ).allowed
        )

    def test_offering_weights(self) -> None:
        self.assertTrue(
            rules.validate_offering(
                capacity=40,
                min_students=10,
                usual_weight_percent=40,
                exam_weight_percent=60,
            ).allowed
        )
        self.assertFalse(
            rules.validate_offering(
                capacity=40,
                min_students=10,
                usual_weight_percent=50,
                exam_weight_percent=60,
            ).allowed
        )

    def test_classroom_reservation_basic_validation(self) -> None:
        self.assertTrue(
            rules.validate_classroom_reservation(
                weekday=3,
                week_no=2,
                start_period=1,
                end_period=2,
                requested_seats=4,
                capacity=6,
            ).allowed
        )
        self.assertFalse(
            rules.validate_classroom_reservation(
                weekday=3,
                week_no=2,
                start_period=1,
                end_period=2,
                requested_seats=0,
                capacity=6,
            ).allowed
        )
        self.assertFalse(
            rules.validate_classroom_reservation(
                weekday=3,
                week_no=2,
                start_period=1,
                end_period=2,
                requested_seats=7,
                capacity=6,
            ).allowed
        )
        self.assertFalse(
            rules.validate_classroom_reservation(
                weekday=3,
                week_no=31,
                start_period=1,
                end_period=2,
                requested_seats=1,
                capacity=6,
            ).allowed
        )

    def test_classroom_reservation_transitions(self) -> None:
        self.assertTrue(
            rules.can_review_classroom_reservation("pending", "approved").allowed
        )
        self.assertTrue(
            rules.can_review_classroom_reservation("pending", "rejected").allowed
        )
        self.assertFalse(
            rules.can_review_classroom_reservation("approved", "rejected").allowed
        )
        self.assertFalse(
            rules.can_review_classroom_reservation("pending", "cancelled").allowed
        )
        self.assertTrue(rules.can_cancel_classroom_reservation("pending").allowed)
        self.assertTrue(rules.can_cancel_classroom_reservation("approved").allowed)
        self.assertFalse(rules.can_cancel_classroom_reservation("rejected").allowed)
        self.assertFalse(rules.can_cancel_classroom_reservation("cancelled").allowed)


if __name__ == "__main__":
    unittest.main()
