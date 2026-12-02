#!/usr/bin/env python3
"""Slide: total OPC UA publish time per window vs N (new bridge, first full scan) with its model.

    ~/DSCS/opcua-env/bin/python new_bridge/plot_publish_total.py

Median and 5-95 % across windows of publish_total_ms (results/new_bridge_scaling), plus
  model = N x 18 writes per device read (14 values + 4 status nodes) x median time per write. Writes figures/new_bridge_scaling/publish_total_vs_N.png.
"""
import re
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

R = Path(__file__).resolve().parents[1]
BLUE, INK = "#2563eb", "#111827"
plt.rcParams.update({"font.size": 14, "axes.labelsize": 16, "xtick.labelsize": 14, "ytick.labelsize": 14,
                     "legend.fontsize": 20, "legend.frameon": False, "lines.linewidth": 2.5,
                     "axes.spines.top": False, "axes.spines.right": False})


def main():
    rows, per_write = [], []
    for path in (R / "results/new_bridge_scaling").glob("bridge_N*.csv"):
        m = re.fullmatch(r"bridge_N(\d+)\.csv", path.name)
        if not m:
            continue
        d = pd.read_csv(path)
        rows.append({"N": int(m.group(1)), "median": d.publish_total_ms.median(),
                     "p05": d.publish_total_ms.quantile(0.05), "p95": d.publish_total_ms.quantile(0.95)})
        per_write.append(1000 * (d.publish_total_ms / d.opcua_writes).median())  # µs
    s = pd.DataFrame(rows).sort_values("N")
    us = float(np.median(per_write))
    fig, ax = plt.subplots(figsize=(12, 6.5))
    n = np.linspace(0, 1000, 101)
    ax.fill_between(s.N, s.p05, s.p95, color=BLUE, alpha=0.18, lw=0, label="5–95 % of windows")
    ax.plot(s.N, s["median"], "o-", color=BLUE, ms=7, label="median of windows")
    ax.plot(n, n * 18 * us / 1000, "--", color=INK, lw=2, label="model")
    ax.set_xlim(0, 1050); ax.set_ylim(0, s.p95.max() * 1.15)
    ax.set_xlabel("Number of devices N"); ax.set_ylabel("Total publish time per 5 s window (ms)")
    ax.set_title("OPC UA publish time, total per window", loc="left", fontsize=18)
    ax.grid(axis="y", color="#e5e7eb", lw=0.8); ax.set_axisbelow(True)
    ax.legend(loc="upper left")
    fig.tight_layout()
    out = R / "figures/new_bridge_scaling/publish_total_vs_N.png"
    fig.savefig(out, dpi=200)
    print(out, f"{us:.1f} us/write x 18")


if __name__ == "__main__":
    main()
