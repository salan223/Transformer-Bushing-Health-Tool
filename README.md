# Transformer Bushing Health Tool (MVP)

A lightweight Streamlit dashboard that turns common bushing insulation test outputs into an explainable triage decision.

## What it does
Upload (or generate demo) test data and get:
- Decision: OK / WATCH / INVESTIGATE / REVIEW
- Key metrics and plots
- One-page engineering summary + downloadable report

## Inputs (CSV)
1) tanδ / capacitance history (multiple test dates)
2) Partial discharge (PD) pulses (PRPD-style: phase + apparent charge)

## Run locally
```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -U pip
python3 -m pip install streamlit pandas matplotlib
python3 -m streamlit run app.py

