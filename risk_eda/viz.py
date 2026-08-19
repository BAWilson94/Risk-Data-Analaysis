from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


NAVY = "#071522"
PANEL = "#0D2233"
PANEL_2 = "#102A3D"
INK = "#E8F0F5"
MUTED = "#8FA7B6"
TEAL = "#22D3B6"
AMBER = "#F7B955"
CORAL = "#FF6B6B"
BLUE = "#58A6FF"
PURPLE = "#B392F0"


def _layout(figure: go.Figure, *, height: int = 430, margin: dict[str, int] | None = None) -> go.Figure:
    figure.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(13,34,51,.50)",
        font={"color": INK, "family": "Inter, system-ui, sans-serif"},
        colorway=[TEAL, BLUE, AMBER, CORAL, PURPLE],
        height=height,
        margin=margin or {"l": 35, "r": 25, "t": 70, "b": 40},
        hoverlabel={"bgcolor": PANEL, "font_color": INK},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.01, "x": 0},
    )
    figure.update_xaxes(gridcolor="rgba(143,167,182,.12)", zerolinecolor="rgba(143,167,182,.20)")
    figure.update_yaxes(gridcolor="rgba(143,167,182,.12)", zerolinecolor="rgba(143,167,182,.20)")
    return figure


def class_exposure_chart(breakdown: pd.DataFrame) -> go.Figure:
    figure = go.Figure()
    figure.add_bar(x=breakdown["class_group"], y=breakdown["expected_cost"], name="Expected remaining", marker_color=TEAL)
    figure.add_bar(x=breakdown["class_group"], y=breakdown["actual_cost"], name="Actual impact", marker_color=BLUE)
    figure.add_scatter(x=breakdown["class_group"], y=breakdown["contingency"], name="Contingency allocation", mode="markers", marker={"size": 15, "color": AMBER, "symbol": "diamond"})
    figure.update_layout(title="Inherent uncertainty vs contingent events", barmode="group", yaxis_title="Project currency")
    return _layout(figure, height=390)


def status_donut(frame: pd.DataFrame) -> go.Figure:
    grouped = frame.groupby("status", as_index=False).agg(risks=("risk_id", "size"), expected=("expected_abs_cost", "sum"))
    figure = px.pie(grouped, names="status", values="risks", hole=0.62, color_discrete_sequence=[TEAL, BLUE, AMBER, CORAL, PURPLE])
    figure.update_traces(textinfo="percent+label", hovertemplate="<b>%{label}</b><br>Risks: %{value}<br>Share: %{percent}<extra></extra>")
    figure.update_layout(title="Risk disposition · count")
    return _layout(figure, height=390, margin={"l": 10, "r": 10, "t": 65, "b": 10})


def monte_carlo_histogram(values: np.ndarray, remaining_contingency: float) -> go.Figure:
    values = np.asarray(values, dtype=float)
    figure = go.Figure(go.Histogram(x=values, nbinsx=55, histnorm="probability", marker={"color": BLUE, "line": {"color": NAVY, "width": 0.5}}, opacity=0.86))
    for quantile, color in [(0.50, TEAL), (0.80, AMBER), (0.90, CORAL)]:
        value = float(np.quantile(values, quantile))
        figure.add_vline(x=value, line_color=color, line_dash="dash", annotation_text=f"P{int(quantile * 100)} {value:,.0f}", annotation_position="top")
    figure.add_vline(x=remaining_contingency, line_color=INK, line_width=2, annotation_text=f"Remaining contingency {remaining_contingency:,.0f}", annotation_position="bottom right")
    figure.update_layout(title="Remaining risk spend distribution", xaxis_title="Simulated net cost impact", yaxis_title="Share of simulations", bargap=0.03)
    return _layout(figure, height=450)


def cost_s_curve(values: np.ndarray, remaining_contingency: float) -> go.Figure:
    ordered = np.sort(np.asarray(values, dtype=float))
    exceedance = 1.0 - np.arange(1, len(ordered) + 1) / len(ordered)
    figure = go.Figure(go.Scatter(x=ordered, y=exceedance, mode="lines", line={"color": TEAL, "width": 3}, fill="tozeroy", fillcolor="rgba(34,211,182,.08)"))
    figure.add_vline(x=remaining_contingency, line_color=AMBER, line_dash="dash", annotation_text="Remaining contingency")
    figure.update_layout(title="Cost exceedance curve", xaxis_title="Net remaining risk spend", yaxis={"title": "Probability of exceeding", "tickformat": ".0%", "range": [0, 1]})
    return _layout(figure, height=420)


def rbs_icicle(hierarchy: pd.DataFrame) -> go.Figure:
    custom = np.column_stack([hierarchy["expected"], hierarchy["actual"], hierarchy["variance"]])
    scale = max(float(hierarchy["variance"].abs().quantile(0.90)), 1.0)
    figure = go.Figure(go.Icicle(
        ids=hierarchy["id"],
        labels=hierarchy["label"],
        parents=hierarchy["parent"],
        values=hierarchy["value"],
        branchvalues="total",
        customdata=custom,
        marker={
            "colors": hierarchy["variance"].clip(-scale, scale),
            "colorscale": [[0, TEAL], [0.5, PANEL_2], [0.72, AMBER], [1, CORAL]],
            "cmid": 0,
            "colorbar": {"title": "Actual −<br>expected"},
            "line": {"color": NAVY, "width": 1},
        },
        hovertemplate="<b>%{label}</b><br>Exposure size: %{value:,.0f}<br>Expected: %{customdata[0]:+,.0f}<br>Actual: %{customdata[1]:+,.0f}<br>Error: %{customdata[2]:+,.0f}<extra></extra>",
        tiling={"orientation": "v"},
    ))
    figure.update_traces(root_color=PANEL, textinfo="label+value")
    figure.update_layout(title="Interactive Risk Breakdown Structure · size = absolute expected exposure, colour = actual error")
    return _layout(figure, height=620, margin={"l": 10, "r": 10, "t": 60, "b": 10})


def rbs_exposure_bar(frame: pd.DataFrame, limit: int = 15) -> go.Figure:
    work = frame.sort_values("expected_cost").tail(limit)
    figure = go.Figure()
    figure.add_bar(x=work["expected_cost"], y=work["rbs_group"], orientation="h", name="Expected", marker_color=TEAL)
    figure.add_bar(x=work["actual_cost"], y=work["rbs_group"], orientation="h", name="Actual", marker_color=BLUE)
    figure.update_layout(title="RBS exposure and realised impact", barmode="group", xaxis_title="Project currency", yaxis_title="")
    return _layout(figure, height=max(430, 33 * len(work) + 150), margin={"l": 25, "r": 20, "t": 70, "b": 35})


def phase_forecast_chart(phase_summary: pd.DataFrame, actuals: pd.DataFrame) -> go.Figure:
    work = phase_summary.merge(actuals[["project_phase", "actual_cost", "contingency_remaining"]], on="project_phase", how="left")
    work = work.sort_values("mean", ascending=False)
    figure = go.Figure()
    figure.add_bar(x=work["project_phase"], y=work["mean"], name="Simulated mean remaining", marker_color=TEAL)
    figure.add_scatter(x=work["project_phase"], y=work["p80"], name="P80 remaining", mode="markers", marker={"size": 13, "color": AMBER, "symbol": "diamond"})
    figure.add_bar(x=work["project_phase"], y=work["actual_cost"], name="Actual impact to date", marker_color=BLUE)
    figure.add_scatter(x=work["project_phase"], y=work["contingency_remaining"], name="Remaining contingency", mode="markers", marker={"size": 11, "color": INK, "symbol": "line-ew"})
    figure.update_layout(title="Risk spend by project phase", barmode="group", yaxis_title="Project currency")
    return _layout(figure, height=470)


def monthly_profile_chart(monthly: pd.DataFrame) -> go.Figure:
    figure = go.Figure()
    figure.add_scatter(x=monthly["month"], y=monthly["p80"], mode="lines", name="Monthly P80", line={"color": AMBER, "width": 2})
    figure.add_scatter(x=monthly["month"], y=monthly["p10"], mode="lines", line={"color": "rgba(0,0,0,0)"}, showlegend=False)
    figure.add_scatter(x=monthly["month"], y=monthly["p80"], mode="lines", line={"color": "rgba(0,0,0,0)"}, fill="tonexty", fillcolor="rgba(247,185,85,.10)", name="P10–P80 band")
    figure.add_scatter(x=monthly["month"], y=monthly["mean"], mode="lines", name="Mean", line={"color": TEAL, "width": 3})
    figure.update_layout(title="Time-phased remaining risk spend", xaxis_title="Month", yaxis_title="Project currency")
    return _layout(figure, height=450)


def schedule_phase_chart(phase_delay: pd.DataFrame) -> go.Figure:
    work = phase_delay.sort_values("mean")
    figure = go.Figure(go.Bar(
        x=work["mean"], y=work["project_phase"], orientation="h", marker_color=BLUE,
        error_x={"type": "data", "symmetric": False, "array": work["p80"] - work["mean"], "arrayminus": work["mean"] - work["p10"], "color": MUTED},
        customdata=np.column_stack([work["p50"], work["p80"], work["p90"]]),
        hovertemplate="<b>%{y}</b><br>Mean weighted delay: %{x:.1f}d<br>P50: %{customdata[0]:.1f}d<br>P80: %{customdata[1]:.1f}d<br>P90: %{customdata[2]:.1f}d<extra></extra>",
    ))
    figure.update_layout(title="Indicative schedule exposure by phase · criticality-weighted", xaxis_title="Weighted risk days", yaxis_title="")
    return _layout(figure, height=max(420, 38 * len(work) + 150))


def risk_driver_pareto(risks: pd.DataFrame, limit: int = 20) -> go.Figure:
    work = risks.copy()
    work["positive_mean"] = work["mean"].clip(lower=0)
    work = work.sort_values("positive_mean", ascending=False).head(limit)
    total = max(float(work["positive_mean"].sum()), 1.0)
    work["cumulative"] = work["positive_mean"].cumsum() / total
    figure = go.Figure()
    figure.add_bar(x=work["risk_id"], y=work["positive_mean"], name="Mean exposure", marker_color=CORAL, customdata=work[["risk_title", "probability_at_least_one"]], hovertemplate="<b>%{x} · %{customdata[0]}</b><br>Mean: %{y:,.0f}<br>P(at least one): %{customdata[1]:.1%}<extra></extra>")
    figure.add_scatter(x=work["risk_id"], y=work["cumulative"], name="Cumulative share", yaxis="y2", mode="lines+markers", line={"color": TEAL, "width": 3})
    figure.update_layout(title="Remaining exposure Pareto · simulated mean", yaxis_title="Mean exposure", yaxis2={"title": "Cumulative share", "overlaying": "y", "side": "right", "tickformat": ".0%", "range": [0, 1.05]})
    return _layout(figure, height=450)


def calibration_chart(calibration: pd.DataFrame) -> go.Figure:
    if calibration.empty:
        return _layout(go.Figure(), height=420)
    figure = go.Figure()
    figure.add_scatter(x=[0, 1], y=[0, 1], mode="lines", name="Perfect calibration", line={"color": MUTED, "dash": "dash"})
    figure.add_scatter(
        x=calibration["mean_prediction"], y=calibration["observed_rate"], mode="markers+lines", name="Observed",
        marker={"size": np.clip(calibration["risks"] * 5, 12, 34), "color": TEAL, "line": {"color": INK, "width": 1}},
        error_y={"type": "data", "symmetric": False, "array": calibration["credible_high"] - calibration["observed_rate"], "arrayminus": calibration["observed_rate"] - calibration["credible_low"], "color": MUTED},
        customdata=np.column_stack([calibration["probability_bin"], calibration["risks"]]),
        hovertemplate="<b>%{customdata[0]}</b><br>Mean prediction: %{x:.1%}<br>Observed: %{y:.1%}<br>Risks: %{customdata[1]}<extra></extra>",
    )
    figure.update_layout(title="Forecast calibration · settled contingent risks", xaxis={"title": "Mean predicted occurrence probability", "tickformat": ".0%", "range": [0, 1]}, yaxis={"title": "Observed occurrence rate", "tickformat": ".0%", "range": [0, 1]})
    return _layout(figure, height=450)


def prediction_error_chart(grouped: pd.DataFrame, group_label: str) -> go.Figure:
    if grouped.empty:
        return _layout(go.Figure(), height=420)
    category = grouped.columns[0]
    work = grouped.sort_values("mae").tail(18)
    colors = np.where(work["mean_error"] >= 0, CORAL, BLUE)
    figure = go.Figure(go.Bar(
        x=work["mean_error"], y=work[category].astype(str), orientation="h", marker_color=colors,
        customdata=np.column_stack([work["settled_risks"], work["mae"], work["rmse"], work["occurrence_rate"]]),
        hovertemplate="<b>%{y}</b><br>Mean actual − expected: %{x:+,.0f}<br>Settled risks: %{customdata[0]}<br>MAE: %{customdata[1]:,.0f}<br>RMSE: %{customdata[2]:,.0f}<br>Occurrence rate: %{customdata[3]:.0%}<extra></extra>",
    ))
    figure.add_vline(x=0, line_color=MUTED, line_dash="dash")
    figure.update_layout(title=f"Prediction bias by {group_label.lower()} · positive = under-prediction", xaxis_title="Mean actual cost minus expected cost", yaxis_title="")
    return _layout(figure, height=max(430, 35 * len(work) + 140))


def word_forest(words: pd.DataFrame, base_rate: float, limit: int = 20) -> go.Figure:
    if words.empty:
        return _layout(go.Figure(), height=420)
    work = words.sort_values(["posterior_mean", "risks"]).tail(limit)
    figure = go.Figure(go.Scatter(
        x=work["posterior_mean"], y=work["word"], mode="markers",
        marker={"size": np.clip(work["risks"] * 3, 10, 30), "color": work["probability_above_base"], "colorscale": [[0, BLUE], [1, CORAL]], "cmin": 0, "cmax": 1, "colorbar": {"title": "P(above<br>base)"}, "line": {"color": INK, "width": 0.7}},
        error_x={"type": "data", "symmetric": False, "array": work["credible_high"] - work["posterior_mean"], "arrayminus": work["posterior_mean"] - work["credible_low"], "color": MUTED},
        customdata=np.column_stack([work["risks"], work["observed_rate"], work["probability_above_base"], work["probability_10pp_above"]]),
        hovertemplate="<b>%{y}</b><br>Posterior occurrence chance: %{x:.1%}<br>Risks: %{customdata[0]}<br>Observed: %{customdata[1]:.1%}<br>P(above base): %{customdata[2]:.1%}<br>P(≥10pp above): %{customdata[3]:.1%}<extra></extra>",
    ))
    figure.add_vline(x=base_rate, line_dash="dash", line_color=TEAL, annotation_text=f"Register base {base_rate:.0%}")
    figure.update_layout(title="Description words associated with risk occurrence · 90% credible intervals", xaxis={"title": "Estimated occurrence probability", "tickformat": ".0%", "range": [0, 1]}, yaxis_title="")
    return _layout(figure, height=max(460, 29 * len(work) + 150), margin={"l": 30, "r": 25, "t": 70, "b": 40})


def concentration_pareto(grouped: pd.DataFrame) -> go.Figure:
    if grouped.empty:
        return _layout(go.Figure(), height=420)
    work = grouped.head(20)
    figure = go.Figure()
    figure.add_bar(x=work["risk_id"], y=work["share"], name="Exposure share", marker_color=BLUE, customdata=work["risk_title"], hovertemplate="<b>%{x} · %{customdata}</b><br>Share: %{y:.1%}<extra></extra>")
    figure.add_scatter(x=work["risk_id"], y=work["cumulative_share"], name="Cumulative", yaxis="y2", mode="lines+markers", line={"color": TEAL, "width": 3})
    figure.update_layout(title="Open-risk concentration", yaxis={"title": "Exposure share", "tickformat": ".0%"}, yaxis2={"title": "Cumulative", "tickformat": ".0%", "overlaying": "y", "side": "right", "range": [0, 1.05]})
    return _layout(figure, height=420)


def leakage_chart(summary: pd.DataFrame) -> go.Figure:
    work = summary.sort_values("late_rate")
    figure = go.Figure(go.Bar(x=work["late_rate"], y=work["project_phase"], orientation="h", marker={"color": work["late_rate"], "colorscale": [[0, TEAL], [0.5, AMBER], [1, CORAL]], "cmin": 0, "cmax": 1}, customdata=np.column_stack([work["late_or_emergent"], work["risks"], work["median_lead_days"]]), hovertemplate="<b>%{y}</b><br>Late/emergent: %{customdata[0]}/%{customdata[1]}<br>Rate: %{x:.0%}<br>Median identification lead: %{customdata[2]:.0f}d<extra></extra>"))
    figure.update_layout(title="Phase leakage · risks identified late or marked emergent", xaxis={"title": "Share of phase risks", "tickformat": ".0%", "range": [0, 1]}, yaxis_title="")
    return _layout(figure, height=max(420, 38 * len(work) + 140))
