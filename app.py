from __future__ import annotations

import html
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from risk_eda.analytics import (
    add_derived_fields,
    bayesian_word_analysis,
    calibration_table,
    class_breakdown,
    concentration_metrics,
    data_quality_checks,
    director_readout,
    executive_metrics,
    nlp_category_suggestions,
    phase_actuals,
    phase_leakage,
    prediction_error_by_group,
    rbs_performance,
    risk_hierarchy,
    screening_table,
)
from risk_eda.io import detect_header_candidates, excel_sheet_names, normalise_risk_data, read_risk_sheet
from risk_eda.schema import FIELD_LABELS, REQUIRED_FIELDS, suggest_mapping
from risk_eda.simulation import run_simulation
from risk_eda.viz import (
    calibration_chart,
    class_exposure_chart,
    concentration_pareto,
    cost_s_curve,
    leakage_chart,
    monthly_profile_chart,
    monte_carlo_histogram,
    phase_forecast_chart,
    prediction_error_chart,
    rbs_exposure_bar,
    rbs_icicle,
    risk_driver_pareto,
    schedule_phase_chart,
    status_donut,
    word_forest,
)


st.set_page_config(
    page_title="Infrastructure Risk Intelligence",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    :root {
        --navy: #071522; --panel: #0d2233; --panel-2: #102a3d;
        --line: rgba(143, 167, 182, .20); --ink: #e8f0f5; --muted: #8fa7b6;
        --teal: #22d3b6; --amber: #f7b955; --coral: #ff6b6b; --blue: #58a6ff;
    }
    [data-testid="stAppViewContainer"] {
        background:
          radial-gradient(circle at 80% -20%, rgba(34, 211, 182, .13), transparent 34rem),
          radial-gradient(circle at 10% 30%, rgba(88, 166, 255, .08), transparent 27rem),
          var(--navy);
    }
    [data-testid="stSidebar"] { background: #081927; border-right: 1px solid var(--line); }
    [data-testid="stHeader"] { background: rgba(7, 21, 34, .75); }
    .block-container { padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1500px; }
    .hero {
        position: relative; overflow: hidden; border: 1px solid var(--line); border-radius: 22px;
        padding: 2rem 2.2rem 1.8rem; margin-bottom: 1.1rem;
        background: linear-gradient(115deg, rgba(16,42,61,.96), rgba(8,25,39,.90));
        box-shadow: 0 24px 80px rgba(0,0,0,.22);
    }
    .hero:after {
        content: ""; position: absolute; width: 310px; height: 310px; right: -110px; top: -150px;
        border: 1px solid rgba(34,211,182,.22); border-radius: 50%;
        box-shadow: 0 0 0 42px rgba(34,211,182,.025), 0 0 0 84px rgba(34,211,182,.018);
    }
    .eyebrow { color: var(--teal); letter-spacing: .18em; text-transform: uppercase; font-size: .72rem; font-weight: 750; }
    .hero h1 { color: var(--ink); font-size: clamp(1.75rem, 2.7vw, 2.25rem); line-height: 1.04; letter-spacing: -.035em; margin: .62rem 0 .7rem; max-width: 100%; white-space: normal !important; }
    .hero p { color: #b9c9d3; font-size: 1rem; max-width: 880px; margin: 0; }
    .signal { display: inline-flex; align-items: center; gap: .45rem; margin-top: 1.25rem; color: var(--muted); font-size: .78rem; }
    .signal-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--teal); box-shadow: 0 0 16px var(--teal); }
    .source-strip { border-left: 3px solid var(--teal); background: rgba(13,34,51,.72); padding: .75rem 1rem; border-radius: 0 10px 10px 0; color: #b9c9d3; margin: .15rem 0 1rem; }
    .source-strip strong { color: var(--ink); }
    [data-testid="stMetric"] { background: linear-gradient(145deg, rgba(16,42,61,.96), rgba(10,29,44,.92)); border: 1px solid var(--line); border-radius: 15px; padding: 1rem 1rem .85rem; min-height: 128px; }
    [data-testid="stMetricLabel"] { color: var(--muted); }
    [data-testid="stMetricLabel"] > div { white-space: normal; overflow: visible; text-overflow: clip; line-height: 1.2; }
    [data-testid="stMetricValue"] { color: var(--ink); letter-spacing: -.035em; font-size: clamp(1.35rem, 2vw, 2rem); overflow: visible; }
    [data-testid="stMetricValue"] > div { white-space: nowrap; overflow: visible; text-overflow: clip; }
    [data-baseweb="tab-list"] { gap: .3rem; border-bottom: 1px solid var(--line); }
    [data-baseweb="tab"] { border-radius: 9px 9px 0 0; padding: .75rem .9rem; }
    [aria-selected="true"][data-baseweb="tab"] { background: rgba(34,211,182,.08); color: var(--teal); }
    div[data-testid="stExpander"] { border: 1px solid var(--line); border-radius: 13px; background: rgba(13,34,51,.45); }
    .readout { border: 1px solid var(--line); background: linear-gradient(135deg, rgba(13,34,51,.8), rgba(10,29,44,.7)); padding: 1.1rem 1.25rem; border-radius: 15px; margin: .5rem 0 1rem; }
    .readout h4 { color: var(--amber); margin: 0 0 .55rem; letter-spacing: .02em; }
    .readout ul { margin: 0; padding-left: 1.15rem; color: #c8d5dd; }
    .readout li { margin: .42rem 0; }
    .method-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1rem; align-items: stretch; margin-bottom: 1.25rem; }
    .method-card { padding: 1rem 1.15rem; border: 1px solid var(--line); border-radius: 13px; background: rgba(13,34,51,.55); min-height: 185px; height: 100%; box-sizing: border-box; }
    .method-card b { color: var(--teal); }
    .small-note { color: var(--muted); font-size: .84rem; }
    @media (max-width: 900px) { .method-grid { grid-template-columns: 1fr; } .method-card { min-height: 0; } }
    hr { border-color: var(--line) !important; }
    </style>
    """,
    unsafe_allow_html=True,
)


SAMPLE_PATH = Path(__file__).parent / "sample_data" / "major_infrastructure_risk_register.xlsx"
PLOT_CONFIG = {"displaylogo": False, "responsive": True}


@st.cache_data(show_spinner=False)
def _sheets(file_bytes: bytes) -> list[str]:
    return excel_sheet_names(file_bytes)


@st.cache_data(show_spinner=False)
def _headers(file_bytes: bytes, sheet_name: str) -> list[dict[str, object]]:
    return detect_header_candidates(file_bytes, sheet_name)


@st.cache_data(show_spinner=False)
def _read(file_bytes: bytes, sheet_name: str, header_row: int) -> pd.DataFrame:
    return read_risk_sheet(file_bytes, sheet_name, header_row)


@st.cache_data(show_spinner="Running Monte Carlo simulation…")
def _simulate(frame: pd.DataFrame, iterations: int, seed: int, model_scope: str):
    return run_simulation(frame, iterations=iterations, seed=seed, model_scope=model_scope)


def _money(value: object, symbol: str = "A$", signed: bool = False) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    if np.isnan(number):
        return "—"
    sign = "+" if signed else ""
    absolute = abs(number)
    if absolute >= 1_000_000_000:
        return f"{symbol}{number / 1_000_000_000:{sign}.2f}B"
    if absolute >= 1_000_000:
        return f"{symbol}{number / 1_000_000:{sign}.2f}M"
    if absolute >= 1_000:
        return f"{symbol}{number / 1_000:{sign}.1f}k"
    return f"{symbol}{number:{sign},.0f}"


def _pct(value: object, decimals: int = 0) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "—"
    return "—" if np.isnan(number) else f"{number:.{decimals}%}"


with st.sidebar:
    st.markdown("### Risk source")
    uploaded = st.file_uploader(
        "Upload risk register workbook",
        type=["xlsx", "xls", "xlsm"],
        help="The workbook is processed in memory for this session. This proof of concept does not include external storage or a database.",
    )
    if uploaded is not None:
        file_bytes = uploaded.getvalue()
        source_name = uploaded.name
        source_mode = "Uploaded workbook"
    elif SAMPLE_PATH.exists():
        file_bytes = SAMPLE_PATH.read_bytes()
        source_name = SAMPLE_PATH.name
        source_mode = "Demonstration project"
        st.info("The synthetic 50-risk project is loaded. Upload a workbook to replace it.")
    else:
        file_bytes = b""
        source_name = "No workbook"
        source_mode = "Waiting for data"
        st.warning("Upload a risk register to begin.")

    if file_bytes:
        sheet_names = _sheets(file_bytes)
        preferred_sheet = next((index for index, name in enumerate(sheet_names) if "risk" in name.lower()), 0)
        sheet_name = st.selectbox("Worksheet", sheet_names, index=preferred_sheet)
        candidates = _headers(file_bytes, sheet_name)
        candidate_labels = [f"Row {int(item['row']) + 1} · {item['sample']}" for item in candidates]
        chosen_header = st.selectbox("Column header row", candidate_labels, help="Select the row containing the risk-register field names.")
        header_row = int(candidates[candidate_labels.index(chosen_header)]["row"])

st.markdown(
    """
    <section class="hero">
      <div class="eyebrow">Risk assurance / contingency intelligence</div>
      <h1>Risk Intelligence</h1>
      <p>Turn a project risk register into an explainable view of contingency adequacy, cost and schedule exposure, forecast reliability and the RBS categories that deserve leadership attention.</p>
      <div class="signal"><span class="signal-dot"></span> Inherent and contingent risks separated · time-phased Monte Carlo · auditable predictive signals</div>
    </section>
    """,
    unsafe_allow_html=True,
)

if not file_bytes:
    st.info("Upload an Excel risk register from the sidebar. A 50-risk template is included with the repository once generated.")
    st.stop()

try:
    raw = _read(file_bytes, sheet_name, header_row)
except Exception as exc:
    st.error(f"The selected worksheet could not be read: {exc}")
    st.stop()

st.markdown(
    f'<div class="source-strip"><strong>{html.escape(source_mode)}</strong> · {html.escape(source_name)} · {len(raw):,} source rows · header row {header_row + 1} · processed in memory only</div>',
    unsafe_allow_html=True,
)

mapping = suggest_mapping(list(raw.columns))
missing = [FIELD_LABELS[field] for field in REQUIRED_FIELDS if not mapping.get(field)]
detected = sum(bool(value) for value in mapping.values())
with st.expander(f"Verify input schema · {detected} canonical fields detected", expanded=bool(missing)):
    st.caption("The proof of concept expects the supplied standard template. Detection is label-based and intentionally does not guess financial definitions.")
    preview_tab, mapping_tab = st.tabs(["Source preview", "Detected mapping"])
    with preview_tab:
        st.dataframe(raw.head(10), width="stretch", hide_index=True)
    with mapping_tab:
        mapping_table = pd.DataFrame({"Canonical field": [FIELD_LABELS[field] for field in FIELD_LABELS], "Source column": [mapping[field] or "— Not detected —" for field in FIELD_LABELS]})
        st.dataframe(mapping_table, width="stretch", hide_index=True)

if missing:
    st.error("These required template fields were not detected: " + ", ".join(missing) + ". Download and use the sample workbook structure.")
    if SAMPLE_PATH.exists():
        st.download_button("Download standard sample workbook", SAMPLE_PATH.read_bytes(), file_name=SAMPLE_PATH.name, mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.stop()

normalised = normalise_risk_data(raw, mapping)

with st.sidebar:
    st.divider()
    st.markdown("### Analysis settings")
    project_name_default = str(normalised["project_name"].dropna().iloc[0]) if normalised["project_name"].notna().any() else Path(source_name).stem
    project_name = st.text_input("Project name", value=project_name_default)
    assessment_basis = st.radio(
        "Assessment basis",
        ["Residual", "Inherent"],
        help="Residual is the post-treatment position used for current contingency decisions. Inherent shows the pre-treatment exposure for control-effectiveness comparison.",
    )
    model_scope = st.selectbox(
        "Monte Carlo model scope",
        ["All open risks", "Material top 20"],
        help="The Australian guidance recommends screening and aggregating immaterial events. Top 20 ranks open risks by absolute probability-weighted exposure.",
    )
    iterations = st.select_slider("Simulation iterations", options=[2_000, 5_000, 10_000, 20_000], value=5_000)
    seed = st.number_input("Random seed", min_value=0, max_value=1_000_000, value=42, step=1)
    minimum_word_occurrences = st.slider("Minimum word occurrences", 2, 10, 2)
    prior_strength = st.slider("Bayesian prior weight · risks", 4, 30, 8)
    late_threshold = st.slider("Late identification threshold · days", 0, 120, 30, step=5)
    currency_symbol = st.selectbox("Display currency", ["A$", "$", "£", "€", ""], index=0)
    data_date = st.date_input("Analysis data date", value=pd.Timestamp.today().date())

analysis = add_derived_fields(normalised, basis=assessment_basis)
quality_summary, quality_details = data_quality_checks(analysis, as_of=pd.Timestamp(data_date))
critical_rows = int(quality_summary.loc[quality_summary["severity"].eq("Critical"), "rows"].sum())
if critical_rows:
    st.error(f"Simulation is blocked by {critical_rows} critical data-quality exceptions. Resolve them before interpreting probabilistic outputs.")
    st.dataframe(quality_summary, width="stretch", hide_index=True)
    st.stop()

simulation = _simulate(analysis, int(iterations), int(seed), model_scope)
metrics = executive_metrics(analysis, simulation.total_cost)
breakdown = class_breakdown(analysis)
phase_data = phase_actuals(analysis)
readout = director_readout(analysis, metrics, simulation.phase_summary)
calibration, calibration_meta = calibration_table(analysis)
words, word_meta = bayesian_word_analysis(analysis, min_occurrences=int(minimum_word_occurrences), prior_strength=float(prior_strength))
suggestions, suggestion_meta, category_terms = nlp_category_suggestions(analysis)
leakage_summary, leakage_details = phase_leakage(analysis, threshold_days=int(late_threshold))
concentration, concentration_meta = concentration_metrics(analysis)
screening = screening_table(analysis)

with st.sidebar:
    st.caption(f"{len(analysis):,} risks · {int(analysis['is_open'].sum()):,} open/active · {len(simulation.modelled_risk_ids):,} modelled")
    if SAMPLE_PATH.exists():
        st.download_button(
            "Download 50-risk sample workbook",
            SAMPLE_PATH.read_bytes(),
            file_name=SAMPLE_PATH.name,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
    st.caption("Session-only processing. No database, object storage or telemetry payload is implemented by this app.")

st.caption(f"Project: {project_name} · {assessment_basis.lower()} assessment · {iterations:,} iterations · {model_scope.lower()} · seed {int(seed)}")

overview_tab, rbs_tab, contingency_tab, phase_tab, signals_tab, realised_tab, quality_tab, method_tab = st.tabs([
    "Executive view", "RBS explorer", "Contingency & Monte Carlo", "Phase & schedule", "Predictive signals", "Realised & calibration", "Data quality", "Methodology"
])

with overview_tab:
    st.subheader("Executive control panel")
    kpis = st.columns(5)
    kpis[0].metric("Contingency spent", _pct(metrics["contingency_spent_pct"]), help=f"Contingency drawn divided by total allocated contingency. Drawn: {_money(metrics['contingency_drawn'], currency_symbol)}.")
    kpis[1].metric("Predicted remaining · mean", _money(metrics["predicted_mean"], currency_symbol), help="Mean net remaining cost impact across simulated open and active risks.")
    kpis[2].metric("Predicted remaining · P80", _money(metrics["predicted_p80"], currency_symbol), help="80% of simulated outcomes are at or below this net remaining risk spend.")
    kpis[3].metric("Contingency exhaustion", _pct(metrics["probability_exhaustion"]), help="Share of simulations where net remaining spend exceeds unspent allocated contingency.")
    kpis[4].metric("Prediction MAE", _money(metrics["prediction_mae"], currency_symbol), help=f"Mean absolute actual-minus-expected error across {int(metrics['prediction_sample'])} settled outcomes.")

    points = "".join(f"<li>{html.escape(point)}</li>" for point in readout)
    st.markdown(f'<div class="readout"><h4>Director’s readout</h4><ul>{points}</ul></div>', unsafe_allow_html=True)

    left, right = st.columns([0.8, 1.2])
    with left:
        st.plotly_chart(status_donut(analysis), width="stretch", config=PLOT_CONFIG)
    with right:
        st.plotly_chart(class_exposure_chart(breakdown), width="stretch", config=PLOT_CONFIG)

    st.plotly_chart(monte_carlo_histogram(simulation.total_cost, metrics["remaining_contingency"]), width="stretch", config=PLOT_CONFIG)

    st.markdown("#### Inherent and contingent breakdown")
    st.dataframe(
        breakdown,
        width="stretch",
        hide_index=True,
        column_config={
            "expected_cost": st.column_config.NumberColumn("Expected remaining", format=f"{currency_symbol}%.0f"),
            "actual_cost": st.column_config.NumberColumn("Actual impact", format=f"{currency_symbol}%.0f"),
            "contingency": st.column_config.NumberColumn("Contingency", format=f"{currency_symbol}%.0f"),
            "drawn": st.column_config.NumberColumn("Drawn", format=f"{currency_symbol}%.0f"),
        },
    )

with rbs_tab:
    st.subheader("Risk Breakdown Structure")
    st.caption("The supplied RBS is preserved. Expand nodes to move from project → RBS levels 1–3 → individual risks; no NLP recategorisation is silently applied.")
    hierarchy = risk_hierarchy(analysis)
    st.plotly_chart(rbs_icicle(hierarchy), width="stretch", config=PLOT_CONFIG)
    depth = st.slider("RBS aggregation depth", 1, 3, 2)
    rbs_stats = rbs_performance(analysis, depth=int(depth))
    st.plotly_chart(rbs_exposure_bar(rbs_stats), width="stretch", config=PLOT_CONFIG)
    st.dataframe(
        rbs_stats,
        width="stretch",
        hide_index=True,
        column_config={
            "expected_cost": st.column_config.NumberColumn(format=f"{currency_symbol}%.0f"),
            "actual_cost": st.column_config.NumberColumn(format=f"{currency_symbol}%.0f"),
            "contingency": st.column_config.NumberColumn(format=f"{currency_symbol}%.0f"),
            "drawn": st.column_config.NumberColumn(format=f"{currency_symbol}%.0f"),
            "variance": st.column_config.NumberColumn(format=f"{currency_symbol}%+.0f"),
            "spent_pct": st.column_config.NumberColumn(format="percent"),
        },
    )

with contingency_tab:
    st.subheader("Contingency adequacy and downside")
    score = st.columns(5)
    score[0].metric("Allocated contingency", _money(metrics["contingency_allocation"], currency_symbol))
    score[1].metric("Drawn to date", _money(metrics["contingency_drawn"], currency_symbol))
    score[2].metric("Remaining", _money(metrics["remaining_contingency"], currency_symbol))
    score[3].metric("P50 remaining exposure", _money(metrics["predicted_p50"], currency_symbol))
    score[4].metric("P90 remaining exposure", _money(metrics["predicted_p90"], currency_symbol))

    left, right = st.columns(2)
    with left:
        st.plotly_chart(cost_s_curve(simulation.total_cost, metrics["remaining_contingency"]), width="stretch", config=PLOT_CONFIG)
    with right:
        st.plotly_chart(concentration_pareto(concentration), width="stretch", config=PLOT_CONFIG)
    st.caption(f"Open-risk HHI: {concentration_meta['hhi']:.3f} ({concentration_meta['classification']}); top five risks carry {concentration_meta['top5_share']:.0%} of probability-weighted exposure.")
    st.plotly_chart(risk_driver_pareto(simulation.risk_summary), width="stretch", config=PLOT_CONFIG)

    st.markdown("#### Materiality screen")
    st.caption("All 50 risks remain in the register. The top-20 flag is a modelling screen, not a recommendation to delete smaller risks.")
    st.dataframe(
        screening,
        width="stretch",
        hide_index=True,
        column_config={
            "occurrence_probability": st.column_config.NumberColumn(format="percent"),
            "expected_cost": st.column_config.NumberColumn(format=f"{currency_symbol}%+.0f"),
            "expected_abs_cost": st.column_config.NumberColumn(format=f"{currency_symbol}%.0f"),
            "contingency_remaining": st.column_config.NumberColumn(format=f"{currency_symbol}%.0f"),
            "share": st.column_config.NumberColumn(format="percent"),
            "cumulative_share": st.column_config.ProgressColumn(min_value=0.0, max_value=1.0, format="percent"),
        },
    )

with phase_tab:
    st.subheader("Phase and schedule exposure")
    st.plotly_chart(phase_forecast_chart(simulation.phase_summary, phase_data), width="stretch", config=PLOT_CONFIG)
    st.plotly_chart(monthly_profile_chart(simulation.monthly_summary), width="stretch", config=PLOT_CONFIG)
    st.plotly_chart(schedule_phase_chart(simulation.phase_delay_summary), width="stretch", config=PLOT_CONFIG)
    st.warning("This is a time-phased cost-risk model and an indicative criticality-weighted delay view—not a full QCSRA. Project-finish confidence requires a logic-linked activity network, calendars, constraints, risk-to-activity mapping and correlation/dependency treatment.")
    st.dataframe(
        simulation.phase_summary,
        width="stretch",
        hide_index=True,
        column_config={field: st.column_config.NumberColumn(format=f"{currency_symbol}%.0f") for field in ["mean", "p10", "p50", "p80", "p90"]},
    )

with signals_tab:
    st.subheader("Bayesian description signals")
    if words.empty:
        st.info("There are not enough repeated words among settled contingent risks at the selected minimum occurrence threshold.")
    else:
        st.plotly_chart(word_forest(words, float(word_meta["base_rate"])), width="stretch", config=PLOT_CONFIG)
        st.caption(f"Beta-binomial partial pooling across {int(word_meta['sample'])} settled contingent risks; prior weight {word_meta['prior_strength']:.0f}; register base occurrence rate {word_meta['base_rate']:.0%}. Association is not causation, and repeated terms are not independent tests.")
        st.dataframe(
            words,
            width="stretch",
            hide_index=True,
            column_config={
                "observed_rate": st.column_config.NumberColumn(format="percent"),
                "posterior_mean": st.column_config.NumberColumn(format="percent"),
                "credible_low": st.column_config.NumberColumn(format="percent"),
                "credible_high": st.column_config.NumberColumn(format="percent"),
                "probability_above_base": st.column_config.NumberColumn(format="percent"),
                "probability_10pp_above": st.column_config.NumberColumn(format="percent"),
            },
        )

    st.markdown("#### Auditable RBS classification suggestions")
    if suggestions.empty:
        st.info("At least two populated RBS categories with repeated examples are required for auditable classification suggestions.")
    else:
        nlp_metrics = st.columns(4)
        nlp_metrics[0].metric("Cross-validated accuracy", _pct(suggestion_meta["accuracy"]))
        nlp_metrics[1].metric("Labelled risks", f"{int(suggestion_meta['sample']):,}")
        nlp_metrics[2].metric("RBS categories", f"{int(suggestion_meta['classes']):,}")
        nlp_metrics[3].metric("Validation folds", f"{int(suggestion_meta['folds']):,}")
        st.caption("Suggestions are cross-validated against the supplied RBS Level 1 labels. They are a review queue, not an automatic overwrite or independent model validation.")
        st.dataframe(
            suggestions[["risk_id", "risk_title", "rbs_level_1", "suggested_rbs_level_1", "confidence", "agrees_with_register"]],
            width="stretch",
            hide_index=True,
            column_config={"confidence": st.column_config.ProgressColumn(min_value=0.0, max_value=1.0, format="percent")},
        )
        with st.expander("Terms most indicative of each supplied category"):
            st.dataframe(category_terms, width="stretch", hide_index=True)

with realised_tab:
    st.subheader("Realised outcomes and forecast calibration")
    score = st.columns(5)
    score[0].metric("Settled outcomes", f"{int(metrics['prediction_sample']):,}")
    score[1].metric("Mean prediction bias", _money(metrics["prediction_bias"], currency_symbol, signed=True), help="Actual cost impact minus probability-weighted expected cost.")
    score[2].metric("Prediction MAE", _money(metrics["prediction_mae"], currency_symbol))
    score[3].metric("Prediction RMSE", _money(metrics["prediction_rmse"], currency_symbol))
    score[4].metric("Brier score", f"{calibration_meta['brier']:.3f}" if np.isfinite(calibration_meta["brier"]) else "—", help="Mean squared error of occurrence probabilities; lower is better. Compare with the base-rate benchmark shown below.")
    st.plotly_chart(calibration_chart(calibration), width="stretch", config=PLOT_CONFIG)
    if int(calibration_meta["sample"]):
        st.caption(f"Settled contingent sample: {int(calibration_meta['sample'])}; mean forecast {calibration_meta['mean_prediction']:.0%}; observed occurrence {calibration_meta['observed_rate']:.0%}; Brier base-rate benchmark {calibration_meta['brier_baseline']:.3f}. Credible intervals are intentionally wide for small bins.")

    st.markdown("#### Prediction error by management segment")
    segment_options = {
        "Risk owner": "risk_owner",
        "Project phase": "project_phase",
        "RBS Level 1": "rbs_level_1",
        "Risk maturity": "risk_maturity",
        "Risk class": "class_group",
    }
    segment_label = st.selectbox("Error segmentation", list(segment_options), key="error-segmentation")
    segment_errors = prediction_error_by_group(analysis, segment_options[segment_label])
    st.plotly_chart(prediction_error_chart(segment_errors, segment_label), width="stretch", config=PLOT_CONFIG)
    st.dataframe(
        segment_errors,
        width="stretch",
        hide_index=True,
        column_config={
            "expected_cost": st.column_config.NumberColumn(format=f"{currency_symbol}%+.0f"),
            "actual_cost": st.column_config.NumberColumn(format=f"{currency_symbol}%+.0f"),
            "mean_error": st.column_config.NumberColumn(format=f"{currency_symbol}%+.0f"),
            "mae": st.column_config.NumberColumn(format=f"{currency_symbol}%.0f"),
            "rmse": st.column_config.NumberColumn(format=f"{currency_symbol}%.0f"),
            "occurrence_rate": st.column_config.NumberColumn(format="percent"),
        },
    )

    st.markdown("#### Realised, retired and active disposition")
    disposition = (
        analysis.groupby(["status", "class_group"], as_index=False)
        .agg(risks=("risk_id", "size"), expected_cost=("expected_cost", "sum"), actual_cost=("actual_cost_impact", "sum"), contingency_drawn=("contingency_drawn", "sum"))
    )
    st.dataframe(
        disposition,
        width="stretch",
        hide_index=True,
        column_config={
            "expected_cost": st.column_config.NumberColumn(format=f"{currency_symbol}%+.0f"),
            "actual_cost": st.column_config.NumberColumn(format=f"{currency_symbol}%+.0f"),
            "contingency_drawn": st.column_config.NumberColumn(format=f"{currency_symbol}%.0f"),
        },
    )

    st.plotly_chart(leakage_chart(leakage_summary), width="stretch", config=PLOT_CONFIG)
    st.markdown("#### Late and emergent risks")
    st.dataframe(
        leakage_details,
        width="stretch",
        hide_index=True,
        column_config={
            "date_identified": st.column_config.DateColumn(format="YYYY-MM-DD"),
            "start_date_min": st.column_config.DateColumn(format="YYYY-MM-DD"),
            "expected_cost": st.column_config.NumberColumn(format=f"{currency_symbol}%+.0f"),
        },
    )

with quality_tab:
    st.subheader("Data quality and model readiness")
    counts = quality_summary.groupby("severity")["rows"].sum()
    quality_kpis = st.columns(4)
    quality_kpis[0].metric("Critical rows", f"{int(counts.get('Critical', 0)):,}")
    quality_kpis[1].metric("Warning rows", f"{int(counts.get('Warning', 0)):,}")
    quality_kpis[2].metric("Mapped fields", f"{detected}/{len(FIELD_LABELS)}")
    quality_kpis[3].metric("Activity links", _pct(analysis["schedule_activity_id"].notna().mean()))
    st.dataframe(quality_summary, width="stretch", hide_index=True)
    for name, detail in quality_details.items():
        with st.expander(f"{name} · {len(detail):,} shown"):
            st.dataframe(detail, width="stretch", hide_index=True)

with method_tab:
    st.subheader("Methodology, limits and governance")
    st.markdown(
        """
        <div class="method-grid">
          <div class="method-card"><b>Occurrence and severity</b><br><br>Inherent uncertainty is always sampled. Bernoulli represents a one-off event. Poisson represents repeat event counts over the exposure window. Beta-PERT samples cost, schedule and timing severity from minimum, most-likely and maximum inputs.</div>
          <div class="method-card"><b>Contingency decision lens</b><br><br>The simulation covers open and active risks only. Remaining contingency equals allocation less drawdown. Exhaustion probability is the share of simulated net impacts above that balance. Opportunities are negative cost impacts.</div>
          <div class="method-card"><b>Bayesian word signals</b><br><br>A beta-binomial model partially pools each repeated word toward the settled-risk base rate and reports 90% credible intervals. It is exploratory association, not causal attribution. A holdout test is not credible at this sample size; the separate RBS suggestion model uses cross-validation.</div>
          <div class="method-card"><b>Forecast calibration</b><br><br>Only settled contingent events with known Yes/No outcomes are used. Reliability bins, Brier score, bias, MAE and RMSE reveal whether probabilities and expected values were historically calibrated.</div>
          <div class="method-card"><b>RBS classification</b><br><br>The uploaded RBS remains authoritative. A cross-validated multinomial naïve Bayes model creates visible Level 1 suggestions for review; it never changes source classifications.</div>
          <div class="method-card"><b>QCSRA boundary</b><br><br>Risk windows and activity IDs make the register suitable as a risk-event input layer. This app does not propagate events through logic, calendars, resource constraints, critical paths, correlations or risk dependencies.</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.warning("Independent risks are assumed in the current Monte Carlo. Shared drivers and dependency IDs are displayed in the register but not statistically coupled; ignoring material positive correlation can understate tail exposure.")
    st.markdown(
        """
        #### Primary guidance used for the template

        - [Australian Government Guidance Note 3A — Probabilistic contingency estimation](https://investment.infrastructure.gov.au/sites/default/files/documents/guidance-note-3A-probabilistic-cost-estimation-v2.pdf)
        - [UK Infrastructure and Projects Authority — Cost Estimating Guidance](https://www.gov.uk/government/publications/cost-estimating-guidance/cost-estimating-guidance)
        - [HM Treasury Orange Book — Management of Risk](https://www.gov.uk/government/publications/orange-book/the-orange-book-management-of-risk-principles-and-concepts)
        - [ONS example risk-register headings](https://www.ons.gov.uk/aboutus/transparencyandgovernance/freedomofinformationfoi/riskregisterinformation)
        - [NumPy Poisson sampling reference](https://numpy.org/doc/stable/reference/random/generated/numpy.random.Generator.poisson.html)
        - [SciPy beta distribution reference](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.beta.html)

        The template is a practical synthesis, not a claim that one universal risk-register schema is mandated by these sources.
        """
    )
