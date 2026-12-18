import unittest
from decimal import Decimal

from tools.t2_lot import lot


class T2LotTest(unittest.TestCase):
    def test_first_lot_separates_unused_stock_and_setup(self):
        row = lot(5, 50, 10, "6", "50", "100", "25")
        self.assertEqual(row["cash_required"], 475)
        self.assertEqual(row["inventory_at_cost"], 315)
        self.assertEqual(row["landed_each"], 7)
        self.assertEqual(row["per_attempt_if_no_reuse"], 95)
        self.assertEqual(row["cost_consumed"] + row["inventory_at_cost"] + row["one_time"], 475)

    def test_pack_rounds_up_after_minimum_or_demand(self):
        for need, minimum in [(51, 5), (5, 51)]:
            row = lot(need, minimum, 10, "5.85", "0", "0", "0")
            self.assertEqual(row["order_units"], 60)
            self.assertEqual(row["cash_required"], Decimal("351.00"))

    def test_exact_order_and_no_one_time_cost(self):
        row = lot(5, 1, 1, "10", "20", "0", "0")
        self.assertEqual(row["unused_units"], 0)
        self.assertEqual(row["per_attempt_if_no_reuse"], row["landed_each"])

    def test_bad_quote(self):
        for price in ("-1", "NaN", "?", "Infinity"):
            with self.assertRaises(ValueError):
                lot(5, 1, 1, price, "0", "0", "0")
        with self.assertRaises(ValueError):
            lot(5, 1, 0, "1", "0", "0", "0")
