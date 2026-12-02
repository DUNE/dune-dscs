#!/usr/bin/env python3
"""Slide: poll-start lateness and event-loop lag vs N, side by side (each with its own y scale), from one scan.

    ~/DSCS/opcua-env/bin/python new_bridge/plot_lateness_looplag.py [--data-dir results/new_bridge_scaling]

Per N: the maximum per window, summarised across windows as median and P5-P95 band (as in
plot_new_bridge_results.py). Default data: the first full scan (300 windows per N, snapshot every 5 s).
Writes figures/<data-dir name>/lateness_and_loop_lag_vs_N.png.
"""
import argparse
import re
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

R = Path(__file__).resolve().parents[1]
ORANGE, BLUE = "#d97706", "#2563eb"
plt.rcParams.update({"font.size": 14, "axes.labelsize": 16, "xtick.labelsize": 14, "ytick.labelsize": 14,
                     "legend.fontsize": 16, "legend.frameon": False, "lines.linewidth": 2.5,
                     "axes.spines.top": False, "axes.spines.right": False})


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data-dir", type=Path, default=Path("results/new_bridge_scaling"))
    args = ap.parse_args()
    data = args.data_dir if args.data_dir.is_absolute() else R / args.data_dir
    rows = []
    for path in data.glob("bridge_N*.csv"):
        m = re.fullmatch(r"bridge_N(\d+)\.csv", path.name)
        if not m:
            continue
        d = pd.read_csv(path)
        row = {"N": int(m.group(1)), "windows": len(d)}
        for col in ("lateness_max_ms", "loop_lag_max_ms"):
            row[col + "_med"] = d[col].median()
            row[col + "_p05"] = d[col].quantile(0.05)
            row[col + "_p95"] = d[col].quantile(0.95)
        rows.append(row)
    s = pd.DataFrame(rows).sort_values("N")

    fig, axs = plt.subplots(1, 2, figsize=(16, 6.5))
    panels = [("lateness_max_ms", "Lateness (poll start)", ORANGE), ("loop_lag_max_ms", "Event-loop lag", BLUE)]
    for ax, (col, title, color) in zip(axs, panels):
        ax.fill_between(s.N, s[col + "_p05"], s[col + "_p95"], color=color, alpha=0.18, lw=0,
                        label="5–95 % of windows")
        ax.plot(s.N, s[col + "_med"], "o-", color=color, ms=7, label="median of windows")
        ax.set_title(f"{title}, maximum per 5 s window", loc="left", fontsize=17)
        ax.set_xlabel("Number of devices N"); ax.set_xlim(0, 1050)
        ax.legend(loc="upper left")
        ax.grid(axis="y", color="#e5e7eb", lw=0.8); ax.set_axisbelow(True)
        ax.set_ylabel("Time (ms)"); ax.set_ylim(0, s[col + "_p95"].max() * 1.3)
    fig.tight_layout(w_pad=3)
    out_dir = R / "figures" / data.name; out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "lateness_and_loop_lag_vs_N.png"
    fig.savefig(out, dpi=200)
    print(out)
    print(s[["N", "windows", "lateness_max_ms_med", "lateness_max_ms_p95", "loop_lag_max_ms_med",
             "loop_lag_max_ms_p95"]].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
