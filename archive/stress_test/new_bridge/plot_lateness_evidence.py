"""Figures for the lateness investigation (bridge metrics snapshot and garbage collection).
Modes: snapshot on (2), snapshot off = --metrics-interval 1e9 (3), normal use = no --metrics (1).

Run from anywhere with the plotting environment:
    ~/DSCS/opcua-env/bin/python new_bridge/plot_lateness_evidence.py
Writes figures/lateness_investigation/{1_metrics_evidence,2_gc_timeline,3_gc_cost_and_freeze}.png.
Reads results/new_bridge_scaling, new_bridge_nometrics_N1000, new_bridge_nometrics_scan (optional),
new_bridge_normal_scan (optional),
new_bridge_gclog_N1000, new_bridge_gcfreeze_N1000 and the offline timings in results/lateness_offline.
"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from pathlib import Path
R = Path(__file__).resolve().parents[1]  # archive/stress_test
S = R / "results/lateness_offline"  # offline timings: gc_cost.csv, snap_cost.csv
OUT = R / "figures/lateness_investigation"; OUT.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, GREEN, GREY, RED = "#2563eb", "#d97706", "#059669", "#6b7280", "#dc2626"
plt.rcParams.update({"font.size": 14, "axes.titlesize": 16, "axes.spines.top": False,
                     "axes.spines.right": False, "legend.frameon": False})
load = lambda d: pd.read_csv(R / "results" / d / "bridge_N1000.csv")
import textwrap
note = lambda fig, t: fig.text(0.5, 0.01, "\n".join(textwrap.wrap(t, 135)), ha="center", va="bottom", fontsize=11, color="#374151")

# ---------- 1. Metrics snapshot: on / off / normal use ----------
on, off = load("new_bridge_scaling"), load("new_bridge_nometrics_N1000")
snap = pd.read_csv(S / "snap_cost.csv")
def lag_vs_n(folder):
    rows = []
    for n in snap.N:
        f = R / "results" / folder / f"bridge_N{n}.csv"
        if f.exists():  # windows 1-60, the same length as the snapshot-off scan
            rows.append({"N": n, "lag": pd.read_csv(f).head(60).loop_lag_max_ms.median()})
    return pd.DataFrame(rows, columns=["N", "lag"])
lag_on, lag_off = lag_vs_n("new_bridge_scaling"), lag_vs_n("new_bridge_nometrics_scan")
lag_normal = lag_vs_n("new_bridge_normal_scan")  # bridge without --metrics (diagnostic --no-bridge-metrics)
normal_csv = R / "results/new_bridge_normal_scan/bridge_N1000.csv"
normal = pd.read_csv(normal_csv) if normal_csv.exists() else None
L_ON, L_OFF, L_NORMAL = "Snapshot on (mode 2)", "Snapshot off (mode 3)", "Normal use, no --metrics (mode 1)"
fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5.4))
curves = [(on.head(60), ORANGE, L_ON), (off, BLUE, L_OFF)] + ([(normal.head(60), GREEN, L_NORMAL)] if normal is not None else [])
for d, c, lab in curves:
    a.plot(d.window, d.loop_lag_max_ms.rolling(9, center=True, min_periods=1).median(), color=c, lw=2.5, label=lab)
a.set_ylim(0, 60); a.set_xlim(1, 60)
a.set_xlabel("Measurement window"); a.set_ylabel("Loop lag max (ms)")
a.set_title("N = 1000", loc="left"); a.legend(loc="upper right", fontsize=11.5)
b.plot(lag_on.N, lag_on.lag, "-o", color=ORANGE, lw=2.5, label=L_ON)
if len(lag_off) > 1:
    b.plot(lag_off.N, lag_off.lag, "-o", color=BLUE, lw=2.5, label=L_OFF)
else:
    b.plot([1000], [off.loop_lag_max_ms.median()], "D", color=BLUE, ms=10, label=L_OFF)
if len(lag_normal):
    b.plot(lag_normal.N, lag_normal.lag, "-s", color=GREEN, lw=2.5, label=L_NORMAL)
b.set_xlabel("Number of devices, N"); b.set_ylabel("Loop lag max (ms)")
b.set_title("Loop lag vs N (median of 60 windows)", loc="left"); b.set_ylim(bottom=0); b.legend(loc="upper left", fontsize=11.5)
fig.tight_layout(); fig.savefig(OUT / "1_metrics_evidence.png", dpi=200); plt.close(fig)

# ---------- 2. GC timeline ----------
g = load("new_bridge_gclog_N1000"); ev = pd.read_csv(R / "results/new_bridge_gclog_N1000/gc_N1000.csv")
ev = ev[ev.window > 0]
fig, axs = plt.subplots(3, 1, figsize=(13, 7.4), sharex=True)
for ax, col, lab, c in [(axs[0], "cpu_percent", "CPU (%)", GREEN), (axs[1], "loop_lag_max_ms", "Loop lag\nmax (ms)", GREY),
                        (axs[2], "lateness_max_ms", "Lateness\nmax (ms)", BLUE)]:
    for w in ev.window:
        ax.axvspan(w - 0.5, w + 0.5, color=RED, alpha=0.18, lw=0)
    ax.plot(g.window, g[col], "-o", color=c, ms=3.5, lw=1.8)
    ax.set_ylabel(lab); ax.set_ylim(bottom=0); ax.grid(axis="y", alpha=0.3)
for _, e in ev.iterrows():
    axs[0].text(e.window, 31, f"full GC\n{e.duration_ms:.0f} ms", ha="center", va="bottom", color=RED, fontsize=11, fontweight="bold")
axs[0].set_ylim(0, 40)
for w in ev.window:
    v = g.loc[g.window == w, "lateness_max_ms"].item()
    axs[2].text(w + 0.8, max(v, 30) + 20, "hit" if v > 100 else "missed", color=RED if v > 100 else GREY, fontsize=11)
axs[2].set_xlabel("Measurement window (5 s each)")
axs[0].set_title("N = 1000, snapshot off (mode 3), every garbage collection timed (--log-gc)", loc="left")
note(fig, "Every CPU spike and every ~650 ms loop freeze falls in a window with exactly one full GC, and no other window has one. "
          "Each full GC collected 0 objects. Lateness jumps only when the pause hits the moment the devices are due (2 of 5).")
fig.tight_layout(rect=(0, 0.08, 1, 1)); fig.savefig(OUT / "2_gc_timeline.png", dpi=200); plt.close(fig)

# ---------- 3. GC cost vs N and the freeze test ----------
gcN = pd.read_csv(S / "gc_cost.csv"); fz = load("new_bridge_gcfreeze_N1000")
evf = pd.read_csv(R / "results/new_bridge_gcfreeze_N1000/gc_N1000.csv"); evf = evf[evf.window > 0]
fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5.4))
a.plot(gcN.N, gcN.gc_ms, "-o", color=RED, lw=2.5, label="One full GC, bridge just started (offline)")
def measured_gc(folder):
    """Full-GC pauses during the measured windows (warm-up excluded): median, min, max per N."""
    rows = []
    for n in gcN.N:
        f = R / "results" / folder / f"gc_N{n}.csv"
        if f.exists():
            d = pd.read_csv(f); d = d[d.window > 0].duration_ms
            if len(d):
                rows.append({"N": n, "med": d.median(), "lo": d.min(), "hi": d.max(), "count": len(d)})
    return pd.DataFrame(rows, columns=["N", "med", "lo", "hi", "count"])
def plot_measured(m, color, marker, label):
    a.errorbar(m.N, m.med, yerr=[m.med - m.lo, m.hi - m.med], fmt=marker, color=color, ms=9, lw=2.0,
               capsize=4, ls="-", label=label)
m_off = measured_gc("new_bridge_nometrics_scan")  # snapshot off, --log-gc, every N
m_fz = measured_gc("new_bridge_gcfreeze_scan")     # --gc-freeze at every N (optional)
plot_measured(m_off, "black", "D", "Measured in the running bridge (median, min–max)")
if len(m_fz):
    plot_measured(m_fz, BLUE, "s", "Same, after gc.freeze()")
else:
    a.plot([1000], [evf.duration_ms.median()], "s", color=BLUE, ms=10, label="Same, after gc.freeze() (N = 1000 only)")
for n in (10, 1000):
    r = gcN[gcN.N == n].iloc[0]
    a.annotate(f"{r.objects / 1e6:.1f} M objects", (n, r.gc_ms), xytext=(-10 if n == 10 else -45, 34 if n == 10 else -42),
               textcoords="offset points", fontsize=12)
a.set_xlabel("Number of devices, N"); a.set_ylabel("Full GC pause (ms)"); a.set_ylim(0, 720)
a.set_title("Pause grows with N (≈ 0.3 ms per device)", loc="left")
h, l = a.get_legend_handles_labels(); order = sorted(range(len(l)), key=lambda i: ("offline" not in l[i], "freeze" in l[i]))
a.legend([h[i] for i in order], [l[i] for i in order], loc="upper left", fontsize=11.5)
b.plot(g.window, g.lateness_max_ms, "-o", color=ORANGE, ms=3.5, lw=1.8, label=f"Before: worst {g.lateness_max_ms.max():.0f} ms")
b.plot(fz.window, fz.lateness_max_ms, "-o", color=BLUE, ms=3.5, lw=1.8, label=f"With gc.freeze(): worst {fz.lateness_max_ms.max():.0f} ms")
b.set_yscale("log"); b.set_ylim(1, 1500)
b.set_xlabel("Measurement window (5 s each)"); b.set_ylabel("Lateness max per window (ms, log)")
b.set_title("The fix: freeze the start-up objects", loc="left"); b.legend(loc="upper right")
none = ", ".join(str(n) for n in gcN.N if n not in set(m_off.N))
note(fig, "gc.freeze() moved 3.1 M start-up objects (OPC UA address space, clients) out of the collector's reach. "
          "Full GCs still run about once a minute but take 21–26 ms instead of 640–670 ms; CPU spikes (28 %) disappear. "
          f"Measured points: snapshot-off runs, 60 windows (5 min) per N; no full GC happened in that time at N = {none}.")
fig.tight_layout(rect=(0, 0.1, 1, 1)); fig.savefig(OUT / "3_gc_cost_and_freeze.png", dpi=200); plt.close(fig)
print(OUT)
