#!/usr/bin/env python3
"""Slide: CPU cost of bunched vs staggered start, N = 1000, first hour (open question).

    ~/DSCS/opcua-env/bin/python new_bridge/plot_stagger_cpu.py

Same work in both runs (per 5 s window: 1000 device reads, 4000 ZMQ requests, 18000 OPC UA writes).
(a) CPU usage of the bridge process, per window   (b) OPC UA publish time per write = publish_total_ms / opcua_writes
Both: 1 min running median per window. Runs as in plot_stagger_comparison.py.
Writes figures/lateness_investigation/6b_stagger_cpu.png.
"""
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

R = Path(__file__).resolve().parents[1]
RUNS = [("bunched start", R / "results/new_bridge_bunching_long", "#d97706"),
        ("staggered start", R / "results/new_bridge_stagger_1h", "#2563eb")]
WINDOWS, PERIOD = 720, 5.0
plt.rcParams.update({"font.size": 14, "axes.labelsize": 16, "xtick.labelsize": 14, "ytick.labelsize": 14,
                     "legend.fontsize": 18, "legend.frameon": False, "lines.linewidth": 2.5,
                     "axes.spines.top": False, "axes.spines.right": False})


def main():
    fig, (a, b) = plt.subplots(1, 2, figsize=(16, 6.5))
    smooth = round(60 / PERIOD)
    for name, folder, color in RUNS:
        w = pd.read_csv(folder / "bridge_N1000.csv").head(WINDOWS)
        t = w.window * PERIOD / 60
        roll = lambda s: s.rolling(smooth, center=True, min_periods=smooth // 2 + 1).median()
        a.plot(t, roll(w.cpu_percent), color=color, label=name)
        b.plot(t, roll(1000 * w.publish_total_ms / w.opcua_writes), color=color, label=name)
    for ax, title, ylabel in ((a, "CPU usage of the bridge", "CPU (% of one core)"),
                              (b, "OPC UA publish time per write", "Time per write (µs)")):
        ax.set_title(title, loc="left", fontsize=18)
        ax.set_xlabel("Time (min)"); ax.set_ylabel(ylabel); ax.set_xlim(0, 60); ax.set_ylim(0, None)
        ax.grid(axis="y", color="#e5e7eb", lw=0.8); ax.set_axisbelow(True)
        ax.legend(loc="upper right")
    a.set_ylim(0, 70); b.set_ylim(0, 75)
    fig.tight_layout(w_pad=3)
    out = R / "figures/lateness_investigation/6b_stagger_cpu.png"
    fig.savefig(out, dpi=200)
    print(out)


if __name__ == "__main__":
    main()
