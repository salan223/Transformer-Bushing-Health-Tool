import pandas as pd
import numpy as np

def _clustered_phases(rng, n, centers, spread_deg=18):
    """Generate phase angles clustered around given centers (degrees)."""
    phases = []
    for _ in range(n):
        c = rng.choice(centers)
        phases.append((c + rng.normal(0, spread_deg)) % 360)
    return np.array(phases)

def make_pd_pulses(asset_id="BUSHING_T1_H1", duration_s=1.0, seed=7, mode="WATCH"):
    """
    mode: OK / WATCH / INVESTIGATE
    Generates a PD pulse list: time_s, phase_deg, q_pc, polarity
    """
    rng = np.random.default_rng(seed)

    # Pulse rate & magnitude by mode (demo)
    if mode == "OK":
        rate = 40        # pulses/sec
        q_scale = 6      # pC typical scale
        phase_centers = [60, 240]   # mild clustering
    elif mode == "WATCH":
        rate = 140
        q_scale = 12
        phase_centers = [45, 135, 225, 315]  # stronger structure
    else:  # INVESTIGATE
        rate = 320
        q_scale = 22
        phase_centers = [30, 150, 210, 330]

    n = int(rate * duration_s)
    times = np.sort(rng.uniform(0, duration_s, size=n))

    # Phase angles: clustered pattern (PRPD-like)
    phase_deg = _clustered_phases(rng, n, phase_centers, spread_deg=14)

    # Pulse magnitudes: heavy-tailed (some big pulses)
    q_pc = rng.lognormal(mean=np.log(q_scale), sigma=0.5, size=n)

    # Polarity: random (demo)
    polarity = rng.choice([1, -1], size=n)

    df = pd.DataFrame({
        "asset_id": asset_id,
        "time_s": np.round(times, 6),
        "phase_deg": np.round(phase_deg, 2),
        "q_pc": np.round(q_pc, 2),
        "polarity": polarity
    })
    return df

if __name__ == "__main__":
    df = make_pd_pulses(mode="WATCH")
    out = "data/bushing_pd_pulses.csv"
    df.to_csv(out, index=False)
    print(f"Wrote {out} with {len(df)} pulses")
