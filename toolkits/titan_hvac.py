# Copyright 2026 Gold Diamond Studios / PLE Titan Team
"""HVAC & Thermal Engineering Toolkit for Data Centers, Facilities, and MEP."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass
class AirProperties:
    density_kg_m3: float = 1.204  # standard sea level 20°C
    cp_kj_kg_k: float = 1.006     # specific heat at constant pressure
    standard_temp_c: float = 20.0


def required_airflow_si(heat_load_kw: float, delta_t_c: float, air: AirProperties | None = None) -> float:
    """Calculates required airflow volume in m^3/s for a given heat dissipation load and temperature differential.
    
    Q = rho * V_dot * Cp * delta_T
    V_dot = Q / (rho * Cp * delta_T)
    """
    if delta_t_c <= 0:
        raise ValueError("delta_t_c must be strictly positive")
    air = air or AirProperties()
    # heat_load_kw = rho (kg/m3) * V_dot (m3/s) * Cp (kJ/kg.K) * delta_T (K)
    return heat_load_kw / (air.density_kg_m3 * air.cp_kj_kg_k * delta_t_c)


def required_airflow_cfm(heat_load_kw: float, delta_t_f: float) -> float:
    """Calculates required airflow in CFM (Cubic Feet per Minute) given heat load in kW and delta_T in °F.
    
    Rule of thumb: 1 kW = 3412.142 BTU/hr.
    Q (BTU/hr) = 1.08 * CFM * delta_T (°F)
    CFM = (kW * 3412.142) / (1.08 * delta_T)
    """
    if delta_t_f <= 0:
        raise ValueError("delta_t_f must be strictly positive")
    q_btu = heat_load_kw * 3412.142
    return q_btu / (1.08 * delta_t_f)


def chilled_water_flow_gpm(cooling_load_tons: float, delta_t_f: float = 10.0) -> float:
    """Calculates required chilled water flow in GPM (Gallons Per Minute).
    
    1 Ton of Refrigeration (TR) = 12,000 BTU/hr.
    Q = 500 * GPM * delta_T_f
    GPM = (TR * 12,000) / (500 * delta_T_f) = 24 * TR / delta_T_f
    """
    if delta_t_f <= 0:
        raise ValueError("delta_t_f must be strictly positive")
    return (cooling_load_tons * 12000.0) / (500.0 * delta_t_f)


def chilled_water_flow_si(cooling_load_kw: float, delta_t_c: float = 5.5, rho_water: float = 1000.0, cp_water: float = 4.184) -> float:
    """Calculates chilled water volumetric flow rate in m^3/s (or L/s when multiplied by 1000).
    
    Q (kW) = rho (kg/m3) * V_dot (m3/s) * Cp (kJ/kg.K) * delta_T (K)
    V_dot = Q / (rho * Cp * delta_T)
    """
    if delta_t_c <= 0:
        raise ValueError("delta_t_c must be strictly positive")
    return cooling_load_kw / (rho_water * cp_water * delta_t_c)


def compute_pue(total_facility_power_kw: float, it_equipment_power_kw: float) -> float:
    """Calculates Power Usage Effectiveness (PUE).
    
    PUE = Total Facility Power / IT Equipment Power
    Ideal PUE = 1.0. Typically 1.1 - 1.5 in modern hyperscale data centers.
    """
    if it_equipment_power_kw <= 0:
        raise ValueError("it_equipment_power_kw must be strictly positive")
    if total_facility_power_kw < it_equipment_power_kw:
        raise ValueError("total_facility_power_kw cannot be less than IT equipment power")
    return total_facility_power_kw / it_equipment_power_kw


def duct_friction_loss_darcy(
    flow_rate_m3_s: float,
    hydraulic_diam_m: float,
    length_m: float,
    roughness_mm: float = 0.09, # galvanized steel
    air: AirProperties | None = None
) -> dict[str, float]:
    """Calculates pressure drop (Pa) and velocity (m/s) in a duct using the Darcy-Weisbach equation."""
    air = air or AirProperties()
    area = math.pi * (hydraulic_diam_m / 2.0) ** 2
    velocity = flow_rate_m3_s / area
    
    # Reynolds number Re = rho * v * D / mu (mu ~ 1.81e-5 Pa.s at 20°C)
    mu = 1.81e-5
    reynolds = (air.density_kg_m3 * velocity * hydraulic_diam_m) / mu
    
    if reynolds < 2300:
        friction_factor = 64.0 / max(1.0, reynolds)
    else:
        # Swamee-Jain approximation for Colebrook-White
        rel_roughness = (roughness_mm / 1000.0) / hydraulic_diam_m
        term = (rel_roughness / 3.7) + (5.74 / (reynolds ** 0.9))
        friction_factor = 0.25 / (math.log10(term) ** 2)
        
    delta_p = friction_factor * (length_m / hydraulic_diam_m) * (0.5 * air.density_kg_m3 * (velocity ** 2))
    
    return {
        "velocity_m_s": velocity,
        "reynolds": reynolds,
        "friction_factor": friction_factor,
        "pressure_drop_pa": delta_p,
    }
