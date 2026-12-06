"""InfraPulse Policy Auditor — 2-Agent Policy Brief Pipeline.

Reads output/flagged_anomalies.csv and runs:
  1. Agent 1 (Infrastructure & Procurement Auditor): Diagnoses operational bottlenecks.
  2. Agent 2 (Macro-Fiscal Policy Economist): Evaluates fiscal drag and drafts a
     cabinet-ready Executive Policy Brief in Markdown (output/executive_policy_brief.md).

Supports OpenAI / Groq / Ollama-compatible endpoints via environment variables:
  - OPENAI_API_KEY
  - OPENAI_BASE_URL (optional, e.g. https://api.groq.com/openai/v1 or http://localhost:11434/v1)
  - OPENAI_MODEL (optional, defaults to gpt-4o-mini)

Automatically falls back to a deterministic offline mode when no API key is configured
or when the remote endpoint is unreachable.
"""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd

try:
    from src.security_guard import (
        DEFAULT_AUDIT_LOG_PATH,
        append_audit_log,
        redact_dataframe,
        validate_egress_url,
    )
except ImportError:
    from security_guard import (
        DEFAULT_AUDIT_LOG_PATH,
        append_audit_log,
        redact_dataframe,
        validate_egress_url,
    )

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

DEFAULT_ANOMALIES_PATH = Path(__file__).resolve().parent.parent / "output" / "flagged_anomalies.csv"
DEFAULT_BRIEF_PATH = Path(__file__).resolve().parent.parent / "output" / "executive_policy_brief.md"


def _get_llm_client():
    """Return an OpenAI-compatible client if an API key is configured, else None."""
    api_key = (os.getenv("LLM_API_KEY", "") or os.getenv("OPENAI_API_KEY", "")).strip()
    if not api_key:
        return None
    try:
        from openai import OpenAI
    except ImportError:
        return None

    base_url = (os.getenv("LLM_BASE_URL", "") or os.getenv("OPENAI_BASE_URL", "")).strip() or None
    if base_url and base_url.rstrip("/") == "https://groq.com":
        base_url = "https://api.groq.com/openai/v1"
    return OpenAI(api_key=api_key, base_url=base_url)


def _call_llm(client, system_prompt: str, user_prompt: str) -> str:
    """Invoke chat completions on the configured OpenAI-compatible endpoint."""
    model = (os.getenv("LLM_MODEL", "") or os.getenv("OPENAI_MODEL", "llama-3.3-70b-versatile")).strip()
    response = client.chat.completions.create(
        model=model,
        temperature=0.2,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    return response.choices[0].message.content.strip()


def _offline_procurement_auditor(df: pd.DataFrame) -> str:
    """Deterministic Agent 1 fallback: diagnose operational & procurement bottlenecks."""
    if df.empty:
        return "No flagged anomalies were detected; all audited schemes are within threshold."

    categories = {
        "Land Acquisition & RoW": ["land", "right-of-way", "row", "r&r", "rehabilitation"],
        "Clearances & Utility Shifting": ["clearance", "forest", "crz", "utility", "environmental"],
        "Tender, Vendor & Contract Variation": ["tender", "vendor", "contract", "variation", "bid", "ppp", "concessionaire"],
        "SNA / PFMS & State Fund Flow": ["sna", "pfms", "state", "matching share", "disbursement"],
        "Engineering, Geological & Supply Chain": ["tunnel", "geological", "steel", "rolling stock", "landslide", "rig", "aggregate"],
    }

    lines = ["### Operational & Procurement Bottleneck Diagnosis (Agent 1)"]
    for cat, keywords in categories.items():
        matched = df[
            df["bottleneck_notes"].str.lower().apply(
                lambda note: any(kw in str(note) for kw in keywords)
            )
        ]
        if not matched.empty:
            schemes = ", ".join(matched["scheme_name"].head(4).tolist())
            lines.append(f"- **{cat}** ({len(matched)} schemes): {schemes}")

    top_delayed = df.sort_values("delay_months", ascending=False).head(3)
    lines.append("\n**Most Severe Time Slippages:**")
    for _, row in top_delayed.iterrows():
        lines.append(
            f"- {row['scheme_name']} ({row['ministry']}): "
            f"{int(row['delay_months'])} months delay | {row['bottleneck_notes']}"
        )

    return "\n".join(lines)


def _offline_macro_economist(df: pd.DataFrame, auditor_diagnosis: str) -> str:
    """Deterministic Agent 2 fallback: draft cabinet-ready Executive Policy Brief."""
    today = datetime.now().strftime("%d %B %Y")
    if df.empty:
        return (
            f"# Executive Policy Brief: Union Budget CAPEX Audit\n"
            f"**Date:** {today} | **Mode:** Offline Deterministic Audit\n\n"
            "All audited central-sector schemes are operating within utilization, cost, and schedule thresholds.\n"
        )

    total_be = df["be_crore"].sum()
    total_actual = df["actual_spend_crore"].sum()
    unspent = max(total_be - total_actual, 0.0)
    avg_overrun = df["cost_overrun_pct"].mean()
    avg_util = df["budget_utilization_pct"].mean()

    under_util_df = df[df["budget_utilization_pct"] < 75.0].sort_values("budget_utilization_pct")
    overrun_df = df[df["cost_overrun_pct"] > 15.0].sort_values("cost_overrun_pct", ascending=False)

    reallocate_from = (
        ", ".join(under_util_df["scheme_name"].head(3).tolist())
        if not under_util_df.empty
        else "Under-utilized SNA/PFMS accounts"
    )
    reallocate_to = (
        ", ".join(
            df[df["budget_utilization_pct"] >= 85.0]["scheme_name"].head(3).tolist()
        )
        or "High-absorbing NHAI/Railways corridors"
    )

    brief = f"""# Executive Policy Brief: Central-Sector CAPEX & Infrastructure Audit

**Date:** {today}  
**Prepared For:** Cabinet Secretariat & Ministry of Finance (Department of Expenditure)  
**Scope:** {len(df)} High-Risk Flagged Central Schemes (Offline Deterministic Mode)

---

## 1. Macro-Fiscal Snapshot & Fiscal Drag
- **Total Budget Estimate (BE) in Flagged Schemes:** ₹{total_be:,.2f} Crore
- **Total Actual Spend:** ₹{total_actual:,.2f} Crore (Average Utilization: **{avg_util:.1f}%**)
- **Unspent / Absorptive Capacity Gap:** ₹{unspent:,.2f} Crore
- **Average Cost Overrun Across Flagged Schemes:** **{avg_overrun:.1f}%**

Unspent allocations parked in Single Nodal Agency (SNA) accounts and stalled brownfield corridors create a dual macro-fiscal drag: crowding out high-multiplier capital formation while locking up sovereign borrowing headroom.

---

## 2. Procurement & Execution Diagnosis
{auditor_diagnosis}

---

## 3. Top Cost Overrun & Slippage Risks
"""
    for _, row in overrun_df.head(5).iterrows():
        brief += (
            f"- **{row['scheme_name']}** ({row['ministry']}): "
            f"+{row['cost_overrun_pct']:.1f}% cost overrun "
            f"(₹{row['original_cost_crore']:,.0f} Cr → ₹{row['revised_cost_crore']:,.0f} Cr), "
            f"{int(row['delay_months'])} months delay.\n"
        )

    brief += f"""
---

## 4. Cabinet-Ready Fund Reallocation & Action Plan
1. **Q3/Q4 Re-appropriation (SNA Sweep):** Reallocate up to 15–20% of unspent Q3 balances from chronically under-utilizing schemes ({reallocate_from}) toward shovel-ready, high-absorption corridors ({reallocate_to}).
2. **PM GatiShakti Pre-Tender Gate:** Mandate 90% RoW, forest, and utility-shifting clearances before financial bid opening to curb post-award contract variations.
3. **Milestone-Linked Releases:** Transition remaining SNA/PFMS disbursements to verified physical-milestone tranches with automated 60-day clawback triggers.
"""
    return brief


def generate_policy_brief(
    anomalies_csv: str | Path = DEFAULT_ANOMALIES_PATH,
    output_md: str | Path = DEFAULT_BRIEF_PATH,
) -> tuple[str, str]:
    """Run the 2-agent pipeline and write the Executive Policy Brief Markdown."""
    anomalies_path = Path(anomalies_csv)
    if not anomalies_path.exists():
        raise FileNotFoundError(f"Flagged anomalies CSV not found: {anomalies_path}")

    df = pd.read_csv(anomalies_path)
    client = _get_llm_client()
    mode = "offline"
    model_id = "offline-deterministic-v1"

    if client is not None and not df.empty:
        try:
            sanitized_df = redact_dataframe(df)
            validate_egress_url(os.getenv("LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL"))
            summary_csv = sanitized_df[
                [
                    "ministry",
                    "scheme_name",
                    "sector",
                    "be_crore",
                    "actual_spend_crore",
                    "budget_utilization_pct",
                    "cost_overrun_pct",
                    "delay_months",
                    "bottleneck_notes",
                ]
            ].to_csv(index=False)

            auditor_prompt = (
                "Analyze the following flagged Indian central-sector infrastructure schemes "
                "and group the operational bottlenecks into tender delays, land acquisition, "
                "utility shifting, SNA/PFMS fund flow, and contract variations:\n\n"
                f"{summary_csv}"
            )
            auditor_diagnosis = _call_llm(
                client,
                "You are Agent 1: Infrastructure & Procurement Auditor for the Government of India.",
                auditor_prompt,
            )

            economist_prompt = (
                "Using the procurement audit below and the flagged CAPEX data, evaluate macro-fiscal "
                "drag and draft a crisp, cabinet-ready Executive Policy Brief in Markdown with concrete "
                "fund-reallocation recommendations:\n\n"
                f"AUDIT DIAGNOSIS:\n{auditor_diagnosis}\n\nDATA:\n{summary_csv}"
            )
            brief_md = _call_llm(
                client,
                "You are Agent 2: Macro-Fiscal Policy Economist advising the Ministry of Finance.",
                economist_prompt,
            )
            mode = "llm"
            model_id = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
        except Exception:
            auditor_diagnosis = _offline_procurement_auditor(df)
            brief_md = _offline_macro_economist(df, auditor_diagnosis)
    else:
        auditor_diagnosis = _offline_procurement_auditor(df)
        brief_md = _offline_macro_economist(df, auditor_diagnosis)

    out_path = Path(output_md)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(brief_md, encoding="utf-8")
    append_audit_log(
        input_file=anomalies_path,
        flagged_count=len(df),
        model_id=model_id,
        mode=mode,
        log_path=DEFAULT_AUDIT_LOG_PATH,
    )
    return brief_md, mode


if __name__ == "__main__":
    anomalies_in = os.getenv("INFRAPULSE_ANOMALIES_CSV", str(DEFAULT_ANOMALIES_PATH))
    brief_out = os.getenv("INFRAPULSE_BRIEF_MD", str(DEFAULT_BRIEF_PATH))
    _, used_mode = generate_policy_brief(anomalies_in, brief_out)
    print(f"Policy brief generated ({used_mode} mode) -> {brief_out}")
