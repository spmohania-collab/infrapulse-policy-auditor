# InfraPulse Policy Auditor

A production-ready Python & Streamlit application that audits Indian central-sector infrastructure and Union Budget CAPEX expenditure CSVs to flag cost overruns, stalled projects, and unspent allocations, and automatically drafts a cabinet-ready Executive Policy Brief.

## Architecture
- `data/sample_union_budget_capex.csv`: 20-row realistic dataset covering major central ministries and infrastructure schemes (Bharatmala, Railways DFC, BRO Border Roads, Jal Jeevan Mission, PMGSY-III, Smart Cities, Metro Rail, RDSS, BharatNet, etc.).
- `src/audit_engine.py`: Computes `budget_utilization_pct`, `budget_variance_pct`, and `cost_overrun_pct`, flags high-risk anomalies (`utilization < 75%`, `cost overrun > 15%`, or `delay >= 12 months`), and exports `output/flagged_anomalies.csv`.
- `src/policy_agent.py`: 2-agent pipeline (**Infrastructure & Procurement Auditor** + **Macro-Fiscal Policy Economist**) supporting OpenAI/Groq/Ollama-compatible endpoints via environment variables, with a deterministic offline fallback mode. Outputs `output/executive_policy_brief.md`.
- `app.py`: Dark-mode Streamlit executive dashboard with CSV upload, ministry/sector filters, KPI cards, red-flag alerts, policy brief generation, and one-click downloads.

## Setup & Usage
```bash
pip install -r requirements.txt
python src/audit_engine.py
python src/policy_agent.py
streamlit run app.py
```

### Optional LLM Configuration
Set environment variables to use an OpenAI, Groq, or Ollama-compatible endpoint:
```bash
set OPENAI_API_KEY=your_key_here
set OPENAI_BASE_URL=https://api.groq.com/openai/v1
set OPENAI_MODEL=llama-3.3-70b-versatile
```
Without `OPENAI_API_KEY`, `policy_agent.py` automatically runs in deterministic offline mode.
