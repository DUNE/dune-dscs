"""Lateness study: the bridge's metrics snapshot (the three modes) and garbage collection.

Modes: 1 = normal use (no --metrics), 2 = snapshot on (every 5 s), 3 = snapshot off (--metrics-interval 1e9).
All figures go to figures/lateness_investigation/.
"""
import textwrap

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
import pandas as pd

from .common import BLUE, GREEN, GREY, INK, ORANGE, RED, RESULTS, out_dir, save, style

OFFLINE = RESULTS / "lateness_offline"   # offline timings: gc_cost.csv, snap_cost.csv
STYLE = {"font.size": 14, "axes.titlesize": 16, "axes.spines.top": False, "axes.spines.right": False,
         "legend.frameon": False}


def _out():
    return out_dir("lateness_investigation")


def _load(folder):
    return pd.read_csv(RESULTS / folder / "bridge_N1000.csv")


def _note(fig, text):
    fig.text(0.5, 0.01, "\n".join(textwrap.wrap(text, 135)), ha="center", va="bottom", fontsize=11, color="#374151")


@style()
def scheme(data=None):
    """Scheme: one bridge, two measurement paths (bridge snapshot vs our diagnostic), and what the mode switches."""
    fill = {BLUE: "#dbeafe", ORANGE: "#ffedd5", GREY: "#f3f4f6", INK: "#f3f4f6"}
    fig, ax = plt.subplots(figsize=(16, 16 * 44 / 100))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set_xlim(0, 100); ax.set_ylim(6, 50); ax.axis("off")

    def box(x, y, w, h, color, title, body, fs=17):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.5",
                                    fc=fill[color], ec=color, lw=3))
        ax.text(x + w / 2, y + h - 1.8, title, ha="center", va="top", fontsize=fs + 3, fontweight="bold", color=color)
        ax.text(x + w / 2, y + h - 6.0, body, ha="center", va="top", fontsize=fs, color=INK, linespacing=1.45)

    def arrow(a, b, color):
        ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="-|>", color=color, lw=3, mutation_scale=28))

    box(1, 20, 13, 16, INK, "BRIDGE", "polls\nN devices\nevery 5 s", fs=17)

    # continuous monitoring inside the bridge (on in modes 2 and 3)
    ax.add_patch(FancyBboxPatch((18, 14), 18, 28, boxstyle="round,pad=0.4,rounding_size=1.5",
                                fc="#fff7ed", ec=ORANGE, lw=3))
    ax.text(27, 40.6, "Continuous\nmonitoring", ha="center", va="top", fontsize=17, fontweight="bold", color=ORANGE,
            linespacing=1.15)
    ax.text(27, 34.8, "inside the bridge\n(--metrics)", ha="center", va="top", fontsize=13, color=GREY, linespacing=1.2)
    ax.text(27, 29.2, "• records every\n   poll's timings\n• loop-lag probe\n   every 100 ms", ha="center", va="top",
            fontsize=16, color=INK, linespacing=1.3)
    ax.text(27, 16.6, "cheap · always on\nin modes 2 and 3", ha="center", va="center", fontsize=13,
            fontweight="bold", color=ORANGE, linespacing=1.2)
    arrow((14.6, 28), (17.4, 28), GREY)

    # path A: bridge's own snapshot
    box(41, 29.5, 21, 16.5, ORANGE, "Bridge snapshot", "statistics of all stored\ntimings → file", fs=17)
    ax.text(51.5, 32.4, "bridge FROZEN\n≈ 0.1 ms per device", ha="center", va="center", fontsize=17, fontweight="bold",
            color=ORANGE, linespacing=1.3)
    box(65, 29.5, 10, 16.5, GREY, "JSON", "live\nview", fs=17)
    arrow((36.6, 34), (40.4, 37.5), ORANGE)
    arrow((62.6, 37.75), (64.4, 37.75), GREY)

    # path B: our diagnostic
    box(41, 7.5, 21, 18, BLUE, "Our diagnostic", "watches the bridge:\n• timings of every poll\n• loop lag (every 100 ms)\n• CPU, RAM, garbage coll.", fs=17)
    box(65, 7.5, 10, 18, BLUE, "CSV", "ALL our\nplots", fs=17)
    arrow((36.6, 22), (40.4, 16.5), BLUE)
    arrow((62.6, 16.25), (64.4, 16.25), BLUE)
    ax.text(38.6, 27.5, "same\ndata", ha="center", va="center", fontsize=13, color=INK, linespacing=1.1)

    # the mode switch on path A
    ax.add_patch(FancyBboxPatch((78.3, 13), 20.8, 35.5, boxstyle="round,pad=0.4,rounding_size=1.5",
                                fc="white", ec=ORANGE, lw=2, ls="--"))
    ax.text(88.75, 47, "THE MODE =\nhow often the\nsnapshot runs", ha="center", va="top", fontsize=18,
            fontweight="bold", color=ORANGE, linespacing=1.2)
    modes = [("Mode 2: snapshot ON", "every 5 s", ORANGE),
             ("Mode 3: snapshot OFF", "only at start + end", INK),
             ("Mode 1: normal use", "no --metrics:\nno monitoring, no snapshot\n(our diagnostic still runs)", GREY)]
    for i, (name, how, c) in enumerate(modes):
        y = 37.5 - i * 7.5
        ax.text(79.6, y, name, fontsize=17, fontweight="bold", color=c, va="top")
        ax.text(79.6, y - 2.8, how, fontsize=15, color=c, va="top", linespacing=1.2)
    ax.annotate("", xy=(78, 46.5), xytext=(56, 46.6), arrowprops=dict(arrowstyle="-", color=ORANGE, lw=2, ls="--",
                connectionstyle="arc3,rad=-0.12"))
    return save(fig, _out() / "0_metrics_scheme_simple.png", dpi=150, bbox_inches="tight", pad_inches=0.15)


@style(STYLE)
def metrics_evidence(data=None):
    """Loop lag in the three modes. Left: median per N over the first 5 min (scans new_bridge_scaling,
    new_bridge_nometrics_scan, new_bridge_normal_scan). Right: N = 1000 over time, from the three 25 min runs
    new_bridge_modes_25min/mode{1,2,3} (older runs as fallback)."""
    on, off = _load("new_bridge_scaling"), _load("new_bridge_nometrics_N1000")
    snap = pd.read_csv(OFFLINE / "snap_cost.csv")

    def lag_vs_n(folder):
        rows = []
        for n in snap.N:
            f = RESULTS / folder / f"bridge_N{n}.csv"
            if f.exists():  # windows 1-60, the same length as the snapshot-off scan
                rows.append({"N": n, "lag": pd.read_csv(f).head(60).loop_lag_max_ms.median()})
        return pd.DataFrame(rows, columns=["N", "lag"])

    lag_on, lag_off = lag_vs_n("new_bridge_scaling"), lag_vs_n("new_bridge_nometrics_scan")
    lag_normal = lag_vs_n("new_bridge_normal_scan")
    normal_csv = RESULTS / "new_bridge_normal_scan/bridge_N1000.csv"
    normal = pd.read_csv(normal_csv) if normal_csv.exists() else None
    l_on, l_off, l_normal = "Snapshot on (mode 2)", "Snapshot off (mode 3)", "Normal use, no --metrics (mode 1)"
    fig, (b, a) = plt.subplots(1, 2, figsize=(13, 5.4))
    b.plot(lag_on.N, lag_on.lag, "-o", color=ORANGE, lw=2.5, label=l_on)
    if len(lag_off) > 1:
        b.plot(lag_off.N, lag_off.lag, "-o", color=BLUE, lw=2.5, label=l_off)
    else:
        b.plot([1000], [off.loop_lag_max_ms.median()], "D", color=BLUE, ms=10, label=l_off)
    if len(lag_normal):
        b.plot(lag_normal.N, lag_normal.lag, "-s", color=GREEN, lw=2.5, label=l_normal)
    b.set_xlabel("Number of devices, N"); b.set_ylabel("Loop lag max (ms)")
    b.set_title("Typical value per N (median over 5 min)", loc="left"); b.set_ylim(0, 31)
    b.legend(loc="upper left", fontsize=15, handlelength=1.8)
    modes = RESULTS / "new_bridge_modes_25min"
    same_runs = all((modes / f"mode{m}/bridge_N1000.csv").exists() for m in (1, 2, 3))
    if same_runs:
        curves = [(pd.read_csv(modes / f"mode{m}/bridge_N1000.csv"), c) for m, c in ((2, ORANGE), (3, BLUE), (1, GREEN))]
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
    fig.tight_layout(w_pad=3)
    return save(fig, _out() / "1_metrics_evidence.png", dpi=200)


@style(STYLE)
def gc_timeline(data=None):
    """N = 1000, snapshot off, every GC timed (new_bridge_gclog_N1000): 2a symptoms only, 2 with the full GCs marked."""
    g = _load("new_bridge_gclog_N1000")
    ev = pd.read_csv(RESULTS / "new_bridge_gclog_N1000/gc_N1000.csv")
    ev = ev[ev.window > 0]

    # 2a. symptoms only (no GC marks): what we saw before knowing the cause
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
    fig.tight_layout()
    paths = [save(fig, _out() / "2a_symptoms.png", dpi=200)]

    # 2. the same run with every full GC marked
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
    _note(fig, "Every CPU spike and every ~650 ms loop freeze falls in a window with exactly one full GC, and no other window has one. "
               "Each full GC collected 0 objects. Lateness jumps only when the pause hits the moment the devices are due (2 of 5).")
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    paths.append(save(fig, _out() / "2_gc_timeline.png", dpi=200))
    return paths


@style(STYLE)
def gc_cost(data=None):
    """Left: full-GC pause vs N without/with gc.freeze() (new_bridge_nometrics_scan, new_bridge_gcfreeze_scan).
    Right: most late read over time at N = 1000 without/with gc.freeze()."""
    g = _load("new_bridge_gclog_N1000")
    gc_n = pd.read_csv(OFFLINE / "gc_cost.csv"); fz = _load("new_bridge_gcfreeze_N1000")
    evf = pd.read_csv(RESULTS / "new_bridge_gcfreeze_N1000/gc_N1000.csv"); evf = evf[evf.window > 0]
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5.4))

    def measured_gc(folder):
        """Full-GC pauses during the measured windows (warm-up excluded): median, min, max per N."""
        rows = []
        for n in gc_n.N:
            f = RESULTS / folder / f"gc_N{n}.csv"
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
    _note(fig, "Points = median, bars = min–max over 5 min. No point: no full GC happened in those 5 min "
               "(fewer devices → rarer full GCs).")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    return save(fig, _out() / "3_gc_cost_and_freeze.png", dpi=200)


@style()
def gc_explained(data=None):
    """Text slide: what garbage collection is, why it freezes the bridge, and the gc.freeze() fix (N = 1000).\n    Numbers: modes_25min/mode3 (no freeze, 23 full GCs ~650-740 ms) and bunching_10h (freeze, 984 full GCs\n    ~16 ms, max 23; gcfreeze_N1000: 24 ms); RAM flat 564 MB over 10 h."""
    light = "#cbd5e1"   # bridge working normally
    fig = plt.figure(figsize=(17, 9))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 100); ax.set_ylim(-4, 50); ax.axis("off")
    blocks = [
        (GREY, "What is garbage collection?",
         "Python frees most objects as soon as nothing uses them.\nObjects that point to each other (a cycle) are missed,\n"
         "so from time to time Python checks objects to find them.\nIt starts when enough new objects have piled up."),
        (ORANGE, "Problem in the bridge",
         "A full check looks at every object: ~3 million at N = 1000.\nIt takes ~650 ms, about once a minute,"
         " and the bridge\ncannot poll meanwhile. It frees nothing: the objects are\nthe bridge itself (address space, clients)."),
        (BLUE, "Fix: gc.freeze() after start-up",
         "Python stops checking the objects made at start-up.\nNew objects are still checked and freed as before.\n"
         "Full check: ~650 ms  →  < 25 ms.\nNo memory leak: RAM stayed flat over 10 h."),
    ]
    y = 48.5
    for color, title, body in blocks:
        ax.add_patch(Rectangle((2, y - 15.0), 0.6, 15.0, fc=color, ec="none"))
        ax.text(4, y, title, fontsize=25, fontweight="bold", color=color, va="top")
        ax.text(4, y - 4.0, body, fontsize=20, color=INK, va="top", linespacing=1.45)
        y -= 17.6

    # right: the bridge's single thread, without and with gc.freeze()
    bx = fig.add_axes([0.66, 0.17, 0.33, 0.66])
    rows = [("Default", "every ~65 s", 650, "650 ms", ORANGE), ("gc.freeze()", "every ~37 s", 20, "< 25 ms", BLUE)]
    for row, (label, often, pause, text, color) in enumerate(rows):
        yy = 1 - row
        t = 0
        while t < 2000:  # short slices = the bridge working normally
            bx.add_patch(Rectangle((t, yy - 0.28), 45, 0.56, fc=light, ec="none"))
            t += 70
        start = 600
        bx.add_patch(Rectangle((start - 10, yy - 0.34), pause + 20, 0.68, fc="white", ec="none"))
        bx.add_patch(Rectangle((start, yy - 0.34), pause, 0.68, fc=color, ec="none"))
        if pause > 100:
            bx.text(start + pause / 2, yy, text, ha="center", va="center", fontsize=20,
                    fontweight="bold", color="white")
        else:
            bx.annotate(text, (start + pause / 2, yy - 0.34), xytext=(start + 260, yy - 0.75), va="top",
                        fontsize=20, fontweight="bold", color=color, ha="center",
                        arrowprops=dict(arrowstyle="-", color=color, lw=1.5))
        bx.text(-40, yy + 0.1, label, ha="right", va="bottom", fontsize=21, fontweight="bold", color=color)
        bx.text(-40, yy - 0.05, often, ha="right", va="top", fontsize=18, color=color)
    bx.set_xlim(0, 2000); bx.set_ylim(-1.2, 1.5)
    bx.set_yticks([]); bx.set_xticks([0, 500, 1000, 1500, 2000]); bx.set_xlabel("Time (ms)", fontsize=19)
    bx.tick_params(labelsize=17)
    for s in ("top", "right", "left"):
        bx.spines[s].set_visible(False)
    bx.text(1000, 1.5, "The bridge during one full check (N = 1000)", ha="center", va="bottom", fontsize=19,
            color=INK)
    bx.add_patch(Rectangle((0, -1.9), 45, 0.2, fc=light, ec="none", clip_on=False))
    bx.text(70, -1.8, "bridge working normally", fontsize=18, va="center", color=GREY, clip_on=False)
    return save(fig, _out() / "4_gc_explained.png", dpi=150, bbox_inches="tight", pad_inches=0.2)
