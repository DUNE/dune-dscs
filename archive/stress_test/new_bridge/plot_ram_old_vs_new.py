#!/usr/bin/env python3
"""Slide: RAM of old vs new bridge vs N, new bridge with metrics on and off.

    ~/DSCS/opcua-env/bin/python new_bridge/plot_ram_old_vs_new.py

Rebuild of figures/new_bridge_scaling/slides/ram_old_vs_new.png with the metrics-off scan added.
  old bridge         stress_test/results/bridge_cpu_both
  new, metrics on    results/new_bridge_scaling      (first full scan, snapshot every 5 s)
  new, metrics off   results/new_bridge_normal_scan  (normal use, bridge started without --metrics)
Per N: median RSS across windows/cycles. Extra RAM per device = slope of a straight-line fit.
OPC UA nodes per device (from the code): old 1 device object + 2 sensor objects + 3 variables = 6;
new 1 folder + 6 status variables + 14 values + 14 Unit properties = 35.
Writes figures/new_bridge_scaling/slides/ram_old_vs_new_metrics_off.png.
"""
import re
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

R = Path(__file__).resolve().parents[1]
REPO = R.parents[1]
ORANGE, BLUE, GREEN = "#d97706", "#2563eb", "#059669"
NODES = {"old": 6, "new": 35}
plt.rcParams.update({"font.size": 14, "axes.labelsize": 15, "xtick.labelsize": 14, "ytick.labelsize": 14,
                     "legend.fontsize": 15, "legend.frameon": False, "lines.linewidth": 2.5,
                     "axes.spines.top": False, "axes.spines.right": False})


def ram(folder):
    rows = []
    for path in folder.glob("bridge_N*.csv"):
        m = re.fullmatch(r"bridge_N(\d+)\.csv", path.name)
        if m:
            rows.append({"N": int(m.group(1)), "ram": pd.read_csv(path).ram_mb.median()})
    s = pd.DataFrame(rows).sort_values("N")
    return s, np.polyfit(s.N, s.ram, 1)[0] * 1000  # kB per device


def main():
    series = [("Old bridge", REPO / "stress_test/results/bridge_cpu_both", ORANGE, "old"),
              ("New bridge, metrics on", R / "results/new_bridge_scaling", BLUE, "new"),
              ("New bridge, metrics off", R / "results/new_bridge_normal_scan", GREEN, "new")]
    data = [(name, *ram(folder), color, kind) for name, folder, color, kind in series]

    fig = plt.figure(figsize=(14, 5.2))
    gs = fig.add_gridspec(1, 3, width_ratios=[2.2, 1.3, 1], wspace=0.25)
    a, b, c = fig.add_subplot(gs[0]), fig.add_subplot(gs[1]), fig.add_subplot(gs[2])
    for name, s, slope, color, _ in data:
        a.plot(s.N, s.ram, "o-", color=color, ms=6, label=name)
        a.text(1025, s.ram.iloc[-1], f"{s.ram.iloc[-1]:.0f} MB", color=color, va="center", ha="left", fontsize=14)
    a.set_xlim(-20, 1150); a.set_ylim(75, 640)
    a.set_xlabel("Number of devices, N"); a.set_ylabel("RAM (MB)")
    a.set_title("Memory used by the bridge", loc="left", fontsize=17)
    a.grid(axis="y", color="#e5e7eb", lw=0.8); a.set_axisbelow(True)
    a.legend(loc="upper left")

    slopes = [slope for _, _, slope, _, _ in data]
    b.bar(range(3), slopes, color=[d[3] for d in data], width=0.65)
    for i, v in enumerate(slopes):
        b.text(i, v, f"{v:.0f} kB", ha="center", va="bottom", fontsize=14)
    b.set_xticks(range(3), ["Old", "New\n(on)", "New\n(off)"])
    b.set_title("Extra RAM per device", loc="left", fontsize=15)
    c.bar(range(2), [NODES["old"], NODES["new"]], color=[ORANGE, "#6b7280"], width=0.65)
    for i, v in enumerate([NODES["old"], NODES["new"]]):
        c.text(i, v, str(v), ha="center", va="bottom", fontsize=14)
    c.set_xticks(range(2), ["Old", "New"])
    c.set_title("OPC UA nodes per device", loc="left", fontsize=15)
    for ax, top in ((b, max(slopes) * 1.2), (c, NODES["new"] * 1.2)):
        ax.set_ylim(0, top); ax.set_yticks([]); ax.spines["left"].set_visible(False)

    per_node = [f"{slope / NODES[kind]:.0f}" for _, _, slope, _, kind in data]
    fig.text(0.5, -0.04, f"Extra RAM per device = slope of the RAM line. Per OPC UA node: old ≈ {per_node[0]} kB, "
             f"new ≈ {per_node[1]} kB (metrics on) / ≈ {per_node[2]} kB (metrics off).\nThe new bridge needs more "
             "memory mainly because it publishes more per device (14 values + 6 status variables + 14 unit properties).",
             ha="center", va="top", fontsize=12.5)
    out = R / "figures/new_bridge_scaling/slides/ram_old_vs_new_metrics_off.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    print(out)
    for name, s, slope, _, kind in data:
        print(f"{name}: N=1000 {s.ram.iloc[-1]:.0f} MB, {slope:.0f} kB/device, {slope / NODES[kind]:.1f} kB/node")


if __name__ == "__main__":
    main()
