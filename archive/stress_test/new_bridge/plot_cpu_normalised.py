#!/usr/bin/env python3
"""Slide: CPU time per device read and per variable vs N, new vs old bridge, side by side.

    ~/DSCS/opcua-env/bin/python new_bridge/plot_cpu_normalised.py

CPU time used in a window (new) or cycle (old) = cpu_percent / 100 x its length; both bridges measure the
whole process (user + system, all threads, including the in-process OPC UA server). Normalised by:
  per device read : new polls, old attempts (one device read each)
  per variable    : new polls x 14 variables, old attempts x 3 variables
New: results/new_bridge_normal_scan (normal use, no --metrics). Old: stress_test/results/bridge_cpu_both.
Per N (N >= 100; at N = 10 fixed background CPU dominates): median and 5-95 % across windows/cycles. Writes figures/new_bridge_scaling/cpu_normalised_vs_N.png.
"""
import re
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

R = Path(__file__).resolve().parents[1]
REPO = R.parents[1]
NEW = R / "results/new_bridge_normal_scan"
OLD = REPO / "stress_test/results/bridge_cpu_both"
BLUE, ORANGE = "#2563eb", "#d97706"
MIN_N = 100  # N=10 left out: fixed background CPU (server, timers) divided by very few reads
plt.rcParams.update({"font.size": 14, "axes.labelsize": 16, "xtick.labelsize": 14, "ytick.labelsize": 14,
                     "legend.fontsize": 18, "legend.frameon": False, "lines.linewidth": 2.5,
                     "axes.spines.top": False, "axes.spines.right": False})


def load(folder, length_col, reads_col, variables):
    rows = []
    for path in folder.glob("bridge_N*.csv"):
        m = re.fullmatch(r"bridge_N(\d+)\.csv", path.name)
        if not m or int(m.group(1)) < MIN_N:
            continue
        d = pd.read_csv(path)
        d = d[d[reads_col] > 0]
        cpu_ms = d.cpu_percent / 100 * d[length_col] * 1000
        row = {"N": int(m.group(1))}
        for key, values in (("read", cpu_ms / d[reads_col]), ("var", 1000 * cpu_ms / (d[reads_col] * variables))):
            row[key], row[key + "_p05"], row[key + "_p95"] = values.median(), values.quantile(0.05), values.quantile(0.95)
        rows.append(row)
    return pd.DataFrame(rows).sort_values("N")


def main():
    new = load(NEW, "window_s", "polls", 14)
    old = load(OLD, "cycle_s", "attempts", 3)
    fig, axs = plt.subplots(1, 2, figsize=(16, 6.5))
    panels = [("read", "CPU time per device read", "CPU time (ms)"),
              ("var", "CPU time per variable delivered", "CPU time (µs)")]
    for ax, (key, title, ylabel) in zip(axs, panels):
        for s, color, name in ((old, ORANGE, "old bridge"), (new, BLUE, "new bridge")):
            ax.fill_between(s.N, s[key + "_p05"], s[key + "_p95"], color=color, alpha=0.18, lw=0)
            ax.plot(s.N, s[key], "o-", color=color, ms=7, label=name)
        ax.set_title(title, loc="left", fontsize=18)
        ax.set_xlabel("Number of devices N"); ax.set_ylabel(ylabel); ax.set_xlim(0, 1050)
        ax.set_ylim(0, max(old[key + "_p95"].max(), new[key + "_p95"].max()) * 1.3)
        ax.grid(axis="y", color="#e5e7eb", lw=0.8); ax.set_axisbelow(True)
        ax.legend(loc="upper right")
    fig.tight_layout(w_pad=3)
    out = R / "figures/new_bridge_scaling/cpu_normalised_vs_N.png"
    fig.savefig(out, dpi=200)
    print(out)
    print(pd.merge(new, old, on="N", suffixes=("_new", "_old"))[["N", "read_new", "read_old", "var_new", "var_old"]]
          .round(3).to_string(index=False))


if __name__ == "__main__":
    main()
