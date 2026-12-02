#!/usr/bin/env python3
"""Slide: bunched vs staggered start, N = 1000, first hour (same style and size as 5_bunching_evidence).

    ~/DSCS/opcua-env/bin/python new_bridge/plot_stagger_comparison.py

Both runs: snapshot off, gc.freeze(), every poll logged; the staggered one with --stagger.
  bunched    results/new_bridge_bunching_long (first 720 windows = 1 h)
  staggered  results/new_bridge_stagger_1h
(a) queue time, 95th percentile per window   (b) total poll time (value in OPC UA), 95th percentile per window
(c) lateness, mean per window                (d) start times within the 5 s cycle at minute 1 (100 ms bins)
(a)-(c): 1 min running median per window, which hides single-window emulator stalls (Weber03).
Writes figures/lateness_investigation/6_stagger_comparison.png.
"""
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

R = Path(__file__).resolve().parents[1]
RUNS = [("bunched start", R / "results/new_bridge_bunching_long", "#d97706"),
        ("staggered start", R / "results/new_bridge_stagger_1h", "#2563eb")]
WINDOWS, PERIOD, SNAP_CYCLE = 720, 5.0, 12  # 1 h of 5 s windows; cycle 12 = minute 1
plt.rcParams.update({"font.size": 14, "axes.labelsize": 15, "xtick.labelsize": 14, "ytick.labelsize": 14,
                     "legend.fontsize": 16, "legend.frameon": False, "lines.linewidth": 2.5,
                     "axes.spines.top": False, "axes.spines.right": False})


def main():
    fig = plt.figure(figsize=(16, 11.5))
    gs = fig.add_gridspec(2, 2, hspace=0.32, wspace=0.22)
    a, b, c = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, 0])
    d_top, d_bot = gs[1, 1].subgridspec(2, 1, hspace=0.15).subplots(sharex=True)
    smooth = round(60 / PERIOD)
    for name, folder, color in RUNS:
        w = pd.read_csv(folder / "bridge_N1000.csv").head(WINDOWS)
        t = w.window * PERIOD / 60
        for ax, col in ((a, "queue_p95_ms"), (b, "total_p95_ms"), (c, "lateness_mean_ms")):
            ax.plot(t, w[col].rolling(smooth, center=True, min_periods=smooth // 2 + 1).median(), color=color, label=name)
    titles = [(a, "Queue time (95 %)"), (b, "Time until value in OPC UA (95 %)"), (c, "Lateness (mean)")]
    for ax, title in titles:
        ax.set_title(title, loc="left", fontsize=17)
        ax.set_xlabel("Time (min)"); ax.set_ylabel("Time (ms)"); ax.set_xlim(0, 60); ax.set_ylim(0, None)
        ax.grid(axis="y", color="#e5e7eb", lw=0.8); ax.set_axisbelow(True)
        ax.legend(loc="upper right")

    bins = np.arange(0, PERIOD + 1e-9, 0.1)
    for ax, (name, folder, color) in zip((d_top, d_bot), RUNS):
        p = pd.read_csv(folder / "polls_N1000.csv", usecols=["cycle", "start_phase_s"])
        h, _ = np.histogram(p.start_phase_s[p.cycle == SNAP_CYCLE], bins=bins)
        ax.stairs(h, bins, fill=True, color=color, alpha=0.35, lw=0)
        ax.stairs(h, bins, color=color, lw=2)
        ax.set_ylim(0, h.max() * 1.25); ax.set_xlim(0, PERIOD)
        ax.text(0.98, 0.9, name, transform=ax.transAxes, ha="right", va="top", fontsize=16, color=color)
        ax.set_ylabel("Devices")
    d_top.set_title("When the devices start in the 5 s cycle (minute 1)", loc="left", fontsize=17)
    d_bot.set_xlabel("Start time within the cycle (s)")
    out = R / "figures/lateness_investigation/6_stagger_comparison.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    print(out)


if __name__ == "__main__":
    main()
