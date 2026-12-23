from __future__ import annotations

import unittest
from decimal import Decimal

from academic_backend.config.dictionaries import DEFAULT_RULE_THRESHOLDS
from academic_backend.domain.reporting import rules


class ReportingRulesTestCase(unittest.TestCase):
    def test_summarize_scores(self) -> None:
        thresholds = {key: Decimal(str(value)) for key, value in DEFAULT_RULE_THRESHOLDS.items()}
        summary = rules.summarize_scores(
            [Decimal("90"), Decimal("80"), Decimal("60"), Decimal("50")], thresholds
        )
        self.assertEqual(summary.count, 4)
        self.assertEqual(summary.average_score, Decimal("70.00"))
        self.assertEqual(summary.maximum_score, Decimal("90"))
        self.assertEqual(summary.minimum_score, Decimal("50"))
        self.assertEqual(summary.pass_rate, Decimal("0.7500"))
        self.assertEqual([band.count for band in summary.bands], [1, 1, 1, 1])

    def test_warning_and_scholarship(self) -> None:
        thresholds = {key: Decimal(str(value)) for key, value in DEFAULT_RULE_THRESHOLDS.items()}
        self.assertEqual(rules.warning_level(Decimal("55"), 2, thresholds), "serious")
        self.assertEqual(rules.warning_level(Decimal("55"), 0, thresholds), "warning")
        self.assertIsNone(rules.warning_level(Decimal("85"), 0, thresholds))
        self.assertTrue(rules.is_scholarship_candidate(Decimal("90"), 0, thresholds))
        self.assertFalse(rules.is_scholarship_candidate(Decimal("90"), 1, thresholds))

    def test_rates(self) -> None:
        self.assertEqual(rules.saturation_rate(2, 10), Decimal("0.2000"))
        self.assertEqual(rules.saturation_rate(0, 0), Decimal("0.0000"))
        self.assertEqual(rules.ROOM_WEEKLY_SLOTS, 140)
        self.assertEqual(rules.utilization_rate(4), Decimal("0.0286"))


if __name__ == "__main__":
    unittest.main()
