"""Tests for the simulator calculations. Run from this folder with: python -m unittest"""
from __future__ import annotations

import unittest

from simulator import HOURS_PER_MONTH, estimate

BASE = dict(
    servers=100,
    utilization=50,
    idle_watts=100,
    peak_watts=300,
    pue=1.5,
    energy_price=1.0,
    capacity_kw=40,
    carbon_kg_kwh=0.1,
)


class EstimateTests(unittest.TestCase):
    def test_power_interpolates_between_idle_and_peak(self) -> None:
        result = estimate(**BASE)
        # 100 servers * (100 W + 50% of 200 W) = 20 kW of IT load, times PUE 1.5.
        self.assertAlmostEqual(result["it_kw"], 20.0)
        self.assertAlmostEqual(result["facility_kw"], 30.0)

    def test_energy_cost_and_emissions_follow_monthly_hours(self) -> None:
        result = estimate(**BASE)
        self.assertAlmostEqual(result["monthly_kwh"], 30.0 * HOURS_PER_MONTH)
        self.assertAlmostEqual(result["monthly_cost"], 30.0 * HOURS_PER_MONTH)
        self.assertAlmostEqual(result["monthly_co2"], 3.0 * HOURS_PER_MONTH)

    def test_capacity_usage_and_headroom(self) -> None:
        result = estimate(**BASE)
        self.assertAlmostEqual(result["capacity_used"], 75.0)
        self.assertAlmostEqual(result["headroom_kw"], 10.0)

    def test_overload_produces_negative_headroom(self) -> None:
        result = estimate(**{**BASE, "servers": 200})
        self.assertGreater(result["capacity_used"], 100)
        self.assertAlmostEqual(result["headroom_kw"], -20.0)

    def test_idle_and_full_utilization_extremes(self) -> None:
        self.assertAlmostEqual(estimate(**{**BASE, "utilization": 0})["it_kw"], 10.0)
        self.assertAlmostEqual(estimate(**{**BASE, "utilization": 100})["it_kw"], 30.0)

    def test_zero_capacity_does_not_divide_by_zero(self) -> None:
        self.assertEqual(estimate(**{**BASE, "capacity_kw": 0})["capacity_used"], 0)


if __name__ == "__main__":
    unittest.main()
