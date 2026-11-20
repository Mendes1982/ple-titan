# Copyright 2026 Gold Diamond Studios / PLE Titan Team
"""Structural Engineering Toolkit: AISC 360-16 Beam & Column Verifications."""

from __future__ import annotations

import csv
import math
import os
import pathlib
from dataclasses import dataclass
from typing import Any

HERE = pathlib.Path(__file__).resolve().parent
AISC_CSV_PATH = HERE / "aisc_shapes.csv"


@dataclass
class WShape:
    shape: str
    weight_lb_ft: float
    depth_in: float
    area_in2: float
    ix_in4: float
    zx_in3: float
    sx_in3: float
    rx_in: float
    iy_in4: float
    zy_in3: float
    sy_in3: float
    ry_in: float
    j_in4: float

    # SI Properties
    @property
    def depth_mm(self) -> float:
        return self.depth_in * 25.4

    @property
    def area_mm2(self) -> float:
        return self.area_in2 * 645.16

    @property
    def ix_mm4(self) -> float:
        return self.ix_in4 * 416231.42555

    @property
    def zx_mm3(self) -> float:
        return self.zx_in3 * 16387.064

    @property
    def sx_mm3(self) -> float:
        return self.sx_in3 * 16387.064

    @property
    def rx_mm(self) -> float:
        return self.rx_in * 25.4

    @property
    def iy_mm4(self) -> float:
        return self.iy_in4 * 416231.42555

    @property
    def ry_mm(self) -> float:
        return self.ry_in * 25.4


def load_aisc_shapes(csv_path: pathlib.Path | str | None = None) -> dict[str, WShape]:
    """Loads AISC standard W-Shapes from CSV."""
    path = pathlib.Path(csv_path or AISC_CSV_PATH)
    shapes = {}
    if not path.exists():
        return shapes

    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            s_name = row["Shape"].strip().upper()
            shapes[s_name] = WShape(
                shape=s_name,
                weight_lb_ft=float(row["Weight_lb_ft"]),
                depth_in=float(row["Depth_in"]),
                area_in2=float(row["Area_in2"]),
                ix_in4=float(row["Ix_in4"]),
                zx_in3=float(row["Zx_in3"]),
                sx_in3=float(row["Sx_in3"]),
                rx_in=float(row["rx_in"]),
                iy_in4=float(row["Iy_in4"]),
                zy_in3=float(row["Zy_in3"]),
                sy_in3=float(row["Sy_in3"]),
                ry_in=float(row["ry_in"]),
                j_in4=float(row["J_in4"]),
            )
    return shapes


def beam_simply_supported_udl(
    length_m: float,
    udl_kn_m: float,
    e_gpa: float = 200.0,
    ix_mm4: float = 1.0e7,
    sx_mm3: float = 1.0e5,
) -> dict[str, float]:
    """Simply supported beam under uniformly distributed load.

    Args:
        length_m: Span length in meters.
        udl_kn_m: Uniform distributed load in kN/m (N/mm).
        e_gpa: Modulus of elasticity in GPa (steel is typically 200 GPa).
        ix_mm4: Second moment of area (Ix) in mm^4.
        sx_mm3: Elastic section modulus (Sx) in mm^3.

    Returns:
        Dictionary with max moment (kN*m), max shear (kN), bending stress (MPa), and deflection (mm).
    """
    # Max Moment: M = w * L^2 / 8 (kN*m)
    m_max_kn_m = (udl_kn_m * (length_m**2)) / 8.0
    m_max_n_mm = m_max_kn_m * 1.0e6

    # Max Shear: V = w * L / 2 (kN)
    v_max_kn = (udl_kn_m * length_m) / 2.0

    # Max elastic bending stress: sigma = M / S (MPa)
    sigma_max_mpa = m_max_n_mm / sx_mm3 if sx_mm3 > 0 else 0.0

    # Max Deflection: delta = 5 * w * L^4 / (384 * E * I)
    # L in mm = length_m * 1000
    # w in N/mm = udl_kn_m
    # E in MPa = e_gpa * 1000
    l_mm = length_m * 1000.0
    w_n_mm = udl_kn_m
    e_mpa = e_gpa * 1000.0

    delta_max_mm = (5.0 * w_n_mm * (l_mm**4)) / (384.0 * e_mpa * ix_mm4) if (e_mpa * ix_mm4) > 0 else 0.0

    return {
        "m_max_kn_m": m_max_kn_m,
        "v_max_kn": v_max_kn,
        "sigma_max_mpa": sigma_max_mpa,
        "delta_max_mm": delta_max_mm,
        "span_to_deflection_ratio": l_mm / delta_max_mm if delta_max_mm > 0 else float("inf"),
    }


def aisc_e3_column_buckling(
    kl_m: float,
    r_mm: float,
    area_mm2: float,
    fy_mpa: float = 345.0,  # ASTM A992 = 50 ksi = 345 MPa
    e_mpa: float = 200000.0,
) -> dict[str, float]:
    """Nominal compressive strength by AISC 360-16 Chapter E3.

    Args:
        kl_m: Effective length KL in meters.
        r_mm: Radius of gyration (rx or ry) in mm.
        area_mm2: Gross cross-sectional area Ag in mm^2.
        fy_mpa: Specified minimum yield stress (ASTM A992 = 345 MPa).
        e_mpa: Modulus of elasticity (200,000 MPa).

    Returns:
        Dict with slenderness (KL/r), elastic buckling Fe (MPa), critical stress Fcr (MPa),
        nominal capacity Pn (kN), and LRFD design capacity phi_Pn (kN, phi=0.90).
    """
    kl_mm = kl_m * 1000.0
    slenderness = kl_mm / r_mm if r_mm > 0 else 0.0

    # Elastic buckling stress Fe = pi^2 * E / (KL/r)^2
    fe_mpa = (math.pi**2 * e_mpa) / (slenderness**2) if slenderness > 0 else float("inf")

    # Limiting slenderness 4.71 * sqrt(E / Fy)
    limit_slenderness = 4.71 * math.sqrt(e_mpa / fy_mpa)

    if slenderness <= limit_slenderness:
        # Inelastic buckling: Fcr = [0.658^(Fy / Fe)] * Fy
        fcr_mpa = (0.658 ** (fy_mpa / fe_mpa)) * fy_mpa
    else:
        # Elastic buckling: Fcr = 0.877 * Fe
        fcr_mpa = 0.877 * fe_mpa

    # Nominal compressive strength Pn = Fcr * Ag (converted to kN)
    pn_kn = (fcr_mpa * area_mm2) / 1000.0
    phi_pn_kn = 0.90 * pn_kn  # LRFD design strength (phi_c = 0.90)

    # Euler load Pe = pi^2 * E * I / (KL)^2
    pe_kn = (fe_mpa * area_mm2) / 1000.0

    return {
        "slenderness": slenderness,
        "fe_mpa": fe_mpa,
        "fcr_mpa": fcr_mpa,
        "pn_kn": pn_kn,
        "phi_pn_kn": phi_pn_kn,
        "pe_kn": pe_kn,
        "governing_failure": "inelastic_buckling" if slenderness <= limit_slenderness else "elastic_buckling",
    }
