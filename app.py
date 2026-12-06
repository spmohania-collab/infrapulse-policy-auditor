"""InfraPulse Policy Auditor — Executive Streamlit Dashboard."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from src.audit_engine import DEFAULT_INPUT_PATH, DEFAULT_OUTPUT_PATH, run_audit
from src.policy_agent import DEFAULT_BRIEF_PATH, generate_policy_brief

st.set_page_config(
    page_title="InfraPulse Policy Auditor",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Dark-mode executive styling
st.markdown(
    """
    <style>
    .stApp { background-color: #0e1117; color: #e6edf3; }
    [data-testid="stMetric"] {
        background-color: #161b22;
        border: 1px solid #30363d;
        border-radius: 10px;
        padding: 14px 18px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("🏛️ InfraPulse Policy Auditor")
st.caption(
    "Central-Sector Infrastructure & Union Budget CAPEX Anomaly Detector + 2-Agent Policy Brief Generator"
)

airgap_active = os.getenv("AIRGAP_MODE", "false").strip().lower() in {"1", "true", "yes"}
if airgap_active:
    st.markdown(
        '<span style="background-color:#1f3a2e;color:#3fb950;padding:4px 12px;'
        'border-radius:999px;font-size:0.85rem;font-weight:600;border:1px solid #2ea043;">'
        '🔒 Air-Gapped Local Mode</span>',
        unsafe_allow_html=True,
    )
else:
    st.markdown(
        '<span style="background-color:#1c2d42;color:#58a6ff;padding:4px 12px;'
        'border-radius:999px;font-size:0.85rem;font-weight:600;border:1px solid #388bfd;">'
        '⚡ Groq Cloud Mode</span>',
        unsafe_allow_html=True,
    )

with st.sidebar:
    st.header("Data Source")
    uploaded_file = st.file_uploader("Upload Union Budget / CAPEX CSV", type=["csv"])
    use_sample = st.button("Load Default Sample CSV", use_container_width=True)

    if uploaded_file is not None:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
            tmp.write(uploaded_file.getvalue())
            active_csv_path = Path(tmp.name)
        st.success(f"Loaded: {uploaded_file.name}")
    else:
        active_csv_path = DEFAULT_INPUT_PATH
        if use_sample:
            st.info("Using sample_union_budget_capex.csv")

try:
    audited_df, flagged_df = run_audit(active_csv_path, DEFAULT_OUTPUT_PATH)
except Exception as exc:
    st.error(f"Failed to audit CSV: {exc}")
    st.stop()

with st.sidebar:
    st.header("Filters")
    ministries = sorted(audited_df["ministry"].dropna().unique().tolist())
    sectors = sorted(audited_df["sector"].dropna().unique().tolist())
    selected_ministries = st.multiselect("Ministry", ministries, default=ministries)
    selected_sectors = st.multiselect("Sector", sectors, default=sectors)

filtered_df = audited_df[
    audited_df["ministry"].isin(selected_ministries)
    & audited_df["sector"].isin(selected_sectors)
]
filtered_flagged = filtered_df[filtered_df["is_flagged"]]

# KPI Cards
col1, col2, col3, col4 = st.columns(4)
col1.metric("Total BE (₹ Cr)", f"₹{filtered_df['be_crore'].sum():,.0f}")
col2.metric("Total Actual Spend (₹ Cr)", f"₹{filtered_df['actual_spend_crore'].sum():,.0f}")
avg_overrun = filtered_df["cost_overrun_pct"].mean() if not filtered_df.empty else 0.0
col3.metric("Avg Cost Overrun %", f"{avg_overrun:.1f}%")
col4.metric("Flagged Schemes", f"{len(filtered_flagged)} / {len(filtered_df)}")

st.divider()

# Red-Flag Alerts
st.subheader("🚨 Red-Flagged High-Risk Schemes")
if filtered_flagged.empty:
    st.success("No schemes triggered risk thresholds under current filters.")
else:
    display_cols = [
        "ministry",
        "scheme_name",
        "sector",
        "be_crore",
        "actual_spend_crore",
        "budget_utilization_pct",
        "cost_overrun_pct",
        "delay_months",
        "risk_flags",
        "bottleneck_notes",
    ]
    st.dataframe(filtered_flagged[display_cols], use_container_width=True, hide_index=True)

st.divider()

# 2-Agent Policy Brief Generator
st.subheader("📑 2-Agent Executive Policy Brief")
if st.button("Generate Executive Policy Brief", type="primary"):
    with st.spinner("Running Procurement Auditor & Macro-Fiscal Economist agents..."):
        brief_md, mode = generate_policy_brief(DEFAULT_OUTPUT_PATH, DEFAULT_BRIEF_PATH)
        st.session_state["brief_md"] = brief_md
        st.session_state["brief_mode"] = mode

if "brief_md" in st.session_state:
    st.caption(f"Generated in **{st.session_state['brief_mode']}** mode")
    st.markdown(st.session_state["brief_md"])

st.divider()

# Downloads
dl_col1, dl_col2 = st.columns(2)
with dl_col1:
    st.download_button(
        label="⬇️ Download flagged_anomalies.csv",
        data=flagged_df.to_csv(index=False).encode("utf-8"),
        file_name="flagged_anomalies.csv",
        mime="text/csv",
        use_container_width=True,
    )

with dl_col2:
    brief_bytes = (
        st.session_state["brief_md"].encode("utf-8")
        if "brief_md" in st.session_state
        else (DEFAULT_BRIEF_PATH.read_text(encoding="utf-8").encode("utf-8") if DEFAULT_BRIEF_PATH.exists() else b"")
    )
    st.download_button(
        label="⬇️ Download executive_policy_brief.md",
        data=brief_bytes,
        file_name="executive_policy_brief.md",
        mime="text/markdown",
        disabled=len(brief_bytes) == 0,
        use_container_width=True,
    )
