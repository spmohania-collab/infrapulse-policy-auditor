"""InfraPulse Policy Auditor — Real Union Budget 2026-27 Fetcher.

Downloads the official Government of India Union Budget 2026-27 Expenditure
Profile Excel (https://www.indiabudget.gov.in/doc/eb/stat1.xlsx) into
data/raw_union_budget_stat1.xlsx and converts it into a clean, schema-compatible
CSV at data/real_union_budget_2026_27.csv.
"""

from __future__ import annotations

import re
import urllib.request
from pathlib import Path

import pandas as pd

STAT1_URL = "https://www.indiabudget.gov.in/doc/eb/stat1.xlsx"
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_XLSX_PATH = BASE_DIR / "data" / "raw_union_budget_stat1.xlsx"
REAL_CSV_PATH = BASE_DIR / "data" / "real_union_budget_2026_27.csv"


def download_stat1(url: str = STAT1_URL, dest: Path = RAW_XLSX_PATH) -> Path:
    """Download the official Union Budget Expenditure Profile Excel."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        dest.write_bytes(resp.read())
    return dest


def _to_float(val) -> float:
    """Safely parse numeric cells from Union Budget Excel."""
    if pd.isna(val):
        return 0.0
    s = str(val).replace(",", "").strip()
    if s in {"", "-", "...", "NA", "N/A"}:
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def parse_stat1_to_csv(
    xlsx_path: Path = RAW_XLSX_PATH,
    csv_path: Path = REAL_CSV_PATH,
) -> pd.DataFrame:
    """Parse stat1.xlsx ministry/head rows into InfraPulse schema-compatible CSV."""
    df_raw = pd.read_excel(xlsx_path, sheet_name=0, header=None, engine="openpyxl")

    records = []
    for _, row in df_raw.iterrows():
        cells = [row.iloc[i] if i < len(row) else None for i in range(len(row))]
        non_null = [c for c in cells if pd.notna(c) and str(c).strip() != ""]
        if len(non_null) < 5:
            continue

        # Identify rows that have a text head/ministry followed by numeric budget columns
        text_parts = [str(c).strip() for c in cells[:3] if pd.notna(c) and not re.match(r"^-?[\d,\.]+$", str(c).strip())]
        if not text_parts:
            continue
        head_name = " - ".join(text_parts)
        lower_head = head_name.lower()
        if any(skip in lower_head for skip in ["particulars", "actuals", "budget estimates", "revised estimates", "grand total", "total", "in crore", "statement"]):
            continue

        nums = [_to_float(c) for c in cells if pd.notna(c) and re.match(r"^-?[\d,\.]+$", str(c).replace(",", "").strip())]
        if len(nums) < 4:
            continue

        # Typical Statement 1 columns: Actuals 2024-25, BE 2025-26, RE 2025-26, BE 2026-27
        actual_24_25 = nums[-4]
        be_25_26 = nums[-3]
        re_25_26 = nums[-2]
        be_26_27 = nums[-1]

        if be_25_26 <= 0 and be_26_27 <= 0:
            continue

        be_val = be_25_26 if be_25_26 > 0 else be_26_27
        re_val = re_25_26 if re_25_26 > 0 else be_val
        actual_val = actual_24_25 if actual_24_25 > 0 else re_val

        # Map into InfraPulse schema
        orig_cost = be_val
        rev_cost = be_26_27 if be_26_27 > 0 else re_val
        util_pct = (actual_val / be_val * 100.0) if be_val > 0 else 100.0
        delay_m = 12 if util_pct < 75.0 else (6 if rev_cost > orig_cost * 1.15 else 0)

        records.append(
            {
                "ministry": head_name[:80],
                "scheme_name": f"{head_name[:60]} (Union Budget 2026-27)",
                "sector": "Union Budget Expenditure",
                "be_crore": round(be_val, 2),
                "re_crore": round(re_val, 2),
                "actual_spend_crore": round(actual_val, 2),
                "original_cost_crore": round(orig_cost, 2),
                "revised_cost_crore": round(rev_cost, 2),
                "delay_months": delay_m,
                "bottleneck_notes": (
                    f"Official Union Budget Stat1: Actuals 24-25={actual_24_25:,.2f} Cr, "
                    f"BE 25-26={be_25_26:,.2f} Cr, RE 25-26={re_25_26:,.2f} Cr, BE 26-27={be_26_27:,.2f} Cr"
                ),
            }
        )

    out_df = pd.DataFrame(records)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(csv_path, index=False, encoding="utf-8")
    return out_df


if __name__ == "__main__":
    xlsx = download_stat1()
    df_out = parse_stat1_to_csv(xlsx, REAL_CSV_PATH)
    print(f"Downloaded {xlsx} and parsed {len(df_out)} rows -> {REAL_CSV_PATH}")
