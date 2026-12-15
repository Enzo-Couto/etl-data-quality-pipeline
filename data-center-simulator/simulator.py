"""Pure calculations for the data center simulator, kept free of Streamlit so they can be tested."""
from __future__ import annotations

HOURS_PER_MONTH = 730


def estimate(
    servers: int,
    utilization: float,
    idle_watts: float,
    peak_watts: float,
    pue: float,
    energy_price: float,
    capacity_kw: float,
    carbon_kg_kwh: float,
) -> dict[str, float]:
    it_kw = servers * (idle_watts + utilization / 100 * (peak_watts - idle_watts)) / 1000
    facility_kw = it_kw * pue
    monthly_kwh = facility_kw * HOURS_PER_MONTH
    return {
        "it_kw": it_kw,
        "facility_kw": facility_kw,
        "monthly_kwh": monthly_kwh,
        "monthly_cost": monthly_kwh * energy_price,
        "monthly_co2": monthly_kwh * carbon_kg_kwh,
        "capacity_used": facility_kw / capacity_kw * 100 if capacity_kw else 0,
        "headroom_kw": capacity_kw - facility_kw,
    }
