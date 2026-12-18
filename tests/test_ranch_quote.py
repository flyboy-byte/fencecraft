import unittest
from dataclasses import replace

from tools.ranch_quote import SITES, RanchWork, Terms, compare_work, quote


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

    def test_annual_work_and_total_cash_use_different_periods(self):
        q = quote(30, SITES["lte"], Terms())
        work = RanchWork(6000, 80, 500, 20, 30)
        result = compare_work(q, 5, work)
        self.assertEqual(result["cash_savings"], -9390)
        self.assertEqual(result["net_hours_saved_year"], 60)
        self.assertEqual(result["hours_needed_year"], 62.6)
        self.assertEqual(result["savings_including_time"], -390)
        self.assertTrue(result["possible_on_time_alone"])

    def test_no_time_value_and_unreachable_threshold(self):
        for rate in (0, 1):
            result = compare_work({"customer_total": 200}, 1, RanchWork(0, 10, 0, 0, rate))
            self.assertFalse(result["possible_on_time_alone"])
            self.assertEqual(result["hours_needed_year"], 200 if rate else None)

    def test_cheaper_but_more_work(self):
        result = compare_work({"customer_total": 100}, 2, RanchWork(200, 0, 0, 5, 11))
        self.assertEqual(result["hours_needed_year"], 0)
        self.assertEqual(result["savings_including_time"], -10)

    def test_invalid_owner_inputs(self):
        for bad in (-1, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                compare_work({"customer_total": 100}, 1, RanchWork(0, 10, bad, 0, 10))
