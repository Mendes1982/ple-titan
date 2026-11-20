# Copyright 2026 Gold Diamond Studios / PLE Titan Team
"""Electrical Engineering Toolkit: AC Voltage Drop & Cable Ampacity Derivations."""

from __future__ import annotations

import math


def ac_voltage_drop(
    current_a: float,
    length_m: float,
    nominal_voltage_v: float,
    r_ohm_per_km: float,
    x_ohm_per_km: float = 0.08,  # typical AC reactance for conductors in conduit
    power_factor: float = 0.85,
    is_three_phase: bool = True,
) -> dict[str, float]:
    """Calculates AC Voltage Drop (single-phase or 3-phase balanced).

    Args:
        current_a: Design load current in Amperes.
        length_m: One-way circuit run length in meters.
        nominal_voltage_v: Line-to-line nominal voltage (V).
        r_ohm_per_km: AC conductor resistance (ohms/km at operating temp).
        x_ohm_per_km: AC inductive reactance (ohms/km).
        power_factor: Load displacement power factor cos(theta).
        is_three_phase: True for 3-phase 3W/4W, False for single-phase 2W.

    Returns:
        Dict with voltage drop in Volts, percentage drop, and standard compliance check.
    """
    length_km = length_m / 1000.0
    sin_theta = math.sqrt(max(0.0, 1.0 - (power_factor**2)))

    # Effective impedance component Z_eff = R*cos(theta) + X*sin(theta)
    z_eff_ohm = (r_ohm_per_km * power_factor + x_ohm_per_km * sin_theta) * length_km

    # Phase factor: sqrt(3) for 3-phase, 2 for single-phase (out and return)
    phase_factor = math.sqrt(3.0) if is_three_phase else 2.0

    v_drop_v = phase_factor * current_a * z_eff_ohm
    percent_drop = (v_drop_v / nominal_voltage_v) * 100.0 if nominal_voltage_v > 0 else 0.0

    return {
        "v_drop_v": v_drop_v,
        "percent_drop": percent_drop,
        "nominal_voltage_v": nominal_voltage_v,
        "is_three_phase": is_three_phase,
        "meets_nec_branch_limit_3pct": percent_drop <= 3.0,
        "meets_nec_total_limit_5pct": percent_drop <= 5.0,
    }


def cable_ampacity_derated(
    table_ampacity_a: float,
    ambient_temp_c: float = 30.0,
    num_current_carrying_conductors: int = 3,
    terminal_rating_c: float = 75.0,
    insulation_rating_c: float = 90.0,
    continuous_load_a: float = 0.0,
    non_continuous_load_a: float = 0.0,
) -> dict[str, Any]:
    """Calculates derated ampacity and continuous load sizing compliance.

    Based on NEC 310.15/310.16 & IEEE ampacity correction factors.
    """
    # 1. Temperature correction factor (for 90C rated conductors based on 30C ambient)
    # Factor = sqrt((T_cond - T_amb) / (T_cond - 30))
    if ambient_temp_c >= insulation_rating_c:
        temp_factor = 0.0
    else:
        temp_factor = math.sqrt((insulation_rating_c - ambient_temp_c) / (insulation_rating_c - 30.0))
    temp_factor = round(temp_factor, 2)

    # 2. Bundling adjustment factor for more than 3 current-carrying conductors
    if num_current_carrying_conductors <= 3:
        bundling_factor = 1.0
    elif 4 <= num_current_carrying_conductors <= 6:
        bundling_factor = 0.80
    elif 7 <= num_current_carrying_conductors <= 9:
        bundling_factor = 0.70
    elif 10 <= num_current_carrying_conductors <= 20:
        bundling_factor = 0.50
    elif 21 <= num_current_carrying_conductors <= 30:
        bundling_factor = 0.45
    else:
        bundling_factor = 0.35

    # Derated conductor ampacity
    derated_ampacity_a = table_ampacity_a * temp_factor * bundling_factor

    # Terminal rating limitation: the allowable ampacity cannot exceed the conductor's
    # table rating at the equipment terminal temperature rating (typically 75C).
    # If table_ampacity was given at 90C, scale approximate 75C column (~0.88 of 90C)
    terminal_ampacity_limit = (
        table_ampacity_a if terminal_rating_c >= insulation_rating_c else table_ampacity_a * 0.88
    )

    allowable_ampacity_a = min(derated_ampacity_a, terminal_ampacity_limit)

    # Minimum required ampacity for loads: 125% continuous + 100% non-continuous
    min_required_ampacity = (1.25 * continuous_load_a) + non_continuous_load_a
    is_adequate = allowable_ampacity_a >= min_required_ampacity if min_required_ampacity > 0 else True

    return {
        "table_ampacity_a": table_ampacity_a,
        "temp_correction_factor": temp_factor,
        "bundling_adjustment_factor": bundling_factor,
        "allowable_ampacity_a": allowable_ampacity_a,
        "min_required_ampacity_a": min_required_ampacity,
        "is_adequate": is_adequate,
        "terminal_rating_c": terminal_rating_c,
    }
