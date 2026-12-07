"""FinOps + GreenOps calculation model for WasteZero AI.

Methodology references:
- Grid carbon intensity: 0.418 kg CO2e / kWh (IEA global electricity average).
- Datacenter PUE (Power Usage Effectiveness): 1.20 (hyperscale average).
- Tree absorption equivalence: ~21.77 kg CO2 / mature tree / year (US EPA).
- Passenger vehicle equivalence: ~0.400 kg CO2 / mile (US EPA).
"""

from __future__ import annotations

GLOBAL_GRID_KG_CO2_PER_KWH = 0.418
HYPERSCALE_PUE = 1.20
KG_CO2_PER_TREE_YEAR = 21.77
KG_CO2_PER_CAR_MILE = 0.400


def kwh_to_co2_kg(kwh: float, grid_intensity: float = GLOBAL_GRID_KG_CO2_PER_KWH) -> float:
    """Convert raw compute kWh (including PUE) to kg CO2e."""
    return round(kwh * grid_intensity, 2)


def compute_impact(
    monthly_usd: float,
    monthly_kwh: float,
    grid_intensity: float = GLOBAL_GRID_KG_CO2_PER_KWH,
) -> tuple[float, float, float]:
    """Return rounded (monthly_usd, monthly_kwh, monthly_co2_kg)."""
    usd = round(max(0.0, monthly_usd), 2)
    kwh = round(max(0.0, monthly_kwh), 2)
    co2 = kwh_to_co2_kg(kwh, grid_intensity=grid_intensity)
    return usd, kwh, co2


def co2_equivalents(annual_co2_kg: float) -> tuple[float, float]:
    """Return (trees_yearly, car_miles_not_driven_yearly)."""
    trees = round(annual_co2_kg / KG_CO2_PER_TREE_YEAR, 1) if annual_co2_kg > 0 else 0.0
    miles = round(annual_co2_kg / KG_CO2_PER_CAR_MILE, 1) if annual_co2_kg > 0 else 0.0
    return trees, miles


def score_to_grade(waste_score: int) -> str:
    """Map 0..100 waste score (lower is better) to A+..F efficiency grade."""
    if waste_score <= 5:
        return "A+"
    if waste_score <= 15:
        return "A"
    if waste_score <= 30:
        return "B"
    if waste_score <= 50:
        return "C"
    if waste_score <= 70:
        return "D"
    return "F"
