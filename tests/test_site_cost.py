import unittest

from tools.site_cost import compare, template


class SiteCostTest(unittest.TestCase):
    def setUp(self):
        self.data = template()
        self.data["head"] = 30
        self.rows = self.data["options"]
        self.pi = self.rows["pi_router"]
        self.pi.update(stations=2, installed_each=500, billed_mb_month=500, plan_month=1,
                       included_mb=100, per_extra_mb=.03, other_month=2,
                       visits_total=1, site_verified=True)

    def test_per_station_plan_and_shared_trip(self):
        row = compare(self.data)["pi_router"]
        self.assertEqual(row["data_month_all"], 26)
        self.assertEqual(row["total"], 1000 + 30 * 60 + 400)
        self.assertEqual(row["with_one_extra_visit"], 3600)
        self.assertAlmostEqual(row["per_head_month"], 3200 / 1800)

    def test_no_credit_for_unused_data(self):
        self.pi["billed_mb_month"] = 0
        self.assertEqual(compare(self.data)["pi_router"]["data_month_all"], 2)

    def test_only_verified_complete_sites_set_the_baseline(self):
        self.rows["s3_cat1"] = dict(self.pi, stations=1, site_verified=False)
        rows = compare(self.data)
        self.assertNotIn("total", rows["lte_m_candidate"])
        self.assertNotIn("above_lowest_verified", rows["s3_cat1"])
        self.assertEqual(rows["pi_router"]["above_lowest_verified"], 0)
        self.rows["s3_cat1"]["site_verified"] = True
        self.assertEqual(compare(self.data)["pi_router"]["above_lowest_verified"], 1400)

    def test_reject_bad_inputs_even_when_another_field_is_missing(self):
        for key, value in [("stations", 1.5), ("site_verified", 1), ("plan_month", -1),
                           ("per_extra_mb", float("nan")), ("visits_total", True)]:
            self.rows["s3_cat1"] = dict(template()["options"]["s3_cat1"], **{key: value})
            with self.assertRaises(ValueError):
                compare(self.data)
