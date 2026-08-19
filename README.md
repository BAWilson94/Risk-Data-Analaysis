# Infrastructure Risk Intelligence

A Streamlit proof of concept for exploratory analysis of a single major-infrastructure project risk register. It compares probability-weighted and simulated risk exposure with contingency allocation, drawdown and realised cost, while keeping pre-treatment inherent exposure separate from the residual position used for current decisions.

The visual language follows the companion Schedule Data Analysis and Cost Data Analysis apps: dark navy canvas, teal signals, amber/coral exceptions, executive KPI cards, a Director's readout and drill-down tabs.

## What is included

- An upload-ready, synthetic 50-risk Excel register in `sample_data/major_infrastructure_risk_register.xlsx`.
- Interactive RBS hierarchy from three supplied RBS levels; source classifications remain authoritative.
- Separate inherent-uncertainty and contingent-event analysis.
- Bernoulli one-off occurrence, Poisson repeat-event frequency and Beta-PERT severity/timing.
- Time-phased Monte Carlo cost exposure, P50/P80/P90, exceedance curve and probability of exhausting remaining contingency.
- Phase-level cost and criticality-weighted schedule exposure.
- Forecast calibration, Brier score, bias, MAE and RMSE on settled outcomes.
- Bayesian beta-binomial word signals with credible intervals and minimum sample thresholds.
- Cross-validated, auditable NLP suggestions for RBS Level 1; no automatic recategorisation.
- Risk concentration, materiality screening, realised/retired outcomes, phase leakage and data-quality checks.

## Important modelling boundary

This is not a full QCSRA. The register supplies risk-to-activity IDs, uncertain risk windows and schedule-impact ranges, but the app does not ingest or propagate through an activity logic network, calendars, constraints, resources or critical paths. It also assumes statistical independence: dependency IDs are retained for audit but are not converted into correlations or conditional events.

Poisson and PERT are deliberately not treated as competing probability choices. Poisson samples the number of repeat events in an exposure interval; Beta-PERT samples the uncertain magnitude and timing of an event. A one-off contingent event uses Bernoulli probability.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Run the tests with:

```bash
python -m unittest discover -s tests -v
```

## Deploy to Streamlit Community Cloud

1. Push this folder to a GitHub repository.
2. In Streamlit Community Cloud, create an app from the repository and set the entry point to `app.py`.
3. Use a current supported Python version and install from `requirements.txt`.
4. Do not add database or object-storage credentials for this proof of concept. Uploaded workbook bytes are processed in the Streamlit session and are not written by the application.

Streamlit session processing is not by itself a production data-governance control. Before using commercial or security-sensitive registers, confirm hosting region, access controls, logging, upload limits, malware controls, retention behaviour and organisational approvals.

## Input workbook

Use the `Risk Register` sheet and preserve the template headers. The workbook also contains:

- `Register Summary` — formula-driven checks and phase comparison.
- `Phase Dates` — reference project windows.
- `Data Dictionary` — field definitions, types and examples.
- `Sources` — primary guidance and technical references.

The expected residual cost columns in Excel are transparent checks only. The application recomputes expected values and Monte Carlo outputs from the source inputs.

## Primary sources

- [Australian Government Guidance Note 3A — Probabilistic contingency estimation](https://investment.infrastructure.gov.au/sites/default/files/documents/guidance-note-3A-probabilistic-cost-estimation-v2.pdf)
- [UK Infrastructure and Projects Authority — Cost Estimating Guidance](https://www.gov.uk/government/publications/cost-estimating-guidance/cost-estimating-guidance)
- [HM Treasury Orange Book — Management of Risk](https://www.gov.uk/government/publications/orange-book/the-orange-book-management-of-risk-principles-and-concepts)
- [ONS example risk-register headings](https://www.ons.gov.uk/aboutus/transparencyandgovernance/freedomofinformationfoi/riskregisterinformation)
- [NumPy Poisson sampling](https://numpy.org/doc/stable/reference/random/generated/numpy.random.Generator.poisson.html)
- [SciPy beta distribution](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.beta.html)

The workbook structure is a practical synthesis of these sources, not a claim that they mandate one universal register schema.
