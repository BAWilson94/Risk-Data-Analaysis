from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np

from risk_eda.analytics import add_derived_fields
from risk_eda.io import normalise_risk_data, read_risk_sheet
from risk_eda.schema import suggest_mapping
from risk_eda.simulation import run_simulation, sample_pert


SAMPLE = Path(__file__).resolve().parents[1] / "sample_data" / "major_infrastructure_risk_register.xlsx"


class MonteCarloTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        raw = read_risk_sheet(SAMPLE.read_bytes(), "Risk Register", 3)
        frame = normalise_risk_data(raw, suggest_mapping(list(raw.columns)))
        cls.frame = add_derived_fields(frame, basis="Residual")

    def test_pert_respects_bounds_and_mode_weight(self) -> None:
        rng = np.random.default_rng(11)
        values = sample_pert(rng, 10, 30, 90, 20_000)
        self.assertGreaterEqual(float(values.min()), 10)
        self.assertLessEqual(float(values.max()), 90)
        self.assertAlmostEqual(float(values.mean()), (10 + 4 * 30 + 90) / 6, delta=1.0)

    def test_simulation_is_reproducible_and_time_phased(self) -> None:
        first = run_simulation(self.frame, iterations=1_000, seed=123, model_scope="All open risks")
        second = run_simulation(self.frame, iterations=1_000, seed=123, model_scope="All open risks")
        np.testing.assert_allclose(first.total_cost, second.total_cost)
        self.assertEqual(len(first.modelled_risk_ids), int(self.frame["is_open"].sum()))
        self.assertAlmostEqual(float(first.monthly_summary["mean"].sum()), float(first.total_cost.mean()), delta=1e-6)
        self.assertGreaterEqual(len(first.phase_summary), 5)

    def test_poisson_frequency_and_material_screen(self) -> None:
        result = run_simulation(self.frame, iterations=2_000, seed=9, model_scope="Material top 20")
        self.assertEqual(len(result.modelled_risk_ids), 20)
        poisson = result.risk_summary.loc[result.risk_summary["occurrence_model"].eq("Poisson")]
        self.assertGreater(len(poisson), 0)
        self.assertTrue((poisson["mean_event_count"] >= poisson["probability_at_least_one"]).all())

    def test_inherent_scenario_exceeds_residual_scenario(self) -> None:
        raw = read_risk_sheet(SAMPLE.read_bytes(), "Risk Register", 3)
        normalised = normalise_risk_data(raw, suggest_mapping(list(raw.columns)))
        inherent = add_derived_fields(normalised, basis="Inherent")
        inherent_result = run_simulation(inherent, iterations=1_500, seed=77, model_scope="All open risks")
        residual_result = run_simulation(self.frame, iterations=1_500, seed=77, model_scope="All open risks")
        self.assertGreater(float(inherent_result.total_cost.mean()), float(residual_result.total_cost.mean()))


if __name__ == "__main__":
    unittest.main()
