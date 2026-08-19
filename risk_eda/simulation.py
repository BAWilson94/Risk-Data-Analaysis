from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class SimulationResult:
    total_cost: np.ndarray
    total_delay_days: np.ndarray
    phase_summary: pd.DataFrame
    phase_delay_summary: pd.DataFrame
    monthly_summary: pd.DataFrame
    risk_summary: pd.DataFrame
    modelled_risk_ids: list[str]
    iterations: int
    assessment_basis: str
    model_scope: str


def sample_pert(
    rng: np.random.Generator,
    low: float,
    mode: float,
    high: float,
    size: int,
    shape: float = 4.0,
) -> np.ndarray:
    values = np.asarray([low, mode, high], dtype=float)
    if not np.isfinite(values).all():
        return np.full(size, np.nan)
    low, mode, high = float(low), float(mode), float(high)
    if high <= low:
        return np.full(size, low)
    mode = min(max(mode, low), high)
    alpha = 1.0 + shape * (mode - low) / (high - low)
    beta_value = 1.0 + shape * (high - mode) / (high - low)
    return low + rng.beta(alpha, beta_value, size=size) * (high - low)


def _date_ordinals(values: pd.Series) -> np.ndarray:
    dates = pd.to_datetime(values, errors="coerce")
    return dates.to_numpy(dtype="datetime64[D]").astype("int64")


def _quantile_summary(values: np.ndarray) -> dict[str, float]:
    return {
        "mean": float(np.mean(values)),
        "p10": float(np.quantile(values, 0.10)),
        "p50": float(np.quantile(values, 0.50)),
        "p80": float(np.quantile(values, 0.80)),
        "p90": float(np.quantile(values, 0.90)),
    }


def run_simulation(
    frame: pd.DataFrame,
    *,
    iterations: int = 5_000,
    seed: int = 42,
    model_scope: str = "All open risks",
) -> SimulationResult:
    if iterations < 100:
        raise ValueError("At least 100 iterations are required.")
    rng = np.random.default_rng(seed)
    work = frame.loc[frame["is_open"]].copy()
    if model_scope.lower().startswith("material") and len(work) > 20:
        work = work.nlargest(20, "expected_abs_cost").copy()

    if work.empty:
        empty = np.zeros(iterations)
        return SimulationResult(
            total_cost=empty,
            total_delay_days=empty.copy(),
            phase_summary=pd.DataFrame(),
            phase_delay_summary=pd.DataFrame(),
            monthly_summary=pd.DataFrame(),
            risk_summary=pd.DataFrame(),
            modelled_risk_ids=[],
            iterations=iterations,
            assessment_basis=str(frame.attrs.get("assessment_basis", "Residual")),
            model_scope=model_scope,
        )

    min_date = pd.to_datetime(work["start_date_min"].min()).to_period("M").to_timestamp()
    max_date = pd.to_datetime(work["end_date_max"].max()).to_period("M").to_timestamp()
    months = pd.date_range(min_date, max_date, freq="MS")
    base_month = min_date.year * 12 + min_date.month
    monthly_cost = np.zeros((iterations, len(months)), dtype=float)
    total_cost = np.zeros(iterations, dtype=float)
    total_delay = np.zeros(iterations, dtype=float)
    phase_costs = {phase: np.zeros(iterations, dtype=float) for phase in sorted(work["project_phase"].astype(str).unique())}
    phase_delays = {phase: np.zeros(iterations, dtype=float) for phase in sorted(work["project_phase"].astype(str).unique())}
    risk_records: list[dict[str, object]] = []

    epoch = np.datetime64("1970-01-01", "D").astype("int64")
    for _, row in work.iterrows():
        severity = sample_pert(
            rng,
            float(row["selected_cost_min"]),
            float(row["selected_cost_ml"]),
            float(row["selected_cost_max"]),
            iterations,
        )
        is_inherent = "inherent" in str(row["risk_class"]).lower()
        model = str(row["occurrence_model"]).lower()
        if is_inherent or "always" in model:
            counts = np.ones(iterations, dtype=int)
        elif "poisson" in model:
            exposure_years = max(float(row.get("window_years", 1.0)), 1.0 / 365.25)
            rate = max(float(row["selected_poisson_rate"]), 0.0)
            counts = rng.poisson(rate * exposure_years, size=iterations)
        else:
            probability = float(np.clip(row["selected_probability"], 0.0, 1.0))
            counts = rng.binomial(1, probability, size=iterations)
        sign = float(row["direction_sign"])
        amounts = severity * counts * sign

        delay_severity = sample_pert(
            rng,
            float(row["schedule_days_min"]),
            float(row["schedule_days_ml"]),
            float(row["schedule_days_max"]),
            iterations,
        )
        delays = delay_severity * counts * float(row["criticality_weight"]) * sign
        total_cost += amounts
        total_delay += delays
        phase = str(row["project_phase"])
        phase_costs[phase] += amounts
        phase_delays[phase] += delays

        start_values = _date_ordinals(pd.Series([row["start_date_min"], row["start_date_ml"], row["start_date_max"]]))
        end_values = _date_ordinals(pd.Series([row["end_date_min"], row["end_date_ml"], row["end_date_max"]]))
        sampled_start = np.rint(sample_pert(rng, *start_values, iterations)).astype("int64")
        sampled_end = np.rint(sample_pert(rng, *end_values, iterations)).astype("int64")
        sampled_end = np.maximum(sampled_end, sampled_start)
        start_dates = pd.to_datetime(sampled_start - epoch, unit="D", origin="1970-01-01")
        end_dates = pd.to_datetime(sampled_end - epoch, unit="D", origin="1970-01-01")
        start_index = (start_dates.year * 12 + start_dates.month - base_month).to_numpy(dtype=int)
        end_index = (end_dates.year * 12 + end_dates.month - base_month).to_numpy(dtype=int)
        start_index = np.clip(start_index, 0, len(months) - 1)
        end_index = np.clip(np.maximum(end_index, start_index), 0, len(months) - 1)
        duration_months = np.maximum(end_index - start_index + 1, 1)
        monthly_amount = amounts / duration_months
        for month_index in range(len(months)):
            active = (counts > 0) & (start_index <= month_index) & (end_index >= month_index)
            monthly_cost[active, month_index] += monthly_amount[active]

        risk_summary = _quantile_summary(amounts)
        risk_records.append({
            "risk_id": str(row["risk_id"]),
            "risk_title": str(row["risk_title"]),
            "risk_class": str(row["class_group"]),
            "project_phase": phase,
            "rbs_level_1": str(row["rbs_level_1"]),
            "occurrence_model": str(row["occurrence_model"]),
            "probability_at_least_one": float(np.mean(counts > 0)),
            "mean_event_count": float(np.mean(counts)),
            "mean_delay_days": float(np.mean(delays)),
            **risk_summary,
        })

    phase_rows = [{"project_phase": phase, **_quantile_summary(values)} for phase, values in phase_costs.items()]
    delay_rows = [{"project_phase": phase, **_quantile_summary(values)} for phase, values in phase_delays.items()]
    monthly_rows: list[dict[str, object]] = []
    for index, month in enumerate(months):
        monthly_rows.append({"month": month, **_quantile_summary(monthly_cost[:, index])})

    return SimulationResult(
        total_cost=total_cost,
        total_delay_days=total_delay,
        phase_summary=pd.DataFrame(phase_rows).sort_values("mean", ascending=False).reset_index(drop=True),
        phase_delay_summary=pd.DataFrame(delay_rows).sort_values("mean", ascending=False).reset_index(drop=True),
        monthly_summary=pd.DataFrame(monthly_rows),
        risk_summary=pd.DataFrame(risk_records).sort_values("mean", ascending=False).reset_index(drop=True),
        modelled_risk_ids=work["risk_id"].astype(str).tolist(),
        iterations=iterations,
        assessment_basis=str(frame.attrs.get("assessment_basis", "Residual")),
        model_scope=model_scope,
    )
