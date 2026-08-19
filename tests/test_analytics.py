from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np

from risk_eda.analytics import (
    add_derived_fields,
    bayesian_word_analysis,
    calibration_table,
    concentration_metrics,
    nlp_category_suggestions,
    phase_leakage,
    risk_hierarchy,
    screening_table,
)
from risk_eda.io import normalise_risk_data, read_risk_sheet
from risk_eda.schema import suggest_mapping


SAMPLE = Path(__file__).resolve().parents[1] / "sample_data" / "major_infrastructure_risk_register.xlsx"


class RiskAnalyticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        raw = read_risk_sheet(SAMPLE.read_bytes(), "Risk Register", 3)
        cls.frame = add_derived_fields(normalise_risk_data(raw, suggest_mapping(list(raw.columns))), basis="Residual")

    def test_expected_costs_are_finite_and_signed(self) -> None:
        self.assertTrue(np.isfinite(self.frame["expected_cost"]).all())
        self.assertTrue((self.frame.loc[self.frame["direction"].eq("Opportunity"), "expected_cost"] < 0).all())

    def test_calibration_uses_settled_contingent_events(self) -> None:
        table, meta = calibration_table(self.frame)
        self.assertGreater(meta["sample"], 4)
        self.assertTrue(0 <= meta["brier"] <= 1)
        self.assertTrue(table["observed_rate"].between(0, 1).all())

    def test_bayesian_words_are_bounded_when_available(self) -> None:
        words, meta = bayesian_word_analysis(self.frame, min_occurrences=2, prior_strength=6)
        self.assertGreater(meta["sample"], 4)
        if len(words):
            self.assertTrue(words["posterior_mean"].between(0, 1).all())
            self.assertTrue((words["credible_low"] <= words["posterior_mean"]).all())
            self.assertTrue((words["posterior_mean"] <= words["credible_high"]).all())

    def test_rbs_and_nlp_outputs_are_auditable(self) -> None:
        hierarchy = risk_hierarchy(self.frame)
        self.assertEqual(int((hierarchy["depth"] == 4).sum()), 50)
        suggestions, meta, terms = nlp_category_suggestions(self.frame)
        self.assertEqual(len(suggestions), 50)
        self.assertTrue(0 <= meta["accuracy"] <= 1)
        self.assertGreater(len(terms), 20)

    def test_leakage_concentration_and_screening(self) -> None:
        summary, details = phase_leakage(self.frame, threshold_days=30)
        self.assertGreater(len(summary), 5)
        self.assertGreater(len(details), 0)
        concentration, meta = concentration_metrics(self.frame)
        self.assertAlmostEqual(float(concentration["share"].sum()), 1.0, places=6)
        self.assertTrue(0 <= meta["hhi"] <= 1)
        screen = screening_table(self.frame)
        self.assertEqual(int(screen["material_top_20"].sum()), min(20, len(screen)))


if __name__ == "__main__":
    unittest.main()
