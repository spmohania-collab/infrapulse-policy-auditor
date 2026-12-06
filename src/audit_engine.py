"""InfraPulse Policy Auditor — Core Audit Engine.

Reads Indian central-sector infrastructure & Union Budget CAPEX CSVs,
computes budget utilization, budget variance, and cost overrun metrics,
flags high-risk anomalies, and exports them to output/flagged_anomalies.csv.
"""

from __future__ import annotations

import csv
import os
from pathlib import Path
from typing import Optional

import pandas as pd

REQUIRED_COLUMNS = [
    "ministry",
    "scheme_name",
    "sector",
    "be_crore",
    "re_crore",
    "actual_spend_crore",
    "original_cost_crore",
    "revised_cost_crore",
    "delay_months",
    "bottleneck_notes",
]

NUMERIC_COLUMNS = [
    "be_crore",
    "re_crore",
    "actual_spend_crore",
    "original_cost_crore",
    "revised_cost_crore",
    "delay_months",
]

DEFAULT_INPUT_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_union_budget_capex.csv"
DEFAULT_OUTPUT_PATH = Path(__file__).resolve().parent.parent / "output" / "flagged_anomalies.csv"


def load_budget_csv(csv_path: str | Path) -> pd.DataFrame:
    """Load and validate a Union Budget / infrastructure CAPEX CSV file."""
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Input CSV not found: {path}")

    # Verify header with standard csv module first for strict schema validation
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if not header:
            raise ValueError(f"Input CSV is empty: {path}")
        missing = [col for col in REQUIRED_COLUMNS if col not in header]
        if missing:
            raise ValueError(f"Missing required columns: {', '.join(missing)}")

    df = pd.read_csv(path)
    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)

    return df


def compute_audit_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate utilization, variance, cost overrun percentages, and risk flags."""
    audited = df.copy()

    # Guard against division by zero
    be_safe = audited["be_crore"].replace(0, pd.NA)
    orig_safe = audited["original_cost_crore"].replace(0, pd.NA)

    audited["budget_utilization_pct"] = (
        (audited["actual_spend_crore"] / be_safe) * 100.0
    ).fillna(0.0).round(2)

    audited["budget_variance_pct"] = (
        ((audited["re_crore"] - audited["be_crore"]) / be_safe) * 100.0
    ).fillna(0.0).round(2)

    audited["cost_overrun_pct"] = (
        ((audited["revised_cost_crore"] - audited["original_cost_crore"]) / orig_safe) * 100.0
    ).fillna(0.0).round(2)

    # Risk flags
    audited["flag_under_utilization"] = audited["budget_utilization_pct"] < 75.0
    audited["flag_cost_overrun"] = audited["cost_overrun_pct"] > 15.0
    audited["flag_time_slippage"] = audited["delay_months"] >= 12

    audited["is_flagged"] = (
        audited["flag_under_utilization"]
        | audited["flag_cost_overrun"]
        | audited["flag_time_slippage"]
    )

    def _build_reasons(row: pd.Series) -> str:
        reasons = []
        if row["flag_under_utilization"]:
            reasons.append(f"Under-utilization ({row['budget_utilization_pct']:.1f}% < 75%)")
        if row["flag_cost_overrun"]:
            reasons.append(f"Cost overrun ({row['cost_overrun_pct']:.1f}% > 15%)")
        if row["flag_time_slippage"]:
            reasons.append(f"Time slippage ({int(row['delay_months'])}m >= 12m)")
        return "; ".join(reasons)

    audited["risk_flags"] = audited.apply(_build_reasons, axis=1)
    return audited


def run_audit(
    input_csv: str | Path = DEFAULT_INPUT_PATH,
    output_csv: str | Path = DEFAULT_OUTPUT_PATH,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run the full audit pipeline and export flagged anomalies to CSV."""
    df = load_budget_csv(input_csv)
    audited_df = compute_audit_metrics(df)
    flagged_df = audited_df[audited_df["is_flagged"]].copy()

    out_path = Path(output_csv)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    flagged_df.to_csv(out_path, index=False, encoding="utf-8")

    return audited_df, flagged_df


if __name__ == "__main__":
    input_path = os.getenv("INFRAPULSE_INPUT_CSV", str(DEFAULT_INPUT_PATH))
    output_path = os.getenv("INFRAPULSE_OUTPUT_CSV", str(DEFAULT_OUTPUT_PATH))
    all_rows, anomalies = run_audit(input_path, output_path)
    print(
        f"Audit complete: {len(all_rows)} schemes processed, "
        f"{len(anomalies)} high-risk anomalies exported to {output_path}"
    )
