from __future__ import annotations

from io import BytesIO

import numpy as np
import pandas as pd

from .schema import DATE_FIELDS, FIELD_LABELS, NUMERIC_FIELDS, TEXT_FIELDS, header_row_score


def excel_sheet_names(file_bytes: bytes) -> list[str]:
    with pd.ExcelFile(BytesIO(file_bytes)) as workbook:
        return list(workbook.sheet_names)


def detect_header_candidates(file_bytes: bytes, sheet_name: str, scan_rows: int = 20) -> list[dict[str, object]]:
    preview = pd.read_excel(BytesIO(file_bytes), sheet_name=sheet_name, header=None, nrows=scan_rows)
    candidates: list[dict[str, object]] = []
    for row_number, row in preview.iterrows():
        values = [value for value in row.tolist() if pd.notna(value) and str(value).strip()]
        if not values:
            continue
        sample = " | ".join(str(value).strip() for value in values[:4])
        candidates.append({"row": int(row_number), "score": header_row_score(values), "sample": sample[:140]})
    candidates.sort(key=lambda item: (float(item["score"]), -int(item["row"])), reverse=True)
    return candidates[:8] or [{"row": 0, "score": 0.0, "sample": "First row"}]


def read_risk_sheet(file_bytes: bytes, sheet_name: str, header_row: int) -> pd.DataFrame:
    frame = pd.read_excel(BytesIO(file_bytes), sheet_name=sheet_name, header=header_row)
    frame = frame.dropna(axis=0, how="all").dropna(axis=1, how="all")
    columns: list[str] = []
    seen: dict[str, int] = {}
    for column in frame.columns:
        base = str(column).strip() or "Unnamed"
        count = seen.get(base, 0)
        seen[base] = count + 1
        columns.append(base if count == 0 else f"{base} [{count + 1}]")
    frame.columns = columns
    return frame.reset_index(drop=True)


def _parse_numeric(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    text = series.astype("string").str.strip()
    text = text.str.replace(r"^\((.*)\)$", r"-\1", regex=True)
    text = text.str.replace(r"[$£€¥,\s]", "", regex=True)
    text = text.str.replace(r"(?i)^(?:n/?a|none|null|-|—)$", "", regex=True)
    return pd.to_numeric(text, errors="coerce")


def _parse_probability(series: pd.Series) -> pd.Series:
    percent = series.astype("string").str.contains("%", na=False)
    values = _parse_numeric(series.astype("string").str.replace("%", "", regex=False))
    values = values.where(~percent, values / 100.0)
    if len(values.dropna()) and float(values.dropna().abs().quantile(0.75)) > 1.5:
        values = values / 100.0
    return values


def normalise_risk_data(raw: pd.DataFrame, mapping: dict[str, str | None]) -> pd.DataFrame:
    result = pd.DataFrame(index=raw.index)
    for field in FIELD_LABELS:
        source = mapping.get(field)
        result[field] = raw[source] if source and source in raw.columns else pd.NA

    for field in TEXT_FIELDS:
        result[field] = result[field].astype("string").str.strip().replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})

    for field in NUMERIC_FIELDS:
        result[field] = _parse_numeric(result[field])
    for field in {"inherent_probability", "residual_probability"}:
        result[field] = _parse_probability(result[field])
    for field in DATE_FIELDS:
        result[field] = pd.to_datetime(result[field], errors="coerce", dayfirst=True)

    result["risk_class"] = result["risk_class"].fillna("Contingent Event").str.title()
    result["direction"] = result["direction"].fillna("Threat").str.title()
    result["status"] = result["status"].fillna("Unknown")
    result["occurred"] = result["occurred"].fillna("Unknown").str.title()
    result["occurrence_model"] = result["occurrence_model"].fillna("Bernoulli").str.title()
    result["was_emergent"] = result["was_emergent"].fillna("No").str.title()
    for field in ("rbs_level_1", "rbs_level_2", "rbs_level_3", "project_phase"):
        result[field] = result[field].fillna("Unspecified")
    result["risk_id"] = result["risk_id"].fillna("")
    result["risk_title"] = result["risk_title"].fillna("Unnamed risk")
    result["risk_description"] = result["risk_description"].fillna(result["risk_title"])
    result["risk_maturity"] = result["risk_maturity"].clip(lower=1, upper=5)
    result["criticality_weight"] = result["criticality_weight"].fillna(0.5).clip(lower=0, upper=1)
    for field in ("contingency_allocation", "actual_cost_impact", "contingency_drawn"):
        result[field] = result[field].fillna(0.0)

    mapped_columns = {source for source in mapping.values() if source}
    for column in raw.columns:
        if column not in mapped_columns:
            result[f"source__{column}"] = raw[column]
    result.attrs["mapped_fields"] = {field: source for field, source in mapping.items() if source}
    return result.reset_index(drop=True)
