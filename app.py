import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import io
import base64

from src.sim_bushing_tand import make_tand_history
from src.sim_bushing_pd import make_pd_pulses
from src.metrics import tand_metrics, pd_metrics, score_bushing


# -------------------------
# Helpers
# -------------------------
def safe_read_csv(uploaded_file):
    """Read a Streamlit UploadedFile safely; return None if missing/empty."""
    if uploaded_file is None:
        return None
    try:
        uploaded_file.seek(0)
        df = pd.read_csv(uploaded_file)
        if df is None or df.shape[0] == 0 or df.shape[1] == 0:
            return None
        return df
    except pd.errors.EmptyDataError:
        return None
    except Exception as e:
        st.error(f"Could not read CSV: {e}")
        return None


def fig_to_base64_png(fig) -> str:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=180, bbox_inches="tight")
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")


def make_tand_fig(tand_df):
    fig, ax = plt.subplots()
    d = pd.to_datetime(tand_df["date"])

    ax.plot(d, tand_df["tand_pct"], marker="o")
    ax.set_xlabel("Date")
    ax.set_ylabel("tanδ (%)")
    ax.set_title("tanδ trend")

    # cleaner ticks
    ax.set_xticks(d)  # tick only at datapoints
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    fig.tight_layout()
    return fig


def make_prpd_fig(pd_df):
    fig, ax = plt.subplots()
    ax.scatter(pd_df["phase_deg"], pd_df["q_pc"], s=8, alpha=0.5)
    ax.set_xlabel("Phase (deg)")
    ax.set_ylabel("Apparent charge q (pC)")
    ax.set_title("PRPD-like plot (phase vs magnitude)")
    fig.tight_layout()
    return fig


def recommended_action(status: str):
    if status == "OK":
        return ("Continue routine monitoring", "Next scheduled interval (e.g., 12 months)")
    if status == "WATCH":
        return ("Increase monitoring / schedule earlier retest", "Retest in 3–6 months")
    if status == "INVESTIGATE":
        return ("Plan follow-up diagnostics + engineering review", "Follow-up within 2–6 weeks")
    return ("Data quality check / repeat measurement", "Repeat test ASAP (same visit if possible)")


# -------------------------
# App
# -------------------------
st.set_page_config(page_title="Bushing Health (tanδ + PD)", layout="wide")
st.title("Transformer Bushing Health Tool (MVP)")
st.caption("Inputs: tanδ/capacitance trend + partial discharge pulses → Output: OK / WATCH / INVESTIGATE / REVIEW")

# Ensure state keys exist
if "data_source" not in st.session_state:
    st.session_state["data_source"] = "Demo (generated)"

if "tand_df" not in st.session_state:
    st.session_state["tand_df"] = None

if "pd_df" not in st.session_state:
    st.session_state["pd_df"] = None


# -------------------------
# Sidebar
# -------------------------
with st.sidebar:
    st.header("Data source")

    def set_source_demo():
        st.session_state["data_source_choice"] = "Demo (generated)"

    def set_source_upload():
        st.session_state["data_source_choice"] = "Upload (CSV)"

    if "data_source_choice" not in st.session_state:
        st.session_state["data_source_choice"] = "Demo (generated)"
    st.radio(
        "Use",
        ["Demo (generated)", "Upload (CSV)"],
        key="data_source"
    )

    st.divider()
    st.header("Generate demo data")

    mode = st.selectbox("Condition mode", ["OK", "WATCH", "INVESTIGATE"], index=1)
    asset_id = st.text_input("Asset ID", "BUSHING_T1_H1")

    if st.button("Generate demo dataset"):
        st.session_state["tand_df"] = make_tand_history(asset_id=asset_id, n=8, mode=mode)
        st.session_state["pd_df"] = make_pd_pulses(asset_id=asset_id, mode=mode)

        # Force demo mode when you generate
        #st.session_state["data_source"] = "Demo (generated)"
        st.rerun()


st.divider()

# Make sure these variables exist even if user never uploads/generates
tand_df = None
pd_df = None

colA, colB = st.columns(2)

# -------------------------
# tanδ section
# -------------------------
with colA:
    st.subheader("tanδ / Capacitance trend")
    up_tand = st.file_uploader("Upload tanδ history CSV", type=["csv"], key="tand_up")

    if st.session_state["data_source"] == "Demo (generated)":
        tand_df = st.session_state.get("tand_df")
    else:
        tand_df = safe_read_csv(up_tand)

    if tand_df is None:
        st.info("Generate demo dataset (sidebar) or switch to Upload mode and upload tanδ CSV.")
    else:
        st.dataframe(tand_df, width="stretch")

        tm = tand_metrics(tand_df)

        m1, m2, m3 = st.columns(3)
        m1.metric("Current tanδ (%)", f"{tm['cur_tand_pct']:.3f}")
        m2.metric("tanδ slope (%/year)", f"{tm['tand_slope_pct_per_year']:.3f}")
        m3.metric("Cap drift (%)", f"{tm['cap_rel_change_pct']:.2f}")

        fig_tand_preview = make_tand_fig(tand_df)
        st.pyplot(fig_tand_preview)
        plt.close(fig_tand_preview)


# -------------------------
# PD section
# -------------------------
with colB:
    st.subheader("Partial Discharge (PD) pulses")
    up_pd = st.file_uploader("Upload PD pulses CSV", type=["csv"], key="pd_up")

    if st.session_state["data_source"] == "Demo (generated)":
        pd_df = st.session_state.get("pd_df")
    else:
        pd_df = safe_read_csv(up_pd)

    if pd_df is None:
        st.info("Generate demo dataset (sidebar) or switch to Upload mode and upload PD CSV.")
    else:
        st.dataframe(pd_df, width="stretch")

        pm = pd_metrics(pd_df)

        m1, m2, m3 = st.columns(3)
        m1.metric("q95 (pC)", f"{pm['q95_pc']:.1f}")
        m2.metric("Pulse rate (/s)", f"{pm['pulse_rate_per_s']:.0f}")
        m3.metric("Phase clustering (0–1)", f"{pm['phase_clustering_0to1']:.2f}")

        fig_pd_preview = make_prpd_fig(pd_df)
        st.pyplot(fig_pd_preview)
        plt.close(fig_pd_preview)


# -------------------------
# Decision + Report
# -------------------------
st.divider()
st.subheader("Decision / Summary")

if tand_df is not None and pd_df is not None:
    tm = tand_metrics(tand_df)
    pm = pd_metrics(pd_df)
    out = score_bushing(tm, pm)

    st.success(f"Status: {out['status']}  |  Overall score: {out['score_overall_0to100']:.1f}/100")

    c1, c2, c3 = st.columns(3)
    c1.metric("tanδ score", f"{out['score_tand_0to100']:.1f}/100")
    c2.metric("PD score", f"{out['score_pd_0to100']:.1f}/100")
    c3.metric("Tests / Pulses", f"{tm['n_tests']} tests / {pm['pulses']} pulses")

    st.subheader("Engineering Summary ")


    st.markdown(
        "Purpose: Convert routine **tanδ/capacitance** tests and **partial discharge (PD)** pulse data into a consistent "
        "maintenance triage recommendation (**OK / WATCH / INVESTIGATE / REVIEW**) to support safe, reliable station operation."
    )

    with st.expander("Background (what tanδ / capacitance / PD mean)"):
        st.markdown("**tanδ (loss factor)**")
        st.write(
        "- tanδ measures dielectric losses in insulation. A rising tanδ trend often correlates with aging, moisture ingress, contamination, or thermal deterioration."
        )

        st.markdown("**Capacitance trend**")
        st.write(
            "- Capacitance should stay relatively stable. Drift can indicate changes in insulation geometry/condition (or measurement setup differences), and is useful as a cross-check with tanδ."
        )

        st.markdown("**Partial Discharge (PD)**")
        st.write(
            "- PD is localized electrical activity inside insulation defects (voids, surface issues, sharp points). Higher **magnitude** and sustained **rate** can increase concern."
        )
        st.write(
            "- A PRPD-style plot (phase vs charge) helps show whether pulses cluster at certain phase angles (often meaningful for defect type)."
        )

    with st.expander("Assumptions + limitations (MVP)"):
        st.write(
            "- Assumes tanδ results are comparable across dates (same test method/test kV and proper temperature correction if applicable)."
        )
        st.write(
            "- PD pulses are assumed to come from a single test window and are cleaned for obvious noise; real field datasets may require additional filtering and instrument metadata."
        )
        st.write(
            "- Thresholds/scoring in this MVP are illustrative; real acceptance criteria depend on asset class, vendor guidance, station standards, and historical baselines."
        )

    with st.expander("Recommended follow-up (what an engineer would do next)"):
        st.write(
            "- Repeat tanδ/capacitance at the same test setup to confirm the trend (rule out setup/lead effects)."
        )
        st.write(
            "- If risk remains: consider DFR/FDS (dielectric frequency response), IR/thermal inspection, or targeted PD testing/location methods (depending on available tools)."
        )
        st.write(
            "- Escalate to engineering review if multiple indicators trend adverse (tanδ + cap drift + elevated PD)."
        )

        st.markdown(
        "Purpose: Convert routine **tanδ/capacitance** tests and **partial discharge (PD)** pulse data into a consistent "
        "maintenance triage recommendation (**OK / WATCH / INVESTIGATE / REVIEW**) to support safe, reliable station operation."
    )   

    

    action, timeframe = recommended_action(out["status"])

    left, right = st.columns([1.2, 1])

    with left:
        st.markdown("### Asset + Tests")
        asset_name = tand_df["asset_id"].iloc[0] if "asset_id" in tand_df.columns else "—"
        st.write(f"**Asset ID:** {asset_name}")
        st.write(f"**tanδ tests:** {tm['n_tests']} points  |  **Date range:** {tand_df['date'].min()} → {tand_df['date'].max()}")
        st.write(f"**PD pulses:** {pm['pulses']}  |  **Window:** ~{pm['duration_s']:.3f} s")

        st.markdown("### Recommendation")
        st.write(f"**Decision:** {out['status']}  (**Overall score:** {out['score_overall_0to100']:.1f}/100)")
        st.write(f"**Action:** {action}")
        st.write(f"**Timeframe:** {timeframe}")

        st.markdown("### Why (key signals)")
        for e in out["explanations"]:
            st.write(f"- {e}")

    with right:
        st.markdown("### Key Numbers")
        st.write(f"**tanδ (baseline → current):** {tm['base_tand_pct']:.3f}% → {tm['cur_tand_pct']:.3f}%")
        st.write(f"**tanδ slope:** {tm['tand_slope_pct_per_year']:.3f}%/year")
        st.write(f"**Capacitance drift:** {tm['cap_rel_change_pct']:.2f}%")
        st.write("---")
        st.write(f"**PD q95:** {pm['q95_pc']:.1f} pC")
        st.write(f"**PD pulse rate:** {pm['pulse_rate_per_s']:.0f} pulses/s")
        st.write(f"**Phase clustering:** {pm['phase_clustering_0to1']:.2f} (0–1)")

    st.markdown("---")

    # Figures for report export
    fig_tand = make_tand_fig(tand_df)
    fig_prpd = make_prpd_fig(pd_df)

    p1, p2 = st.columns(2)
    with p1:
        st.pyplot(fig_tand)
    with p2:
        st.pyplot(fig_prpd)

    b64_tand = fig_to_base64_png(fig_tand)
    b64_prpd = fig_to_base64_png(fig_prpd)
    plt.close(fig_tand)
    plt.close(fig_prpd)

    report_html = f"""
<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<title>Bushing Health Report - {asset_name}</title>
<style>
  body {{ font-family: Arial, sans-serif; margin: 24px; }}
  h1 {{ margin-bottom: 4px; }}
  .muted {{ color: #555; }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }}
  .card {{ border: 1px solid #ddd; border-radius: 10px; padding: 14px; }}
  .k {{ font-weight: 700; }}
  ul {{ margin-top: 6px; }}
  img {{ max-width: 100%; height: auto; border: 1px solid #eee; border-radius: 8px; }}
  table {{ border-collapse: collapse; width: 100%; }}
  td {{ padding: 6px 8px; border-bottom: 1px solid #eee; }}
</style>
</head>
<body>
  <h1>Transformer Bushing Health Report (MVP)</h1>
  <div class="muted">Generated from tanδ/capacitance trend + PD pulse list</div>

  <div class="grid" style="margin-top:16px;">
    <div class="card">
      <h2>Summary</h2>
      <table>
        <tr><td class="k">Asset</td><td>{asset_name}</td></tr>
        <tr><td class="k">Decision</td><td>{out["status"]} (Score {out["score_overall_0to100"]:.1f}/100)</td></tr>
        <tr><td class="k">Action</td><td>{action}</td></tr>
        <tr><td class="k">Timeframe</td><td>{timeframe}</td></tr>
      </table>

      <h3>Key Numbers</h3>
      <table>
        <tr><td class="k">tanδ baseline → current</td><td>{tm["base_tand_pct"]:.3f}% → {tm["cur_tand_pct"]:.3f}%</td></tr>
        <tr><td class="k">tanδ slope</td><td>{tm["tand_slope_pct_per_year"]:.3f}%/year</td></tr>
        <tr><td class="k">Cap drift</td><td>{tm["cap_rel_change_pct"]:.2f}%</td></tr>
        <tr><td class="k">PD q95</td><td>{pm["q95_pc"]:.1f} pC</td></tr>
        <tr><td class="k">PD pulse rate</td><td>{pm["pulse_rate_per_s"]:.0f} pulses/s</td></tr>
        <tr><td class="k">Phase clustering</td><td>{pm["phase_clustering_0to1"]:.2f}</td></tr>
      </table>

      <h3>Why</h3>
      <ul>
        {''.join([f"<li>{e}</li>" for e in out["explanations"]])}
      </ul>

      <div class="muted" style="margin-top:10px;">
        Note: MVP uses illustrative thresholds. Real acceptance criteria depend on test method, temperature correction, and utility standards.
      </div>
    </div>

    <div class="card">
      <h2>Plots</h2>
      <h3>tanδ Trend</h3>
      <img src="data:image/png;base64,{b64_tand}" />
      <h3 style="margin-top:14px;">PRPD-like (Phase vs Magnitude)</h3>
      <img src="data:image/png;base64,{b64_prpd}" />
    </div>
  </div>
</body>
</html>
"""

    st.download_button(
        "Download engineering report (HTML)",
        data=report_html.encode("utf-8"),
        file_name="bushing_health_report.html",
        mime="text/html",
    )
    st.caption("Tip: open the HTML and 'Print → Save as PDF' to create a PDF deliverable.")
else:
    st.info("Provide both tanδ history and PD pulses (generate demo data or upload CSVs) to get a decision.")
