#!/usr/bin/env python3
"""Slide version of 5_bunching_evidence.png (same size and style as the other lateness_investigation figures):
consistent terms (queue time, read time, lateness, burst width), no text block.

    ~/DSCS/opcua-env/bin/python new_bridge/plot_bunching_simple.py
Same data as plot_bunching.py: results/new_bridge_gcfreeze_N1000/polls_N1000.csv (60 cycles, gc.freeze)
and results/new_bridge_nometrics_scan/bridge_N*.csv (snapshot off, 60 windows per N).
  (a) one typical cycle at N = 1000: when the k-th device starts / its value is in OPC UA (median of 60 cycles)
  (b) queue time, read time and lateness by position in the start burst, with the model
  (c) longest queue time vs N with the same model
  (d) per cycle: burst width, queue time (95th percentile), last value in OPC UA
Writes figures/lateness_investigation/5_bunching_evidence_simple.png.
"""
import json
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import plot_bunching_long_simple as style  # slide size (its DUNE rcParams are reset below)

R = Path(__file__).resolve().parents[1]
OUT = R / "figures/lateness_investigation"
DUNE = style.DUNE
# Style of the other lateness_investigation figures (plot_bunching.py etc.): open axes, plain sans font
plt.style.use("default")
BLUE, ORANGE, GREEN, RED = "#2563eb", "#d97706", "#059669", "#dc2626"
START, DONE, QUEUE, READ, WIDTH, LATE = ORANGE, BLUE, RED, GREEN, ORANGE, "#7c3aed"
plt.rcParams.update({"font.size": 14, "axes.labelsize": 14, "xtick.labelsize": 14, "ytick.labelsize": 14,
                     "legend.fontsize": 16, "legend.frameon": False, "lines.linewidth": 2.5,
                     "axes.spines.top": False, "axes.spines.right": False, "legend.handlelength": 1.6})
MS = 6

run = R / "results/new_bridge_gcfreeze_N1000"
settings = json.loads((run / "bridge_N1000_settings.json").read_text())
C = settings["concurrency"]
p = pd.read_csv(run / "polls_N1000.csv")
p = p[p.error.isna()].copy()
p["start_ms"] = (p.start_unix_s - p.groupby("cycle").start_unix_s.transform("min")) * 1000
p["finish_ms"] = p.start_ms + p.total_ms
p["rank"] = p.groupby("cycle").start_unix_s.rank(method="first").astype(int)
p["frank"] = p.groupby("cycle").finish_ms.rank(method="first").astype(int)
read_ms = p.query_ms.median()

fig, ((a, b), (c, d)) = plt.subplots(2, 2, figsize=(16, 11.5))  # as the original figure

# (a) one typical cycle
s = p.groupby("rank").start_ms.median(); f = p.groupby("frank").finish_ms.median()
spread, drain = p.groupby("cycle").start_ms.max().median(), p.groupby("cycle").finish_ms.max().median()
a.plot(s.values, s.index, color=START, label="poll started")
a.plot(f.values, f.index, color=DONE, label="value in OPC UA")
a.text(spread + 20, 1000, f"{spread:.0f} ms", color=START, fontsize=14, weight="bold", va="center")
a.text(drain + 20, 1000, f"{drain:.0f} ms", color=DONE, fontsize=14, weight="bold", va="center")
a.set_xlim(0, 1000); a.set_ylim(0, 1150)
a.set_xlabel("Time (ms)"); a.set_ylabel("Devices")
a.legend(loc="lower right")

# (b) by position in the burst
bins = np.arange(0, 1001, 50); x = (bins[:-1] + bins[1:]) / 2
g = p.groupby(pd.cut(p["rank"], bins), observed=True)
b.fill_between(x, g.queue_ms.quantile(0.05), g.queue_ms.quantile(0.95), color=QUEUE, alpha=0.15, lw=0,
               label="queue time, 5–95 %")
b.plot(x, g.queue_ms.median(), "o-", color=QUEUE, ms=MS, label="queue time, median")
b.plot(x, g.query_ms.median(), "o-", color=READ, ms=MS, label="read time, median")
b.plot(x, g.lateness_ms.median(), "o-", color=LATE, ms=MS - 2, label="lateness, median")
xm = np.arange(0, 1001)
b.plot(xm, np.maximum(0, xm - C) / C * read_ms, "--", color="#111827", lw=2, label="model")
b.set_xlim(0, 1000); b.set_ylim(0, 750)
b.set_xlabel("Position in the burst"); b.set_ylabel("Time (ms)")
b.legend(loc="upper left")

# (c) versus N
rows = []
for n in (10, 110, 210, 310, 410, 510, 610, 710, 810, 910, 1000):
    path = R / f"results/new_bridge_nometrics_scan/bridge_N{n}.csv"
    if path.exists():
        w = pd.read_csv(path).head(60)
        rows.append({"N": n, "max": w.queue_max_ms.median(), "p95": w.queue_p95_ms.median(),
                     "read": w.query_median_ms.median()})
v = pd.DataFrame(rows)
c.plot(v.N, v["max"], "o-", color=QUEUE, ms=MS + 1, label="queue time, maximum")
c.plot(v.N, v["p95"], "s-", color=QUEUE, ms=MS, alpha=0.45, label="queue time, 95th percentile")
c.plot(v.N, np.maximum(0, v.N - C) / C * v["read"], "--", color="#111827", lw=2, label="model")
c.set_xlim(0, 1050); c.set_ylim(0, 700)
c.set_xlabel("Number of devices N"); c.set_ylabel("Time (ms)")
c.legend(loc="upper left")

# (d) per cycle (cycle 1 left out: slow emulator replies at start-up, 2.6 s)
cyc = p.groupby("cycle")
per = pd.DataFrame({"width": cyc.start_ms.max(), "drain": cyc.finish_ms.max(), "q95": cyc.queue_ms.quantile(0.95)}).iloc[1:]
d.plot(per.index, per.drain, "o-", color=DONE, ms=MS - 1, label="last value in OPC UA")
d.plot(per.index, per.q95, "o-", color=QUEUE, ms=MS - 1, label="queue time, 95th percentile")
d.plot(per.index, per.width, "o-", color=WIDTH, ms=MS - 1, label="burst width")
d.set_xlim(0, per.index.max() + 1); d.set_ylim(0, 1100)
d.set_xlabel("Cycle (5 s each)"); d.set_ylabel("Time (ms)")
d.legend(loc="upper right")

titles = ["A typical 5 s cycle, N = 1000", f"Only the queue grows ({C} read slots)",
          "Same model at every N", "The burst slowly spreads out"]
for ax, title in zip((a, b, c, d), titles):
    ax.set_title(title, loc="left", fontsize=16)
fig.tight_layout(h_pad=2.5)
out = OUT / "5_bunching_evidence_simple.png"
fig.savefig(out, dpi=200)
print(out, f"spread={spread:.0f} ms drain={drain:.0f} ms read={read_ms:.1f} ms")
