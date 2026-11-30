# Copyright 2026 Gold Diamond Studios / PLE Titan Team
"""Comprehensive unit test suite for PLE-Titan toolkits and evaluator."""

import math
import os
import sys
import unittest

# Add template to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from toolkits.titan_structural import load_aisc_shapes, beam_simply_supported_udl, aisc_e3_column_buckling
from toolkits.titan_mep import Point3D, BoundingBox3D, Orthogonal3DRouter
from toolkits.titan_geotech import primary_consolidation_settlement, rankine_active_earth_pressure
from toolkits.titan_electrical import ac_voltage_drop, cable_ampacity_derated
from toolkits.titan_hvac import required_airflow_si, required_airflow_cfm, chilled_water_flow_gpm, compute_pue
from toolkits.titan_bim import PureIfcBuilder, validate_ifc_syntax
from titan_evaluator import TitanEvaluator, EvaluationMode, CriterionResult
from titan_guard import RepeatToolGuard, DeliverablesGuard


class TestTitanToolkits(unittest.TestCase):

    def test_structural_aisc_shapes_loading(self):
        shapes = load_aisc_shapes()
        self.assertIn("W24X68", shapes)
        w24 = shapes["W24X68"]
        self.assertAlmostEqual(w24.depth_in, 23.73, places=2)
        self.assertGreater(w24.depth_mm, 600.0)
        self.assertGreater(w24.ix_mm4, 1.0e8)

    def test_structural_beam_and_buckling(self):
        # Simply supported beam: L=6m, w=20kN/m
        res = beam_simply_supported_udl(length_m=6.0, udl_kn_m=20.0, e_gpa=200.0, ix_mm4=1.83e8, sx_mm3=1.54e6)
        # M = w*L^2/8 = 20*36/8 = 90 kN*m
        self.assertAlmostEqual(res["m_max_kn_m"], 90.0, places=2)
        # V = w*L/2 = 60 kN
        self.assertAlmostEqual(res["v_max_kn"], 60.0, places=2)
        self.assertGreater(res["sigma_max_mpa"], 0.0)
        self.assertGreater(res["delta_max_mm"], 0.0)

        # AISC Column Buckling
        col = aisc_e3_column_buckling(kl_m=3.5, r_mm=47.5, area_mm2=12967.0, fy_mpa=345.0)
        self.assertGreater(col["pn_kn"], 1000.0)
        self.assertGreater(col["phi_pn_kn"], 900.0)
        self.assertIn(col["governing_failure"], ["inelastic_buckling", "elastic_buckling"])

    def test_mep_orthogonal_router_clash_detection(self):
        router = Orthogonal3DRouter(grid_step=0.5, pipe_outer_radius=0.1, clearance_margin=0.05)
        # Add an obstacle wall in the middle
        wall = BoundingBox3D(min_x=2.0, min_y=-1.0, min_z=-1.0, max_x=2.2, max_y=1.0, max_z=1.0)
        router.add_obstacle(wall)

        # Test continuous collision checking
        p1 = Point3D(1.0, 0.0, 0.0)
        p2 = Point3D(3.0, 0.0, 0.0)
        self.assertFalse(router.is_segment_clash_free(p1, p2))

        # Test routing around the obstacle
        start = Point3D(0.0, 0.0, 0.0)
        goal = Point3D(4.0, 0.0, 0.0)
        path = router.route(start, goal)
        self.assertIsNotNone(path)
        self.assertGreaterEqual(len(path), 3)

    def test_geotech_consolidation_and_earth_pressure(self):
        # 1D Settlement
        settle = primary_consolidation_settlement(h_m=4.0, e0=0.8, cc=0.25, sigma_v0_kpa=80.0, delta_sigma_kpa=40.0)
        self.assertGreater(settle["settlement_mm"], 50.0)
        self.assertEqual(settle["consolidation_state"], "normally_consolidated")

        # Rankine Active Thrust
        rankine = rankine_active_earth_pressure(wall_height_m=5.0, gamma_kn_m3=18.0, phi_deg=30.0)
        # Ka = (1 - sin(30))/(1 + sin(30)) = 0.5/1.5 = 1/3 = 0.3333
        self.assertAlmostEqual(rankine["ka"], 1.0 / 3.0, places=3)
        self.assertGreater(rankine["total_active_thrust_kn_m"], 50.0)

    def test_electrical_voltage_drop_and_ampacity(self):
        # 3-phase 480V, 100A, 150m, 0.3 ohm/km, pf=0.90
        vd = ac_voltage_drop(current_a=100.0, length_m=150.0, nominal_voltage_v=480.0, r_ohm_per_km=0.30, power_factor=0.90)
        self.assertGreater(vd["v_drop_v"], 0.0)
        self.assertLess(vd["percent_drop"], 5.0)

        # Cable Ampacity Derating
        amp = cable_ampacity_derated(table_ampacity_a=150.0, ambient_temp_c=40.0, num_current_carrying_conductors=4, continuous_load_a=80.0)
        self.assertLess(amp["allowable_ampacity_a"], 150.0)
        self.assertTrue(amp["is_adequate"])

    def test_evaluator_ple_objective_formula(self):
        # Test s = 0.4*p + 0.6*G*O'
        # Perfect run: p=1.0, G=1, O'=1.0 -> s = 1.0
        score_perfect = TitanEvaluator.evaluate_ple_objective(
            soft_constraints_passed=5, total_soft_constraints=5,
            hard_constraints_passed=True, objective_value=10.0,
            naive_baseline=0.0, certified_optimum=10.0
        )
        self.assertEqual(score_perfect, 1.0)

        # Hard constraint failed: G=0 -> max score capped at 0.4*p
        score_hard_fail = TitanEvaluator.evaluate_ple_objective(
            soft_constraints_passed=5, total_soft_constraints=5,
            hard_constraints_passed=False, objective_value=10.0,
            naive_baseline=0.0, certified_optimum=10.0
        )
        self.assertEqual(score_hard_fail, 0.40)

    def test_evaluator_weighted_rubric(self):
        criteria = [
            CriterionResult(name="Structural integrity", weight=0.4, score=1.0, is_hard_constraint=True, passed=True),
            CriterionResult(name="Thermal compliance", weight=0.3, score=0.95, is_hard_constraint=True, passed=True),
            CriterionResult(name="Code cleanliness", weight=0.3, score=0.90, is_hard_constraint=False, passed=True),
        ]
        score, hard_met = TitanEvaluator.evaluate_weighted_rubric(criteria)
        self.assertGreaterEqual(score, 0.95)
        self.assertTrue(hard_met)

    def test_hvac_airflow_and_pue(self):
        # 100 kW heat load, delta_T = 15 K
        v_dot = required_airflow_si(heat_load_kw=100.0, delta_t_c=15.0)
        self.assertGreater(v_dot, 5.0)
        # CFM calculation
        cfm = required_airflow_cfm(heat_load_kw=100.0, delta_t_f=27.0)
        self.assertGreater(cfm, 10000.0)
        # Chilled water flow for 50 TR with 10F delta T
        gpm = chilled_water_flow_gpm(cooling_load_tons=50.0, delta_t_f=10.0)
        self.assertEqual(gpm, 120.0)
        # PUE
        pue = compute_pue(total_facility_power_kw=1250.0, it_equipment_power_kw=1000.0)
        self.assertAlmostEqual(pue, 1.25, places=2)

    def test_bim_ifc_generation_and_validation(self):
        builder = PureIfcBuilder(project_name="DataCenter_Site_Alpha")
        e1 = builder.add_entity("IFCPROJECT", "'0Yv$810010000000000000'", "#2", "'DataCenter_Alpha'", "''", "''", "''", "''", "#3")
        self.assertEqual(e1, 1)
        ifc_str = builder.generate_ifc_content()
        self.assertIn("ISO-10303-21;", ifc_str)
        self.assertIn("IFCPROJECT", ifc_str)
        self.assertIn("END-ISO-10303-21;", ifc_str)

        val = validate_ifc_syntax(ifc_str)
        self.assertTrue(val["is_valid"])
        self.assertEqual(len(val["errors"]), 0)
        self.assertGreaterEqual(val["entity_count"], 1)

    def test_repeat_tool_guard(self):
        guard = RepeatToolGuard(thresholds=(3, 5))
        w1 = guard.record_call("bash", {"command": "ls"})
        self.assertIsNone(w1)
        w2 = guard.record_call("bash", {"command": "ls"})
        self.assertIsNone(w2)
        w3 = guard.record_call("bash", {"command": "ls"})
        self.assertIsNotNone(w3)
        self.assertIn("LOOP HYGIENE GUARD", w3)


if __name__ == "__main__":
    unittest.main()
