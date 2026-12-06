# InfraPulse Policy Auditor

![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.36%2B-FF4B4B?logo=streamlit&logoColor=white)
![DPDP Act 2023 Compliant](https://img.shields.io/badge/DPDP%20Act%202023-Compliant-2ea043)
![CERT-In AI Security Guidelines](https://img.shields.io/badge/CERT--In%20AI%20Security-Nov%202026-1f6feb)

A production-ready Python & Streamlit application that audits Indian central-sector infrastructure and Union Budget CAPEX expenditure datasets to flag cost overruns, stalled projects, and unspent allocations, and automatically drafts a cabinet-ready Executive Policy Brief.

---

## Architecture

- **`src/fetch_real_budget.py`**: Live Union Budget 2026–27 `stat1.xlsx` downloader & parser (`indiabudget.gov.in`) converting official Actuals, BE, and RE figures into a schema-compatible CSV (`data/real_union_budget_2026_27.csv`).
- **`src/audit_engine.py`**: CAPEX variance & overrun detector computing `budget_utilization_pct`, `budget_variance_pct`, and `cost_overrun_pct`, flagging high-risk anomalies (`utilization < 75%`, `cost overrun > 15%`, or `delay >= 12 months`) to `output/flagged_anomalies.csv`.
- **`src/security_guard.py`**: CERT-In & DPDP Act 2023 compliance layer providing regex-based PII redaction (PAN, Aadhaar, phone numbers, bank accounts, titled names), an `AIRGAP_MODE` zero-egress firewall, and tamper-evident SHA-256 hash-chained logging (`output/audit_log.jsonl`).
- **`src/policy_agent.py`**: 2-agent pipeline (**Infrastructure & Procurement Auditor** + **Macro-Fiscal Policy Economist**) with deterministic offline fallback, generating `output/executive_policy_brief.md`.
- **`aibom.json`**: CERT-In AI Bill of Materials listing exact Python package versions and model configurations.
- **`app.py`**: Dark-mode Streamlit Executive Dashboard with CSV upload, ministry/sector filters, KPI cards, red-flag alerts, mode status pill, policy brief generation, and one-click downloads.

---

## Setup & Configuration

```bash
pip install -r requirements.txt
python src/fetch_real_budget.py
python src/audit_engine.py
python src/policy_agent.py
streamlit run app.py
```

### Dual-Mode `.env` Toggle (GroqCloud vs. Air-Gapped Ollama)

Copy `.env.example` to `.env` and choose your inference mode:

**Fast Cloud Mode (GroqCloud `llama-3.3-70b-versatile`)**
```ini
AIRGAP_MODE=false
LLM_BASE_URL=https://groq.com
LLM_MODEL=llama-3.3-70b-versatile
LLM_API_KEY=your_groq_api_key_here
```

**Air-Gapped Local Mode (Ollama `qwen2.5:7b`)**
```ini
AIRGAP_MODE=true
LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL=qwen2.5:7b
LLM_API_KEY=ollama
```
Without an API key, `policy_agent.py` automatically runs in deterministic offline mode.
