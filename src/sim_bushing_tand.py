import pandas as pd
import numpy as np
from datetime import datetime, timedelta

def make_tand_history(asset_id="BUSHING_T1_H1", n=6, seed=7, mode="WATCH"):
    """
    mode: OK / WATCH / INVESTIGATE
    Generates tanδ (%) + capacitance (pF) over time.
    """
    rng = np.random.default_rng(seed)
    start = datetime(2024, 1, 10)

    # Baseline (typical-ish demo values)
    tand0 = 0.25  # percent
    cap0  = 180.0 # pF
    test_kv = 10.0

    rows = []
    for k in range(n):
        date = start + timedelta(days=180*k)

        # Trend strength by mode (demo)
        if mode == "OK":
            tand = tand0 + rng.normal(0, 0.01)
            cap  = cap0  + rng.normal(0, 0.3)
        elif mode == "WATCH":
            tand = tand0 + 0.02*k + rng.normal(0, 0.01)
            cap  = cap0  + 0.15*k + rng.normal(0, 0.4)
        else:  # INVESTIGATE
            tand = tand0 + 0.05*k + rng.normal(0, 0.015)
            cap  = cap0  + 0.40*k + rng.normal(0, 0.6)

        temp_c = 20 + rng.normal(0, 2)

        rows.append({
            "asset_id": asset_id,
            "date": date.strftime("%Y-%m-%d"),
            "test_kv": test_kv,
            "tand_pct": round(float(tand), 3),
            "cap_pf": round(float(cap), 2),
            "temp_c": round(float(temp_c), 1),
        })

    return pd.DataFrame(rows)

if __name__ == "__main__":
    df = make_tand_history(mode="WATCH")
    out = "data/bushing_tand_history.csv"
    df.to_csv(out, index=False)
    print(f"Wrote {out} with {len(df)} rows")
