#!/usr/bin/env python3
"""Slide: OPC UA publish time per write vs N, new vs old bridge.

    ~/DSCS/opcua-env/bin/python new_bridge/plot_publish_per_write.py

Normalises the "Bridge processing time versus device count" comparison per OPC UA write, which removes
both workload differences (new: 18 writes per device read = 14 values + 4 status nodes, per 5 s window;
old: 3 writes per device read, per polling cycle of 1.3-3.9 s):
  new: publish_total_ms / opcua_writes   per window  (results/new_bridge_scaling, first full scan)
  old: update_total_ms  / node_writes    per cycle   (stress_test/results/bridge_cpu_both)
Per N: median and 5-95 % across windows/cycles.
Writes figures/new_bridge_scaling/publish_per_write_vs_N.png.
"""
import re
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

R = Path(__file__).resolve().parents[1]
REPO = R.parents[1]
NEW = R / "results/new_bridge_scaling"
OLD = REPO / "stress_test/results/bridge_cpu_both"
BLUE, ORANGE = "#2563eb", "#d97706"
plt.rcParams.update({"font.size": 14, "axes.labelsize": 16, "xtick.labelsize": 14, "ytick.labelsize": 14,
                     "legend.fontsize": 16, "legend.frameon": False, "lines.linewidth": 2.5,
                     "axes.spines.top": False, "axes.spines.right": False})


def per_write(folder, time_col, writes_col):
    rows = []
    for path in folder.glob("bridge_N*.csv"):
        m = re.fullmatch(r"bridge_N(\d+)\.csv", path.name)
        if not m:
            continue
        d = pd.read_csv(path)
        d = d[d[writes_col] > 0]
        us = 1000 * d[time_col] / d[writes_col]
        rows.append({"N": int(m.group(1)), "median": us.median(), "p05": us.quantile(0.05),
                     "p95": us.quantile(0.95), "samples": len(us)})
    return pd.DataFrame(rows).sort_values("N")


def main():
    new = per_write(NEW, "publish_total_ms", "opcua_writes")
    old = per_write(OLD, "update_total_ms", "node_writes")
    fig, ax = plt.subplots(figsize=(12, 6.5))
    for s, color, name in ((old, ORANGE, "old bridge (python-opcua, 3 writes per device)"),
                           (new, BLUE, "new bridge (asyncua, 18 writes per device)")):
        ax.fill_between(s.N, s.p05, s.p95, color=color, alpha=0.18, lw=0)
        ax.plot(s.N, s["median"], "o-", color=color, ms=7, label=name)
    ax.plot([], [], " ", label="band: 5–95 % of windows")
    ax.set_xlim(0, 1050); ax.set_ylim(0, max(old.p95.max(), new.p95.max()) * 1.35)
    ax.set_xlabel("Number of devices N"); ax.set_ylabel("Publish time per OPC UA write (µs)")
    ax.set_title("OPC UA publish time per write", loc="left", fontsize=18)
    ax.grid(axis="y", color="#e5e7eb", lw=0.8); ax.set_axisbelow(True)
    ax.legend(loc="upper right")
    fig.tight_layout()
    out = R / "figures/new_bridge_scaling/publish_per_write_vs_N.png"
    fig.savefig(out, dpi=200)
    print(out)
    print(pd.merge(new, old, on="N", suffixes=("_new", "_old"))[["N", "median_new", "median_old", "samples_new",
                                                                 "samples_old"]].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
