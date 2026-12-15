import unittest
from dataclasses import replace

from tools.ranch_quote import SITES, Terms, quote


class RanchQuoteTest(unittest.TestCase):
    def test_install_and_recurring_cash_are_counted_once(self):
        terms = Terms()
        q = quote(30, SITES["bridge"], terms)
        self.assertEqual(q["spares"], 2)
        self.assertEqual(q["installed_cost"], 1515)
        self.assertEqual(q["customer_upfront"], 9470)
        self.assertAlmostEqual(q["warranty_reserve"], 420)
        self.assertAlmostEqual(q["upfront_contribution"], 2338.25)
        self.assertEqual(q["customer_total"], 14210)
        self.assertAlmostEqual(
            q["first_year_contribution"], q["upfront_contribution"] + 12 * q["monthly_contribution"],
        )

    def test_support_overrun_negates_small_ranch_service_margin(self):
        q = quote(30, SITES["lte"], replace(Terms(), support_min=60))
        self.assertEqual(q["customer_monthly"], 97)
        self.assertLess(q["monthly_contribution"], 0)
        self.assertIsNone(q["renewal_ranches_to_cover_annual_fixed"])
