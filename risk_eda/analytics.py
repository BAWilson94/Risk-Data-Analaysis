from __future__ import annotations

import math
import re
from collections import Counter

import numpy as np
import pandas as pd
from scipy.stats import beta
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.naive_bayes import ComplementNB


STOP_WORDS = {
    "and", "the", "for", "from", "with", "into", "onto", "this", "that", "then", "than",
    "risk", "project", "cost", "costs", "impact", "impacts", "cause", "causes", "could", "may",
    "result", "results", "leading", "lead", "due", "during", "within", "through", "works", "work",
    "phase", "delivery", "occur", "occurs", "event", "additional", "potential", "schedule",
    "because", "there", "resulting", "increase", "increases", "uncertain", "uncertainty", "remain", "remains", "are", "require", "required",
}


def pert_mean(low: pd.Series, mode: pd.Series, high: pd.Series) -> pd.Series:
    return (low + 4.0 * mode + high) / 6.0


def _window_years(frame: pd.DataFrame) -> pd.Series:
    days = (frame["end_date_max"] - frame["start_date_min"]).dt.days.clip(lower=1)
    return days.fillna(365.25) / 365.25


def add_derived_fields(frame: pd.DataFrame, basis: str = "Residual") -> pd.DataFrame:
    result = frame.copy()
    prefix = "inherent" if basis.lower().startswith("inherent") else "residual"
    result["selected_probability"] = result[f"{prefix}_probability"]
    result["selected_poisson_rate"] = result[f"{prefix}_poisson_rate"]
    result["selected_cost_min"] = result[f"{prefix}_cost_min"]
    result["selected_cost_ml"] = result[f"{prefix}_cost_ml"]
    result["selected_cost_max"] = result[f"{prefix}_cost_max"]
    result["pert_mean_cost"] = pert_mean(result["selected_cost_min"], result["selected_cost_ml"], result["selected_cost_max"])
    result["window_years"] = _window_years(result)

    inherent = result["risk_class"].str.contains("inherent", case=False, na=False)
    poisson = result["occurrence_model"].str.contains("poisson", case=False, na=False)
    result["expected_count"] = np.select(
        [inherent, poisson],
        [1.0, result["selected_poisson_rate"].fillna(0.0) * result["window_years"]],
        default=result["selected_probability"].fillna(0.0),
    )
    result["occurrence_probability"] = np.select(
        [inherent, poisson],
        [1.0, 1.0 - np.exp(-result["selected_poisson_rate"].fillna(0.0) * result["window_years"])],
        default=result["selected_probability"].fillna(0.0),
    )
    result["direction_sign"] = np.where(result["direction"].str.contains("opportun", case=False, na=False), -1.0, 1.0)
    result["expected_cost"] = result["expected_count"] * result["pert_mean_cost"] * result["direction_sign"]
    result["expected_abs_cost"] = result["expected_cost"].abs()
    result["is_settled"] = result["status"].str.contains(r"closed|retired", case=False, regex=True, na=False)
    result["is_open"] = ~result["is_settled"]
    result["known_outcome"] = result["is_settled"] & result["occurred"].isin(["Yes", "No"])
    result["occurred_bool"] = result["occurred"].eq("Yes")
    result["prediction_error"] = result["actual_cost_impact"] - result["expected_cost"]
    result["absolute_error"] = result["prediction_error"].abs()
    result["contingency_remaining"] = (result["contingency_allocation"] - result["contingency_drawn"]).clip(lower=0)
    result["class_group"] = np.where(inherent, "Inherent uncertainty", "Contingent event")
    result.attrs.update(frame.attrs)
    result.attrs["assessment_basis"] = basis
    return result


def executive_metrics(frame: pd.DataFrame, simulation_total: np.ndarray) -> dict[str, float | int]:
    settled = frame.loc[frame["known_outcome"]]
    errors = settled["prediction_error"].dropna()
    remaining = float(frame["contingency_remaining"].sum())
    positive_sim = np.asarray(simulation_total, dtype=float)
    return {
        "risks": int(len(frame)),
        "open_risks": int(frame["is_open"].sum()),
        "settled_risks": int(frame["is_settled"].sum()),
        "contingency_allocation": float(frame["contingency_allocation"].sum()),
        "contingency_drawn": float(frame["contingency_drawn"].sum()),
        "contingency_spent_pct": float(frame["contingency_drawn"].sum() / frame["contingency_allocation"].sum()) if frame["contingency_allocation"].sum() else np.nan,
        "remaining_contingency": remaining,
        "actual_cost": float(frame["actual_cost_impact"].sum()),
        "predicted_mean": float(np.mean(positive_sim)) if len(positive_sim) else np.nan,
        "predicted_p50": float(np.quantile(positive_sim, 0.50)) if len(positive_sim) else np.nan,
        "predicted_p80": float(np.quantile(positive_sim, 0.80)) if len(positive_sim) else np.nan,
        "predicted_p90": float(np.quantile(positive_sim, 0.90)) if len(positive_sim) else np.nan,
        "probability_exhaustion": float(np.mean(positive_sim > remaining)) if len(positive_sim) else np.nan,
        "prediction_sample": int(len(errors)),
        "prediction_bias": float(errors.mean()) if len(errors) else np.nan,
        "prediction_mae": float(errors.abs().mean()) if len(errors) else np.nan,
        "prediction_rmse": float(np.sqrt(np.mean(np.square(errors)))) if len(errors) else np.nan,
    }


def class_breakdown(frame: pd.DataFrame) -> pd.DataFrame:
    work = frame.copy()
    work["expected_remaining"] = np.where(work["is_open"], work["expected_cost"], 0.0)
    return (
        work.groupby("class_group", as_index=False)
        .agg(
            risks=("risk_id", "size"),
            open_risks=("is_open", "sum"),
            expected_cost=("expected_remaining", "sum"),
            actual_cost=("actual_cost_impact", "sum"),
            contingency=("contingency_allocation", "sum"),
            drawn=("contingency_drawn", "sum"),
        )
        .sort_values("class_group")
    )


def director_readout(frame: pd.DataFrame, metrics: dict[str, float | int], phase_summary: pd.DataFrame) -> list[str]:
    points: list[str] = []
    points.append(
        f"{metrics['contingency_spent_pct']:.0%} of allocated contingency has been drawn; {metrics['remaining_contingency']:,.0f} remains against a simulated P80 exposure of {metrics['predicted_p80']:,.0f}."
    )
    points.append(
        f"The model estimates a {metrics['probability_exhaustion']:.0%} chance that remaining risk spend exceeds remaining contingency under the selected scope and assumptions."
    )
    if len(phase_summary):
        row = phase_summary.sort_values("mean", ascending=False).iloc[0]
        points.append(
            f"{row['project_phase']} carries the largest mean remaining exposure ({row['mean']:,.0f}; P80 {row['p80']:,.0f})."
        )
    category = (
        frame.loc[frame["is_open"]]
        .groupby("rbs_level_1", as_index=False)["expected_abs_cost"].sum()
        .sort_values("expected_abs_cost", ascending=False)
    )
    if len(category):
        row = category.iloc[0]
        points.append(f"{row['rbs_level_1']} is the largest open risk category by probability-weighted exposure ({row['expected_abs_cost']:,.0f}).")
    if int(metrics["prediction_sample"]):
        direction = "under-predict" if float(metrics["prediction_bias"]) > 0 else "over-predict"
        calibration_note = ""
        contingent = frame.loc[frame["known_outcome"] & ~frame["risk_class"].str.contains("inherent", case=False, na=False)]
        if len(contingent):
            outcomes = contingent["occurred_bool"].astype(float)
            brier = float(np.mean(np.square(contingent["occurrence_probability"] - outcomes)))
            base_brier = float(np.mean(np.square(outcomes.mean() - outcomes)))
            calibration_note = f"; occurrence Brier is {brier:.3f} versus a {base_brier:.3f} base-rate benchmark"
        points.append(
            f"Settled risks show a mean absolute forecast error of {metrics['prediction_mae']:,.0f} across {int(metrics['prediction_sample'])} outcomes and, on average, {direction} realised impact{calibration_note}."
        )
    return points[:5]


def risk_hierarchy(frame: pd.DataFrame) -> pd.DataFrame:
    work = frame.copy()
    work["size_value"] = np.maximum(work["expected_abs_cost"], 1.0)
    work["variance"] = work["actual_cost_impact"] - work["expected_cost"]
    records: list[dict[str, object]] = []
    root_value = float(work["size_value"].sum())
    records.append({"id": "PROJECT", "parent": "", "label": "Project", "value": root_value, "expected": float(work["expected_cost"].sum()), "actual": float(work["actual_cost_impact"].sum()), "variance": float(work["variance"].sum()), "depth": 0})
    for depth, field in enumerate(["rbs_level_1", "rbs_level_2", "rbs_level_3"], start=1):
        group_fields = ["rbs_level_1", "rbs_level_2", "rbs_level_3"][:depth]
        for keys, group in work.groupby(group_fields, dropna=False):
            keys = (keys,) if not isinstance(keys, tuple) else keys
            node_id = "|".join(str(key) for key in keys)
            parent = "PROJECT" if depth == 1 else "|".join(str(key) for key in keys[:-1])
            records.append({
                "id": node_id,
                "parent": parent,
                "label": str(keys[-1]),
                "value": float(group["size_value"].sum()),
                "expected": float(group["expected_cost"].sum()),
                "actual": float(group["actual_cost_impact"].sum()),
                "variance": float(group["variance"].sum()),
                "depth": depth,
            })
    for _, row in work.iterrows():
        parent = "|".join(str(row[field]) for field in ["rbs_level_1", "rbs_level_2", "rbs_level_3"])
        records.append({
            "id": f"{parent}|{row['risk_id']}",
            "parent": parent,
            "label": f"{row['risk_id']} · {row['risk_title']}",
            "value": float(row["size_value"]),
            "expected": float(row["expected_cost"]),
            "actual": float(row["actual_cost_impact"]),
            "variance": float(row["variance"]),
            "depth": 4,
        })
    return pd.DataFrame(records)


def rbs_performance(frame: pd.DataFrame, depth: int = 2) -> pd.DataFrame:
    fields = ["rbs_level_1", "rbs_level_2", "rbs_level_3"][:depth]
    work = frame.copy()
    work["rbs_group"] = work[fields].astype(str).agg(" › ".join, axis=1)
    result = (
        work.groupby("rbs_group", as_index=False)
        .agg(
            risks=("risk_id", "size"),
            open_risks=("is_open", "sum"),
            expected_cost=("expected_cost", "sum"),
            actual_cost=("actual_cost_impact", "sum"),
            contingency=("contingency_allocation", "sum"),
            drawn=("contingency_drawn", "sum"),
        )
    )
    result["variance"] = result["actual_cost"] - result["expected_cost"]
    result["spent_pct"] = result["drawn"] / result["contingency"].replace(0, np.nan)
    return result.sort_values("expected_cost", ascending=False).reset_index(drop=True)


def phase_actuals(frame: pd.DataFrame) -> pd.DataFrame:
    return (
        frame.groupby("project_phase", as_index=False)
        .agg(
            risks=("risk_id", "size"),
            expected_cost=("expected_cost", "sum"),
            actual_cost=("actual_cost_impact", "sum"),
            contingency=("contingency_allocation", "sum"),
            contingency_drawn=("contingency_drawn", "sum"),
            contingency_remaining=("contingency_remaining", "sum"),
        )
    )


def calibration_table(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float | int]]:
    sample = frame.loc[frame["known_outcome"] & ~frame["risk_class"].str.contains("inherent", case=False, na=False)].copy()
    if sample.empty:
        return pd.DataFrame(), {"sample": 0, "brier": np.nan, "calibration_error": np.nan}
    sample["probability_bin"] = pd.cut(
        sample["occurrence_probability"].clip(0, 1),
        bins=[-0.001, 0.2, 0.4, 0.6, 0.8, 1.001],
        labels=["0–20%", "20–40%", "40–60%", "60–80%", "80–100%"],
    )
    records: list[dict[str, object]] = []
    for name, group in sample.groupby("probability_bin", observed=False):
        if group.empty:
            continue
        successes = int(group["occurred_bool"].sum())
        count = len(group)
        records.append({
            "probability_bin": str(name),
            "risks": count,
            "mean_prediction": float(group["occurrence_probability"].mean()),
            "observed_rate": successes / count,
            "credible_low": float(beta.ppf(0.05, successes + 0.5, count - successes + 0.5)),
            "credible_high": float(beta.ppf(0.95, successes + 0.5, count - successes + 0.5)),
        })
    outcomes = sample["occurred_bool"].astype(float)
    base_rate = float(outcomes.mean())
    brier = float(np.mean(np.square(sample["occurrence_probability"] - outcomes)))
    return pd.DataFrame(records), {
        "sample": int(len(sample)),
        "brier": brier,
        "brier_baseline": float(np.mean(np.square(base_rate - outcomes))),
        "calibration_error": float(abs(sample["occurrence_probability"].mean() - sample["occurred_bool"].mean())),
        "mean_prediction": float(sample["occurrence_probability"].mean()),
        "observed_rate": float(sample["occurred_bool"].mean()),
    }


def prediction_error_by_group(frame: pd.DataFrame, field: str) -> pd.DataFrame:
    sample = frame.loc[frame["known_outcome"] & frame[field].notna()].copy()
    if sample.empty:
        return pd.DataFrame()
    result = (
        sample.groupby(field, as_index=False)
        .agg(
            settled_risks=("risk_id", "size"),
            expected_cost=("expected_cost", "sum"),
            actual_cost=("actual_cost_impact", "sum"),
            mean_error=("prediction_error", "mean"),
            mae=("absolute_error", "mean"),
            occurrence_rate=("occurred_bool", "mean"),
        )
    )
    result["rmse"] = sample.groupby(field)["prediction_error"].apply(lambda values: float(np.sqrt(np.mean(np.square(values))))).to_numpy()
    return result.sort_values("mae", ascending=False).reset_index(drop=True)


def _tokenise(text: object) -> set[str]:
    tokens = re.findall(r"[a-z][a-z'-]{2,}", str(text).lower())
    return {token.strip("'-") for token in tokens if token.strip("'-") not in STOP_WORDS and len(token.strip("'-")) >= 3}


def bayesian_word_analysis(
    frame: pd.DataFrame,
    min_occurrences: int = 3,
    prior_strength: float = 8.0,
    credible_mass: float = 0.90,
) -> tuple[pd.DataFrame, dict[str, float | int]]:
    sample = frame.loc[
        frame["known_outcome"] & ~frame["risk_class"].str.contains("inherent", case=False, na=False),
        ["risk_description", "occurred_bool"],
    ].copy()
    if sample.empty:
        return pd.DataFrame(), {"sample": 0, "base_rate": np.nan, "prior_strength": prior_strength}
    outcomes = sample["occurred_bool"].astype(bool).to_numpy()
    token_sets = [_tokenise(value) for value in sample["risk_description"]]
    counts = Counter(token for tokens in token_sets for token in tokens)
    base_rate = float(outcomes.mean())
    prior_alpha = max(base_rate * prior_strength, 0.01)
    prior_beta = max((1.0 - base_rate) * prior_strength, 0.01)
    tail = (1.0 - credible_mass) / 2.0
    records: list[dict[str, object]] = []
    for token, count in counts.items():
        if count < min_occurrences:
            continue
        selected = np.array([token in tokens for tokens in token_sets], dtype=bool)
        occurred = int(outcomes[selected].sum())
        alpha = prior_alpha + occurred
        beta_value = prior_beta + count - occurred
        records.append({
            "word": token,
            "risks": int(count),
            "occurred": occurred,
            "observed_rate": occurred / count,
            "posterior_mean": alpha / (alpha + beta_value),
            "credible_low": float(beta.ppf(tail, alpha, beta_value)),
            "credible_high": float(beta.ppf(1.0 - tail, alpha, beta_value)),
            "probability_above_base": float(1.0 - beta.cdf(base_rate, alpha, beta_value)),
            "probability_10pp_above": float(1.0 - beta.cdf(min(base_rate + 0.10, 1.0), alpha, beta_value)),
        })
    result = pd.DataFrame(records)
    if len(result):
        result["expected_false_sign"] = 1.0 - result["probability_above_base"]
        result = result.sort_values(["probability_above_base", "risks"], ascending=False).reset_index(drop=True)
    return result, {"sample": int(len(sample)), "base_rate": base_rate, "prior_strength": prior_strength}


def nlp_category_suggestions(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, object], pd.DataFrame]:
    work = frame.loc[frame["risk_description"].notna() & frame["rbs_level_1"].ne("Unspecified")].copy()
    if len(work) < 12 or work["rbs_level_1"].nunique() < 2:
        return pd.DataFrame(), {"sample": int(len(work)), "accuracy": np.nan, "note": "Not enough labelled risks"}, pd.DataFrame()
    counts = work["rbs_level_1"].value_counts()
    eligible_labels = counts[counts >= 2].index
    work = work.loc[work["rbs_level_1"].isin(eligible_labels)].copy()
    min_count = int(work["rbs_level_1"].value_counts().min())
    splits = min(5, min_count)
    if splits < 2:
        return pd.DataFrame(), {"sample": int(len(work)), "accuracy": np.nan, "note": "Insufficient category depth"}, pd.DataFrame()
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=2, max_features=500)
    matrix = vectorizer.fit_transform(work["risk_description"].astype(str))
    labels = work["rbs_level_1"].astype(str).to_numpy()
    model = ComplementNB(alpha=0.6)
    folds = StratifiedKFold(n_splits=splits, shuffle=True, random_state=42)
    probabilities = cross_val_predict(model, matrix, labels, cv=folds, method="predict_proba")
    classes = np.unique(labels)
    predicted_index = probabilities.argmax(axis=1)
    predicted = classes[predicted_index]
    confidence = probabilities.max(axis=1)
    suggestions = work[["risk_id", "risk_title", "rbs_level_1", "risk_description"]].copy()
    suggestions["suggested_rbs_level_1"] = predicted
    suggestions["confidence"] = confidence
    suggestions["agrees_with_register"] = suggestions["suggested_rbs_level_1"].eq(suggestions["rbs_level_1"])

    model.fit(matrix, labels)
    feature_names = np.asarray(vectorizer.get_feature_names_out())
    token_rows: list[dict[str, object]] = []
    for class_index, category in enumerate(model.classes_):
        top = np.argsort(model.feature_log_prob_[class_index])[-8:][::-1]
        for rank, index in enumerate(top, start=1):
            token_rows.append({"category": category, "rank": rank, "indicative_term": feature_names[index]})
    token_table = pd.DataFrame(token_rows)
    return suggestions.sort_values(["agrees_with_register", "confidence"], ascending=[True, False]), {
        "sample": int(len(work)),
        "accuracy": float(np.mean(predicted == labels)),
        "classes": int(len(classes)),
        "folds": splits,
        "note": "Cross-validated within this workbook; not an external validation.",
    }, token_table


def phase_leakage(frame: pd.DataFrame, threshold_days: int = 30) -> tuple[pd.DataFrame, pd.DataFrame]:
    work = frame.copy()
    work["lead_days"] = (work["start_date_min"] - work["date_identified"]).dt.days
    work["identified_late"] = work["lead_days"].lt(threshold_days) | work["was_emergent"].eq("Yes")
    details = work.loc[work["identified_late"], ["risk_id", "risk_title", "project_phase", "date_identified", "start_date_min", "lead_days", "was_emergent", "expected_cost"]].sort_values("lead_days")
    summary = (
        work.groupby("project_phase", as_index=False)
        .agg(risks=("risk_id", "size"), late_or_emergent=("identified_late", "sum"), median_lead_days=("lead_days", "median"))
    )
    summary["late_rate"] = summary["late_or_emergent"] / summary["risks"]
    return summary.sort_values("late_rate", ascending=False), details


def concentration_metrics(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float | int | str]]:
    work = frame.loc[frame["is_open"]].copy()
    if work.empty or work["expected_abs_cost"].sum() <= 0:
        return pd.DataFrame(), {"hhi": np.nan, "top_share": np.nan, "top5_share": np.nan, "classification": "Unavailable"}
    grouped = work.groupby("risk_id", as_index=False).agg(risk_title=("risk_title", "first"), expected_abs_cost=("expected_abs_cost", "sum"))
    grouped["share"] = grouped["expected_abs_cost"] / grouped["expected_abs_cost"].sum()
    grouped = grouped.sort_values("share", ascending=False).reset_index(drop=True)
    grouped["cumulative_share"] = grouped["share"].cumsum()
    hhi = float(np.square(grouped["share"]).sum())
    classification = "Concentrated" if hhi >= 0.18 else ("Moderate" if hhi >= 0.10 else "Diversified")
    return grouped, {
        "hhi": hhi,
        "top_share": float(grouped["share"].iloc[0]),
        "top5_share": float(grouped["share"].head(5).sum()),
        "classification": classification,
    }


def screening_table(frame: pd.DataFrame) -> pd.DataFrame:
    work = frame.loc[frame["is_open"]].copy()
    columns = ["risk_id", "risk_title", "class_group", "project_phase", "rbs_level_1", "occurrence_probability", "expected_cost", "expected_abs_cost", "contingency_remaining"]
    result = work[columns].sort_values("expected_abs_cost", ascending=False).reset_index(drop=True)
    total = result["expected_abs_cost"].sum()
    result["share"] = result["expected_abs_cost"] / total if total else 0.0
    result["cumulative_share"] = result["share"].cumsum()
    result["material_top_20"] = result.index < 20
    return result


def data_quality_checks(frame: pd.DataFrame, as_of: pd.Timestamp | None = None) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    as_of = pd.Timestamp.today().normalize() if as_of is None else pd.Timestamp(as_of).normalize()
    checks: list[dict[str, object]] = []
    details: dict[str, pd.DataFrame] = {}

    def add_check(name: str, severity: str, mask: pd.Series, explanation: str) -> None:
        clean = mask.fillna(False).astype(bool)
        count = int(clean.sum())
        checks.append({"check": name, "severity": severity if count else "Pass", "rows": count, "interpretation": explanation})
        if count:
            columns = [column for column in ["risk_id", "risk_title", "risk_class", "status", "project_phase", "occurrence_model", "residual_probability", "residual_poisson_rate", "residual_cost_min", "residual_cost_ml", "residual_cost_max", "start_date_min", "start_date_ml", "start_date_max", "end_date_min", "end_date_ml", "end_date_max", "next_review_date"] if column in frame]
            details[name] = frame.loc[clean, columns].head(250)

    add_check("Missing risk ID", "Critical", frame["risk_id"].eq(""), "Every row needs a stable identifier for audit and dependency mapping.")
    add_check("Duplicate risk ID", "Critical", frame["risk_id"].ne("") & frame["risk_id"].duplicated(keep=False), "Duplicate identifiers can double-count exposure.")
    add_check("Missing RBS classification", "Critical", frame[["rbs_level_1", "rbs_level_2", "rbs_level_3"]].eq("Unspecified").any(axis=1), "The RBS hierarchy and category analysis require all three levels.")
    poisson = frame["occurrence_model"].str.contains("poisson", case=False, na=False)
    bernoulli = frame["occurrence_model"].str.contains("bernoulli", case=False, na=False)
    add_check("Invalid Bernoulli probability", "Critical", bernoulli & ~frame["residual_probability"].between(0, 1), "Bernoulli probability must be between zero and one.")
    add_check("Missing Poisson rate", "Critical", poisson & frame["residual_poisson_rate"].isna(), "Poisson risks require an expected event frequency per year.")
    add_check("Invalid cost PERT order", "Critical", ~((frame["residual_cost_min"] <= frame["residual_cost_ml"]) & (frame["residual_cost_ml"] <= frame["residual_cost_max"])), "Cost inputs must satisfy minimum ≤ most likely ≤ maximum.")
    add_check("Invalid schedule PERT order", "Critical", ~((frame["schedule_days_min"] <= frame["schedule_days_ml"]) & (frame["schedule_days_ml"] <= frame["schedule_days_max"])), "Schedule impact inputs must satisfy minimum ≤ most likely ≤ maximum.")
    date_order = (frame["start_date_min"] <= frame["start_date_ml"]) & (frame["start_date_ml"] <= frame["start_date_max"]) & (frame["end_date_min"] <= frame["end_date_ml"]) & (frame["end_date_ml"] <= frame["end_date_max"]) & (frame["start_date_min"] <= frame["end_date_max"])
    add_check("Invalid time-window order", "Critical", ~date_order, "Date ranges must be ordered and permit a non-negative exposure window.")
    add_check("Occurred threat missing actual cost", "Warning", frame["status"].str.contains("Closed - Occurred", case=False, na=False) & frame["direction"].eq("Threat") & frame["actual_cost_impact"].le(0), "A settled occurred threat needs a positive realised cost impact for calibration.")
    add_check("Open risk review overdue", "Warning", frame["is_open"] & frame["next_review_date"].notna() & frame["next_review_date"].lt(as_of), "An overdue next-review date suggests the risk position may be stale.")
    add_check("Missing schedule activity link", "Warning", frame["schedule_activity_id"].isna() | frame["schedule_activity_id"].eq(""), "Activity linkage is required before integrated QCSRA propagation.")
    add_check("Criticality weight outside 0–1", "Critical", ~frame["criticality_weight"].between(0, 1), "Indicative schedule weighting must be between zero and one.")
    add_check("Opportunity recorded as positive actual cost", "Warning", frame["direction"].str.contains("opportun", case=False, na=False) & frame["actual_cost_impact"].gt(0), "Opportunity benefits should be represented as negative cost impacts.")

    summary = pd.DataFrame(checks)
    order = pd.Categorical(summary["severity"], categories=["Critical", "Warning", "Pass"], ordered=True)
    summary = summary.assign(_order=order).sort_values(["_order", "rows"], ascending=[True, False]).drop(columns="_order")
    return summary.reset_index(drop=True), details
