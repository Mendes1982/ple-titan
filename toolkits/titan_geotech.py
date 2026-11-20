# Copyright 2026 Gold Diamond Studios / PLE Titan Team
"""Civil & Geotechnical Engineering Toolkit: Settlement & Lateral Earth Pressure."""

from __future__ import annotations

import math


def primary_consolidation_settlement(
    h_m: float,
    e0: float,
    cc: float,
    sigma_v0_kpa: float,
    delta_sigma_kpa: float,
    cr: float | None = None,
    sigma_p_kpa: float | None = None,
) -> dict[str, float]:
    """1D Primary Consolidation Settlement calculation.

    Args:
        h_m: Thickness of clay layer in meters.
        e0: Initial void ratio.
        cc: Compression index.
        sigma_v0_kpa: Initial effective overburden pressure (kPa).
        delta_sigma_kpa: Increase in vertical effective stress at mid-layer (kPa).
        cr: Recompression index (defaults to Cc / 5 if None).
        sigma_p_kpa: Preconsolidation pressure in kPa (defaults to sigma_v0 for normally consolidated).

    Returns:
        Dict with settlement Sc (m and mm) and soil state.
    """
    if cr is None:
        cr = cc / 5.0
    if sigma_p_kpa is None or sigma_p_kpa <= sigma_v0_kpa:
        sigma_p_kpa = sigma_v0_kpa  # Normally Consolidated (NC)

    sigma_final_kpa = sigma_v0_kpa + delta_sigma_kpa

    if sigma_final_kpa <= sigma_p_kpa:
        # Overconsolidated throughout loading
        sc_m = (cr * h_m / (1.0 + e0)) * math.log10(sigma_final_kpa / sigma_v0_kpa)
        state = "overconsolidated_case1"
    elif sigma_v0_kpa < sigma_p_kpa < sigma_final_kpa:
        # Transition from OC to NC
        sc_m = (cr * h_m / (1.0 + e0)) * math.log10(sigma_p_kpa / sigma_v0_kpa) + (
            cc * h_m / (1.0 + e0)
        ) * math.log10(sigma_final_kpa / sigma_p_kpa)
        state = "overconsolidated_case2_transition"
    else:
        # Normally Consolidated (NC)
        sc_m = (cc * h_m / (1.0 + e0)) * math.log10(sigma_final_kpa / sigma_v0_kpa)
        state = "normally_consolidated"

    return {
        "settlement_m": sc_m,
        "settlement_mm": sc_m * 1000.0,
        "sigma_v0_kpa": sigma_v0_kpa,
        "sigma_final_kpa": sigma_final_kpa,
        "consolidation_state": state,
    }


def rankine_active_earth_pressure(
    wall_height_m: float,
    gamma_kn_m3: float,
    phi_deg: float,
    cohesion_kpa: float = 0.0,
    surcharge_kpa: float = 0.0,
    water_table_depth_m: float | None = None,
    gamma_sat_kn_m3: float | None = None,
    gamma_water_kn_m3: float = 9.81,
) -> dict[str, float]:
    """Rankine Active Earth Pressure on vertical retaining wall.

    Args:
        wall_height_m: Total wall height H in meters.
        gamma_kn_m3: Moist/dry unit weight above water table (kN/m^3).
        phi_deg: Soil friction angle in degrees.
        cohesion_kpa: Soil effective cohesion c' in kPa.
        surcharge_kpa: Uniform surface surcharge q in kPa.
        water_table_depth_m: Depth from crest to water table (None if below wall base).
        gamma_sat_kn_m3: Saturated soil unit weight below water table.
        gamma_water_kn_m3: Unit weight of water (9.81 kN/m^3).

    Returns:
        Dict with Ka, base lateral pressures, and total active thrust Pa (kN/m).
    """
    phi_rad = math.radians(phi_deg)
    # Ka = tan^2(45 - phi/2) = (1 - sin(phi)) / (1 + sin(phi))
    ka = math.tan(math.radians(45.0 - phi_deg / 2.0)) ** 2

    # Tension crack depth for cohesive soils: zc = 2*c / (gamma * sqrt(Ka))
    tension_crack_m = 0.0
    if cohesion_kpa > 0 and gamma_kn_m3 > 0:
        tension_crack_m = (2.0 * cohesion_kpa) / (gamma_kn_m3 * math.sqrt(ka))

    # Numerical integration of lateral pressure profile along wall height
    steps = 200
    dz = wall_height_m / float(steps)
    total_thrust_kn_m = 0.0
    base_pressure_kpa = 0.0

    wt_depth = water_table_depth_m if water_table_depth_m is not None else wall_height_m + 1.0
    sat_gamma = gamma_sat_kn_m3 if gamma_sat_kn_m3 is not None else gamma_kn_m3

    for i in range(steps + 1):
        z = i * dz
        # Effective vertical stress sigma'_v
        if z <= wt_depth:
            sigma_v_eff = gamma_kn_m3 * z + surcharge_kpa
            u = 0.0
        else:
            gamma_prime = sat_gamma - gamma_water_kn_m3
            sigma_v_eff = gamma_kn_m3 * wt_depth + gamma_prime * (z - wt_depth) + surcharge_kpa
            u = gamma_water_kn_m3 * (z - wt_depth)

        # Active lateral effective stress
        sigma_a_eff = ka * sigma_v_eff - 2.0 * cohesion_kpa * math.sqrt(ka)
        sigma_a_eff = max(0.0, sigma_a_eff)

        # Total lateral pressure = effective soil pressure + hydrostatic water pressure
        sigma_a_total = sigma_a_eff + u
        if i == steps:
            base_pressure_kpa = sigma_a_total

        # Trapezoidal rule for thrust
        weight = 0.5 if (i == 0 or i == steps) else 1.0
        total_thrust_kn_m += sigma_a_total * dz * weight

    return {
        "ka": ka,
        "tension_crack_m": tension_crack_m,
        "base_pressure_kpa": base_pressure_kpa,
        "total_active_thrust_kn_m": total_thrust_kn_m,
    }
