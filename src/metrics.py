import numpy as np
import pandas as pd

def tand_metrics(df_hist: pd.DataFrame):
    """
    Compute baseline, current, trend slope for tanδ and capacitance.
    Assumes columns: date,tand_pct,cap_pf
    """
    df = df_hist.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)

    # Use first 2 as baseline (demo)
    base = df.head(2)
    base_tand = float(base["tand_pct"].median())
    base_cap  = float(base["cap_pf"].median())

    cur_tand = float(df["tand_pct"].iloc[-1])
    cur_cap  = float(df["cap_pf"].iloc[-1])

    # slope per year via linear fit
    t_days = (df["date"] - df["date"].iloc[0]).dt.days.values.astype(float)
    t_year = t_days / 365.0
    tand = df["tand_pct"].values.astype(float)
    cap  = df["cap_pf"].values.astype(float)

    slope_tand = float(np.polyfit(t_year, tand, 1)[0]) if len(df) >= 2 else 0.0
    slope_cap  = float(np.polyfit(t_year, cap, 1)[0]) if len(df) >= 2 else 0.0

    tand_change = cur_tand - base_tand
    tand_change_pct = (tand_change / base_tand * 100.0) if base_tand > 0 else 0.0

    cap_change = cur_cap - base_cap
    cap_change_pct = (cap_change / base_cap * 100.0) if base_cap > 0 else 0.0

    return {
        "base_tand_pct": base_tand,
        "cur_tand_pct": cur_tand,
        "tand_abs_change": tand_change,
        "tand_rel_change_pct": tand_change_pct,
        "tand_slope_pct_per_year": slope_tand,
        "base_cap_pf": base_cap,
        "cur_cap_pf": cur_cap,
        "cap_rel_change_pct": cap_change_pct,
        "cap_slope_pf_per_year": slope_cap,
        "n_tests": int(len(df)),
    }

def pd_metrics(df_pd: pd.DataFrame):
    """
    Compute PD severity features from pulse list.
    Columns: phase_deg, q_pc, time_s
    """
    q = df_pd["q_pc"].values.astype(float)
    phase = df_pd["phase_deg"].values.astype(float)
    t = df_pd["time_s"].values.astype(float)

    duration = float(t.max() - t.min()) if len(t) > 1 else 1.0
    duration = max(duration, 1e-3)

    q95 = float(np.percentile(q, 95))
    qmax = float(np.max(q))
    rate = float(len(q) / duration)

    energy = float(np.mean(q**2))  # energy proxy

    # phase clustering score: normalized entropy of phase histogram
    bins = np.linspace(0, 360, 37)  # 10-degree bins
    hist, _ = np.histogram(phase, bins=bins)
    p = hist / (hist.sum() + 1e-12)
    entropy = -np.sum(p * np.log(p + 1e-12))
    entropy_norm = float(entropy / np.log(len(p)))  # 0..1
    clustering = float(1.0 - entropy_norm)          # higher => more clustered

    return {
        "pulses": int(len(q)),
        "duration_s": duration,
        "pulse_rate_per_s": rate,
        "q95_pc": q95,
        "qmax_pc": qmax,
        "energy_mean_q2": energy,
        "phase_clustering_0to1": clustering,
    }

def score_bushing(tand_m, pd_m):
    """
    Simple explainable scoring (demo thresholds).
    Outputs: status + numeric scores + explanation bullets.

    NOTE: Thresholds are illustrative for an MVP; real acceptance criteria depend on asset type,
    test method, temperature correction, and utility standards.
    """
    expl = []

    # --- tanδ score ---
    # Use relative change + slope + cap drift
    tand_rel = tand_m["tand_rel_change_pct"]
    tand_slope = tand_m["tand_slope_pct_per_year"]
    cap_drift = abs(tand_m["cap_rel_change_pct"])

    score_tand = 0.0
    score_tand += min(40.0, max(0.0, tand_rel * 0.6))          # 10% -> 6 pts
    score_tand += min(40.0, max(0.0, tand_slope * 400.0))      # 0.05%/yr -> 20 pts
    score_tand += min(20.0, max(0.0, cap_drift * 5.0))         # 2% -> 10 pts

    if tand_rel > 25:
        expl.append(f"tanδ increased by {tand_rel:.1f}% vs baseline.")
    if tand_slope > 0.03:
        expl.append(f"tanδ trend slope = {tand_slope:.3f}%/year (rising).")
    if cap_drift > 1.5:
        expl.append(f"Capacitance drift = {cap_drift:.2f}% vs baseline.")

    # --- PD score ---
    q95 = pd_m["q95_pc"]
    rate = pd_m["pulse_rate_per_s"]
    clustering = pd_m["phase_clustering_0to1"]
    energy = pd_m["energy_mean_q2"]

    score_pd = 0.0
    score_pd += min(45.0, max(0.0, (q95 - 8.0) * 1.2))         # q95>8 starts scoring
    score_pd += min(35.0, max(0.0, (rate - 80.0) * 0.12))      # rate>80 starts scoring
    score_pd += min(20.0, max(0.0, (clustering - 0.25) * 80.0))# structured PRPD adds score

    if q95 > 15:
        expl.append(f"PD q95 = {q95:.1f} pC (higher magnitude pulses).")
    if rate > 150:
        expl.append(f"PD pulse rate = {rate:.0f} pulses/s (high activity).")
    if clustering > 0.45:
        expl.append(f"PRPD is structured (clustering={clustering:.2f}), not random noise.")

    # overall
    overall = 0.55*score_tand + 0.45*score_pd

    # status thresholds (demo)
    if overall < 25:
        status = "OK"
    elif overall < 55:
        status = "WATCH"
    else:
        status = "INVESTIGATE"

    # safety gate: if data is too small / too noisy, route to REVIEW
    if tand_m["n_tests"] < 3:
        status = "REVIEW"
        expl.append("Too few tanδ datapoints (<3) for reliable trending → REVIEW.")
    if pd_m["pulses"] < 50:
        status = "REVIEW"
        expl.append("Too few PD pulses (<50) for stable PD statistics → REVIEW.")

    return {
        "status": status,
        "score_overall_0to100": float(np.clip(overall, 0, 100)),
        "score_tand_0to100": float(np.clip(score_tand, 0, 100)),
        "score_pd_0to100": float(np.clip(score_pd, 0, 100)),
        "explanations": expl if expl else ["No strong anomalies vs baseline in this MVP scoring."],
    }
