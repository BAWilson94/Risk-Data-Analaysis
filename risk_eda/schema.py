from __future__ import annotations

import re


FIELD_LABELS: dict[str, str] = {
    "project_id": "Project ID",
    "project_name": "Project Name",
    "risk_id": "Risk ID",
    "risk_title": "Risk Title",
    "risk_description": "Risk Description",
    "cause": "Cause",
    "risk_event": "Risk Event",
    "consequence": "Consequence",
    "risk_class": "Risk Class",
    "direction": "Direction",
    "status": "Status",
    "occurred": "Occurred",
    "risk_owner": "Risk Owner",
    "date_identified": "Date Identified",
    "last_review_date": "Last Review Date",
    "next_review_date": "Next Review Date",
    "risk_maturity": "Risk Maturity (1-5)",
    "project_phase": "Project Phase",
    "schedule_activity_id": "Schedule Activity ID",
    "rbs_level_1": "RBS Level 1",
    "rbs_level_2": "RBS Level 2",
    "rbs_level_3": "RBS Level 3",
    "treatment_strategy": "Treatment Strategy",
    "treatment_action": "Treatment Action",
    "dependency_risk_ids": "Dependency Risk IDs",
    "occurrence_model": "Occurrence Model",
    "inherent_probability": "Inherent Probability",
    "residual_probability": "Residual Probability",
    "inherent_poisson_rate": "Inherent Poisson Rate / Year",
    "residual_poisson_rate": "Residual Poisson Rate / Year",
    "inherent_cost_min": "Inherent Cost Min",
    "inherent_cost_ml": "Inherent Cost Most Likely",
    "inherent_cost_max": "Inherent Cost Max",
    "residual_cost_min": "Residual Cost Min",
    "residual_cost_ml": "Residual Cost Most Likely",
    "residual_cost_max": "Residual Cost Max",
    "schedule_days_min": "Schedule Impact Days Min",
    "schedule_days_ml": "Schedule Impact Days Most Likely",
    "schedule_days_max": "Schedule Impact Days Max",
    "start_date_min": "Start Date Min",
    "start_date_ml": "Start Date Most Likely",
    "start_date_max": "Start Date Max",
    "end_date_min": "End Date Min",
    "end_date_ml": "End Date Most Likely",
    "end_date_max": "End Date Max",
    "contingency_allocation": "Contingency Allocation",
    "actual_cost_impact": "Actual Cost Impact",
    "contingency_drawn": "Contingency Drawn",
    "actual_start_date": "Actual Start Date",
    "actual_end_date": "Actual End Date",
    "base_estimate_link": "Base Estimate Link",
    "criticality_weight": "Risk Criticality Weight",
    "was_emergent": "Was Emergent",
}

REQUIRED_FIELDS = {
    "risk_id",
    "risk_title",
    "risk_description",
    "risk_class",
    "direction",
    "status",
    "project_phase",
    "rbs_level_1",
    "rbs_level_2",
    "rbs_level_3",
    "occurrence_model",
    "residual_cost_min",
    "residual_cost_ml",
    "residual_cost_max",
    "start_date_min",
    "start_date_ml",
    "start_date_max",
    "end_date_min",
    "end_date_ml",
    "end_date_max",
    "contingency_allocation",
}

TEXT_FIELDS = {
    "project_id",
    "project_name",
    "risk_id",
    "risk_title",
    "risk_description",
    "cause",
    "risk_event",
    "consequence",
    "risk_class",
    "direction",
    "status",
    "occurred",
    "risk_owner",
    "project_phase",
    "schedule_activity_id",
    "rbs_level_1",
    "rbs_level_2",
    "rbs_level_3",
    "treatment_strategy",
    "treatment_action",
    "dependency_risk_ids",
    "occurrence_model",
    "base_estimate_link",
    "was_emergent",
}

DATE_FIELDS = {
    "date_identified",
    "last_review_date",
    "next_review_date",
    "start_date_min",
    "start_date_ml",
    "start_date_max",
    "end_date_min",
    "end_date_ml",
    "end_date_max",
    "actual_start_date",
    "actual_end_date",
}

NUMERIC_FIELDS = set(FIELD_LABELS) - TEXT_FIELDS - DATE_FIELDS


ALIASES: dict[str, tuple[str, ...]] = {
    "risk_id": ("risk reference", "reference number", "risk ref"),
    "risk_title": ("title", "risk name"),
    "risk_description": ("description", "risk statement"),
    "risk_owner": ("owner",),
    "project_phase": ("phase", "project stage"),
    "rbs_level_1": ("rbs 1", "risk category", "risk category level 1"),
    "rbs_level_2": ("rbs 2", "risk category level 2"),
    "rbs_level_3": ("rbs 3", "risk category level 3"),
    "residual_probability": ("probability", "likelihood", "post treatment probability"),
    "residual_cost_min": ("cost min", "minimum cost impact", "low cost impact"),
    "residual_cost_ml": ("cost most likely", "most likely cost impact", "mode cost impact"),
    "residual_cost_max": ("cost max", "maximum cost impact", "high cost impact"),
    "actual_cost_impact": ("actual cost", "realised cost impact"),
}


def normalise_header(value: object) -> str:
    text = str(value).strip().lower().replace("&", "and")
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def suggest_mapping(columns: list[object]) -> dict[str, str | None]:
    normalised = {normalise_header(column): str(column) for column in columns}
    result: dict[str, str | None] = {}
    for field, label in FIELD_LABELS.items():
        candidates = (label, *ALIASES.get(field, ()))
        result[field] = next(
            (normalised[normalise_header(candidate)] for candidate in candidates if normalise_header(candidate) in normalised),
            None,
        )
    return result


def header_row_score(values: list[object]) -> float:
    tokens = {normalise_header(value) for value in values if str(value).strip()}
    target = {normalise_header(label) for label in FIELD_LABELS.values()}
    exact = len(tokens & target)
    soft = sum(any(alias in token for alias in ("risk", "cost", "probability", "rbs", "phase")) for token in tokens)
    return exact * 5.0 + soft * 0.5 + min(len(tokens), 30) * 0.02
