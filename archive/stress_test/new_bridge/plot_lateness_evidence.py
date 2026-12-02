"""Figures for the lateness investigation (bridge metrics snapshot and garbage collection).
Modes: snapshot on (2), snapshot off = --metrics-interval 1e9 (3), normal use = no --metrics (1).

Run from anywhere with the plotting environment:
    ~/DSCS/opcua-env/bin/python new_bridge/plot_lateness_evidence.py
Writes figures/lateness_investigation/{1_metrics_evidence,2_gc_timeline,3_gc_cost_and_freeze}.png.
Reads results/new_bridge_scaling, new_bridge_nometrics_N1000, new_bridge_nometrics_scan (optional),
new_bridge_normal_scan (optional), new_bridge_modes_25min (optional, figure 1 right panel),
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
fig, (b, a) = plt.subplots(1, 2, figsize=(13, 5.4))
# left: typical value per N (first 5 min of every run, so all modes are compared over the same time)
b.plot(lag_on.N, lag_on.lag, "-o", color=ORANGE, lw=2.5, label=L_ON)
if len(lag_off) > 1:
    b.plot(lag_off.N, lag_off.lag, "-o", color=BLUE, lw=2.5, label=L_OFF)
else:
    b.plot([1000], [off.loop_lag_max_ms.median()], "D", color=BLUE, ms=10, label=L_OFF)
if len(lag_normal):
    b.plot(lag_normal.N, lag_normal.lag, "-s", color=GREEN, lw=2.5, label=L_NORMAL)
b.set_xlabel("Number of devices, N"); b.set_ylabel("Loop lag max (ms)")
b.set_title("Typical value per N (median over 5 min)", loc="left"); b.set_ylim(0, 31)
b.legend(loc="upper left", fontsize=15, handlelength=1.8)
# right: N = 1000 over time. Preferred: the three 25-min runs made back to back with identical settings
# (results/new_bridge_modes_25min/mode{1,2,3}); otherwise the older runs (snapshot on 25 min, others 5 min).
MODES = R / "results/new_bridge_modes_25min"
same_runs = all((MODES / f"mode{m}/bridge_N1000.csv").exists() for m in (1, 2, 3))
if same_runs:
    curves = [(pd.read_csv(MODES / f"mode{m}/bridge_N1000.csv"), c) for m, c in ((2, ORANGE), (3, BLUE), (1, GREEN))]
else:
    curves = [(on, ORANGE), (off, BLUE)] + ([(normal, GREEN)] if normal is not None else [])
for d, c in curves:
    a.plot(d.window * 5 / 60, d.loop_lag_max_ms.rolling(24, center=True, min_periods=12).median(), color=c, lw=2.5)
a.set_xlim(0, 25); a.set_ylim(0, 110)
a.set_xlabel("Time (min)"); a.set_ylabel("Loop lag max (ms)")
a.set_title("N = 1000 over time (smoothed over 2 min)", loc="left")
a.text(24.5, 104, "snapshot on grows for ~20 min" if same_runs else "snapshot on keeps growing",
       ha="right", va="top", fontsize=14, color=ORANGE)
if same_runs:
    a.text(11, 9, "modes 1 and 3\nstay flat", ha="left", va="bottom", fontsize=14, color="#4b5563")
else:
    a.text(5.3, 4, "modes 1 and 3:\nmeasured for 5 min", ha="left", va="bottom", fontsize=12, color="#4b5563")
fig.tight_layout(w_pad=3); fig.savefig(OUT / "1_metrics_evidence.png", dpi=200); plt.close(fig)

# ---------- 2. GC timeline ----------
g = load("new_bridge_gclog_N1000"); ev = pd.read_csv(R / "results/new_bridge_gclog_N1000/gc_N1000.csv")
ev = ev[ev.window > 0]

# 2a. The same run, symptoms only (no GC marks): what we saw before knowing the cause.
fig, axs = plt.subplots(3, 1, figsize=(13, 7.4), sharex=True)
calm = g[~g.window.isin(ev.window)]
spikes = g[g.window.isin(ev.window)]
for ax, col, lab, c, unit in [(axs[0], "cpu_percent", "CPU (%)", GREEN, "%"),
                              (axs[1], "loop_lag_max_ms", "Bridge blocked\n(ms)", GREY, " ms"),
                              (axs[2], "lateness_max_ms", "Most late\nread (ms)", BLUE, " ms")]:
    ax.plot(g.window, g[col], "-o", color=c, ms=3.5, lw=1.8)
    ax.set_ylabel(lab); ax.set_ylim(0, spikes[col].max() * 1.3); ax.grid(axis="y", alpha=0.3)
    ax.text(0.995, 0.93, f"usually ≈ {calm[col].median():.0f}{unit},  spikes up to {g[col].max():.0f}{unit}",
            transform=ax.transAxes, ha="right", va="top", fontsize=13, color="#374151",
            bbox=dict(fc="white", ec="none", alpha=0.85))
axs[2].set_xlabel("Time (5 s windows), 5 minutes in total")
axs[0].set_title("What we saw: N = 1000, short stalls about once a minute", loc="left")
fig.tight_layout(); fig.savefig(OUT / "2a_symptoms.png", dpi=200); plt.close(fig)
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
plot_measured(m_off, ORANGE, "o", "Without gc.freeze()")
if len(m_fz):
    plot_measured(m_fz, BLUE, "o", "With gc.freeze()")
else:
    a.plot([1000], [evf.duration_ms.median()], "o", color=BLUE, ms=10, label="With gc.freeze()")
a.set_yscale("log"); a.set_ylim(1, 2e4); a.set_xlim(0, 1050)  # same scale as the right panel
a.axvspan(0, 160, color="#e5e7eb", alpha=0.6, lw=0)  # small N: no full GC within the 5 min measured
a.text(80, 100, "no full GC recorded", ha="center", va="center", rotation=90, fontsize=13, color="#4b5563")
a.set_title("How long one full GC freezes the bridge", loc="left")
a.legend(loc="upper center", fontsize=15, handlelength=1.5)
b.plot(g.window, g.lateness_max_ms, "-o", color=ORANGE, ms=3.5, lw=1.8, label=f"Without gc.freeze(): worst {g.lateness_max_ms.max():.0f} ms")
b.plot(fz.window, fz.lateness_max_ms, "-o", color=BLUE, ms=3.5, lw=1.8, label=f"With gc.freeze(): worst {fz.lateness_max_ms.max():.0f} ms")
b.set_yscale("log"); b.set_ylim(1, 2e4)
b.set_xlabel("Time (5 s windows)"); b.set_ylabel("Most late device read (ms)")
b.set_title("How late reads start, N = 1000", loc="left"); b.legend(loc="upper center", fontsize=15, handlelength=1.5)
a.set_xlabel("Devices, N"); a.set_ylabel("Bridge frozen per full GC (ms)")
nogc = lambda m: max((n for n in gcN.N if n < m.N.min()), default=None) if len(m) else None
n_off, n_fz = nogc(m_off), nogc(m_fz)
lim = (f"N ≤ {n_off}" if n_off else "") + (f" (≤ {n_fz} with gc.freeze())" if n_fz and n_fz != n_off else "")
note(fig, "Points = median, bars = min–max over 5 min. No point: no full GC happened in those 5 min "
          "(fewer devices → rarer full GCs).")
fig.tight_layout(rect=(0, 0.05, 1, 1)); fig.savefig(OUT / "3_gc_cost_and_freeze.png", dpi=200); plt.close(fig)
print(OUT)
