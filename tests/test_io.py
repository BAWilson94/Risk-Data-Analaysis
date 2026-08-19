from __future__ import annotations

import unittest
from pathlib import Path

from risk_eda.analytics import add_derived_fields, data_quality_checks
from risk_eda.io import detect_header_candidates, normalise_risk_data, read_risk_sheet
from risk_eda.schema import REQUIRED_FIELDS, suggest_mapping


SAMPLE = Path(__file__).resolve().parents[1] / "sample_data" / "major_infrastructure_risk_register.xlsx"


class RiskRegisterIOTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.file_bytes = SAMPLE.read_bytes()
        cls.raw = read_risk_sheet(cls.file_bytes, "Risk Register", 3)
        cls.mapping = suggest_mapping(list(cls.raw.columns))
        cls.frame = add_derived_fields(normalise_risk_data(cls.raw, cls.mapping), basis="Residual")

    def test_header_detection_finds_template_row(self) -> None:
        candidates = detect_header_candidates(self.file_bytes, "Risk Register")
        self.assertEqual(candidates[0]["row"], 3)

    def test_required_schema_is_detected(self) -> None:
        missing = [field for field in REQUIRED_FIELDS if not self.mapping.get(field)]
        self.assertEqual(missing, [])

    def test_sample_has_requested_modelling_coverage(self) -> None:
        self.assertEqual(len(self.frame), 50)
        self.assertEqual(set(self.frame["class_group"]), {"Inherent uncertainty", "Contingent event"})
        self.assertTrue({"Always", "Bernoulli", "Poisson"}.issubset(set(self.frame["occurrence_model"])))
        self.assertGreater(self.frame["project_phase"].nunique(), 5)
        self.assertGreater(self.frame["rbs_level_1"].nunique(), 6)

    def test_sample_has_no_critical_quality_exceptions(self) -> None:
        summary, _ = data_quality_checks(self.frame, as_of="2026-08-19")
        critical_rows = summary.loc[summary["severity"].eq("Critical"), "rows"].sum()
        self.assertEqual(int(critical_rows), 0)


if __name__ == "__main__":
    unittest.main()
