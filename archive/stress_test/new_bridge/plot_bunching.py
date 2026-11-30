"""Bunching evidence: all devices start together, so they queue for the 32 read slots.

    ~/DSCS/opcua-env/bin/python new_bridge/plot_bunching.py
Reads results/new_bridge_gcfreeze_N1000/polls_N1000.csv (every poll, GC pauses removed by gc.freeze)
and results/new_bridge_nometrics_scan/bridge_N*.csv (snapshot off, every N).
Writes figures/lateness_investigation/5_bunching_evidence.png.
"""
import json
import textwrap
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from pathlib import Path

R = Path(__file__).resolve().parents[1]
OUT = R / "figures/lateness_investigation"; OUT.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, GREEN, GREY, RED, INK = "#2563eb", "#d97706", "#059669", "#6b7280", "#dc2626", "#111827"
plt.rcParams.update({"font.size": 14, "axes.titlesize": 16, "axes.spines.top": False,
                     "axes.spines.right": False, "legend.frameon": False})

run = R / "results/new_bridge_gcfreeze_N1000"
settings = json.loads((run / "bridge_N1000_settings.json").read_text())
C, PERIOD = settings["concurrency"], settings["period_s"]
p = pd.read_csv(run / "polls_N1000.csv")
p = p[p.error.isna()].copy()
p["t0"] = p.groupby("cycle").start_unix_s.transform("min")
p["start_ms"] = (p.start_unix_s - p.t0) * 1000
p["finish_ms"] = p.start_ms + p.total_ms
p["rank"] = p.groupby("cycle").start_unix_s.rank(method="first").astype(int)
q_med = p.query_ms.median()

fig, ((a, b), (c, ax4)) = plt.subplots(2, 2, figsize=(16, 11.5))

# ---- 1. one cycle: started vs finished
# typical cycle: for the k-th device to start (finish), the median time over the 60 cycles
p["frank"] = p.groupby("cycle").finish_ms.rank(method="first").astype(int)
s = p.groupby("rank").start_ms.median(); f = p.groupby("frank").finish_ms.median()
a.plot(s.values, s.index, color=ORANGE, lw=3, label="poll started")
a.plot(f.values, f.index, color=BLUE, lw=3, label="poll finished (value in OPC UA)")
spread = p.groupby("cycle").start_ms.max().median()
drain = p.groupby("cycle").finish_ms.max().median()
a.axvspan(0, spread, color=ORANGE, alpha=0.15, lw=0)
a.annotate(f"all 1000 start\nwithin {spread:.0f} ms", (spread, 500), xytext=(spread + 120, 180), fontsize=13,
           color=ORANGE, arrowprops=dict(arrowstyle="->", color=ORANGE))
a.annotate(f"last one done\nafter ≈ {drain:.0f} ms", (drain, 1000), xytext=(drain + 20, 640), fontsize=13,
           color=BLUE, ha="left", arrowprops=dict(arrowstyle="->", color=BLUE))
a.set_xlim(0, max(950, drain * 1.45)); a.set_ylim(0, 1050)
a.set_xlabel("Time since the first device started (ms)"); a.set_ylabel("Devices (of 1000)")
a.set_title("A typical 5 s cycle, N = 1000 (median of 60)", loc="left"); a.legend(loc="lower right", fontsize=12)

# ---- 2. timings by position in the burst
bins = np.arange(0, 1001, 50); p["bin"] = pd.cut(p["rank"], bins)
g = p.groupby("bin", observed=True)
x = (bins[:-1] + bins[1:]) / 2
qm, q05, q95 = g.queue_ms.median(), g.queue_ms.quantile(0.05), g.queue_ms.quantile(0.95)
b.fill_between(x, q05, q95, color=RED, alpha=0.15, lw=0, label="queue wait, 5–95 %")
b.plot(x, qm, "-o", color=RED, lw=2.5, ms=5, label="queue wait (median)")
b.plot(x, g.query_ms.median(), "-o", color=GREEN, lw=2.5, ms=5, label="read time (median)")
b.plot(x, g.lateness_ms.median(), "-o", color=ORANGE, lw=2.5, ms=5, label="lateness (median)")
xm = np.arange(0, 1001)
b.plot(xm, np.maximum(0, xm - C) / C * q_med, "--", color=INK, lw=2,
       label=f"model: (position − {C}) / {C} × {q_med:.0f} ms")
b.set_xlabel("Position in the start burst (1 = first to start)"); b.set_ylabel("Time (ms)")
b.set_title(f"Only the queue grows ({C} read slots)", loc="left"); b.set_xlim(0, 1000); b.set_ylim(bottom=0)
b.legend(loc="upper left", fontsize=11.5)

# ---- 3. versus N (snapshot-off scan)
rows = []
for n in (10, 110, 210, 310, 410, 510, 610, 710, 810, 910, 1000):
    fpath = R / f"results/new_bridge_nometrics_scan/bridge_N{n}.csv"
    if fpath.exists():
        d = pd.read_csv(fpath).head(60)
        rows.append({"N": n, "max": d.queue_max_ms.median(), "p95": d.queue_p95_ms.median(), "query": d.query_median_ms.median()})
v = pd.DataFrame(rows)
c.plot(v.N, v["max"], "-o", color=RED, lw=2.5, ms=7, label="longest queue wait (median of windows)")
c.plot(v.N, v["p95"], "-s", color=RED, lw=1.8, ms=6, alpha=0.55, label="95th percentile")
c.plot(v.N, np.maximum(0, v.N - C) / C * v["query"], "--", color=INK, lw=2, label="model: (N − 32) / 32 × read time")
q1000 = v[v.N == v.N.max()].iloc[0]["query"]
n_break = PERIOD * 1000 * C / q1000
c.set_xlabel("Number of devices, N"); c.set_ylabel("Queue wait (ms)")
c.set_title("Same model at every N", loc="left"); c.set_ylim(bottom=0); c.legend(loc="upper left", fontsize=11.5)
c.text(0.97, 0.05, f"queue would fill the whole\n{PERIOD} s period at N ≈ {round(n_break, -3):.0f}\n(read time {q1000:.0f} ms, {C} slots)",
       transform=c.transAxes, ha="right", va="bottom", fontsize=12.5, color=INK,
       bbox=dict(boxstyle="round,pad=0.4", fc="#f3f4f6", ec="none"))

# ---- 4. the burst spreads out over time (lateness adds up, faster at the back of the queue)
cyc = p.groupby("cycle")
per = pd.DataFrame({"width": cyc.start_ms.max(), "drain": cyc.finish_ms.max(),
                    "q95": cyc.queue_ms.quantile(0.95)})
ax4.plot(per.index, per.width, "-o", color=ORANGE, lw=2.5, ms=4, label="burst width (first to last start)")
ax4.plot(per.index, per.q95, "-o", color=RED, lw=2.5, ms=4, label="queue wait, 95 %")
ax4.plot(per.index, per.drain, "-o", color=BLUE, lw=2.5, ms=4, label="last value in OPC UA")
ax4.set_xlabel("Cycle (5 s each)"); ax4.set_ylabel("Time (ms)"); ax4.set_ylim(0, 950); ax4.set_xlim(0, per.index.max() + 1)
ax4.set_title("The burst slowly spreads out by itself", loc="left"); ax4.legend(loc="upper left", bbox_to_anchor=(0.02, 0.41), fontsize=11.5)
ax4.annotate(f"{per.width.iloc[0]:.0f} ms", (per.index[0], per.width.iloc[0]), xytext=(6, 10), textcoords="offset points",
           fontsize=12, color=ORANGE)
ax4.annotate(f"cycle 1: {per.drain.iloc[0] / 1000:.1f} s (off scale), slow emulator replies;\n"
             "no GC and no loop lag, so not the bridge", (per.index[0], 950), xytext=(4, 820), fontsize=11.5,
             color=GREY, va="center", arrowprops=dict(arrowstyle="->", color=GREY))
ax4.annotate(f"{per.width.iloc[-1]:.0f} ms", (per.index[-1], per.width.iloc[-1]), xytext=(-45, -24),
           textcoords="offset points", fontsize=12, color=ORANGE)

note = (f"The bridge starts every device at the same moment, and only {C} reads run at once, so devices wait in line. "
        f"Lateness stays at a few ms and the read itself does not slow down; the cost is freshness: the last devices "
        f"publish ≈ {drain:.0f} ms after the first ({drain / PERIOD / 10:.0f} % of the {PERIOD} s period). The dashed model needs only N, the 32 slots and the read time. "
        "Each device schedules its next poll from its own last start, so its lateness adds up; devices at the back of "
        "the queue are a few ms later per cycle, so the burst widens (bottom right). "
        "Top and bottom right: gc.freeze() run, 60 cycles. Bottom left: snapshot-off runs, 60 windows per N.")
fig.text(0.5, 0.01, "\n".join(textwrap.wrap(note, 150)), ha="center", va="bottom", fontsize=12, color="#374151")
fig.tight_layout(rect=(0, 0.095, 1, 1), h_pad=2.5)
out = OUT / "5_bunching_evidence.png"
fig.savefig(out, dpi=200)
print(per.iloc[[0, 29, -1]].round(0).to_string())
print(out, f"spread={spread:.0f} ms drain={drain:.0f} ms q_med={q_med:.1f} ms n_break={n_break:.0f}")
