"""The start burst ("bunching"): all devices start together and queue for the 32 read slots.

Short evidence: results/new_bridge_gcfreeze_N1000 (60 cycles) and new_bridge_nometrics_scan (every N).
Long runs (--log-polls): new_bridge_bunching_long (2.5 h), new_bridge_bunching_10h.
"""
import sys

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import LogNorm
import numpy as np
import pandas as pd

from .common import (BLUE, DUNE, GREEN, GREY, INK, ORANGE, PURPLE, RED, RESULTS, SLIDE, STYLE_14, STYLE_DUNE,
                     out_dir, period, polls_file, save, settings, style)

BIN_S = 0.25   # peak-load bin


@style(STYLE_14, {"axes.labelsize": 14, "legend.handlelength": 1.6})
def evidence(data=None):
    """Figure 5 (2 x 2): (a) one typical cycle at N = 1000, (b) queue, read time and lateness by position in the
    burst with the model, (c) longest queue time vs N with the same model, (d) per cycle: burst width, queue time,
    last value in OPC UA."""
    start_c, done_c, queue_c, read_c, width_c, late_c = ORANGE, BLUE, RED, GREEN, ORANGE, PURPLE
    ms = 6
    run = RESULTS / "new_bridge_gcfreeze_N1000"
    conc = settings(run, 1000)["concurrency"]
    p = pd.read_csv(run / "polls_N1000.csv")
    p = p[p.error.isna()].copy()
    p["start_ms"] = (p.start_unix_s - p.groupby("cycle").start_unix_s.transform("min")) * 1000
    p["finish_ms"] = p.start_ms + p.total_ms
    p["rank"] = p.groupby("cycle").start_unix_s.rank(method="first").astype(int)
    p["frank"] = p.groupby("cycle").finish_ms.rank(method="first").astype(int)
    read_ms = p.query_ms.median()

    fig, ((a, b), (c, d)) = plt.subplots(2, 2, figsize=(16, 11.5))

    # (a) one typical cycle
    s = p.groupby("rank").start_ms.median(); f = p.groupby("frank").finish_ms.median()
    spread, drain = p.groupby("cycle").start_ms.max().median(), p.groupby("cycle").finish_ms.max().median()
    a.plot(s.values, s.index, color=start_c, label="poll started")
    a.plot(f.values, f.index, color=done_c, label="value in OPC UA")
    a.text(spread + 20, 1000, f"{spread:.0f} ms", color=start_c, fontsize=14, weight="bold", va="center")
    a.text(drain + 20, 1000, f"{drain:.0f} ms", color=done_c, fontsize=14, weight="bold", va="center")
    a.set_xlim(0, 1000); a.set_ylim(0, 1150)
    a.set_xlabel("Time (ms)"); a.set_ylabel("Devices")
    a.legend(loc="lower right")

    # (b) by position in the burst
    bins = np.arange(0, 1001, 50); x = (bins[:-1] + bins[1:]) / 2
    g = p.groupby(pd.cut(p["rank"], bins), observed=True)
    b.fill_between(x, g.queue_ms.quantile(0.05), g.queue_ms.quantile(0.95), color=queue_c, alpha=0.15, lw=0,
                   label="queue time, 5–95 %")
    b.plot(x, g.queue_ms.median(), "o-", color=queue_c, ms=ms, label="queue time, median")
    b.plot(x, g.query_ms.median(), "o-", color=read_c, ms=ms, label="read time, median")
    b.plot(x, g.lateness_ms.median(), "o-", color=late_c, ms=ms - 2, label="lateness, median")
    xm = np.arange(0, 1001)
    b.plot(xm, np.maximum(0, xm - conc) / conc * read_ms, "--", color=INK, lw=2, label="model")
    b.set_xlim(0, 1000); b.set_ylim(0, 750)
    b.set_xlabel("Position in the burst"); b.set_ylabel("Time (ms)")
    b.legend(loc="upper left")

    # (c) versus N
    rows = []
    for n in (10, 110, 210, 310, 410, 510, 610, 710, 810, 910, 1000):
        path = RESULTS / f"new_bridge_nometrics_scan/bridge_N{n}.csv"
        if path.exists():
            w = pd.read_csv(path).head(60)
            rows.append({"N": n, "max": w.queue_max_ms.median(), "p95": w.queue_p95_ms.median(),
                         "read": w.query_median_ms.median()})
    v = pd.DataFrame(rows)
    c.plot(v.N, v["max"], "o-", color=queue_c, ms=ms + 1, label="queue time, maximum")
    c.plot(v.N, v["p95"], "s-", color=queue_c, ms=ms, alpha=0.45, label="queue time, 95th percentile")
    c.plot(v.N, np.maximum(0, v.N - conc) / conc * v["read"], "--", color=INK, lw=2, label="model")
    c.set_xlim(0, 1050); c.set_ylim(0, 700)
    c.set_xlabel("Number of devices N"); c.set_ylabel("Time (ms)")
    c.legend(loc="upper left")

    # (d) per cycle (cycle 1 left out: slow emulator replies at start-up, 2.6 s)
    cyc = p.groupby("cycle")
    per = pd.DataFrame({"width": cyc.start_ms.max(), "drain": cyc.finish_ms.max(), "q95": cyc.queue_ms.quantile(0.95)}).iloc[1:]
    d.plot(per.index, per.drain, "o-", color=done_c, ms=ms - 1, label="last value in OPC UA")
    d.plot(per.index, per.q95, "o-", color=queue_c, ms=ms - 1, label="queue time, 95th percentile")
    d.plot(per.index, per.width, "o-", color=width_c, ms=ms - 1, label="burst width")
    d.set_xlim(0, per.index.max() + 1); d.set_ylim(0, 1100)
    d.set_xlabel("Cycle (5 s each)"); d.set_ylabel("Time (ms)")
    d.legend(loc="upper right")

    titles = ["A typical 5 s cycle, N = 1000", f"Only the queue grows ({conc} read slots)",
              "Same model at every N", "The burst slowly spreads out"]
    for ax, title in zip((a, b, c, d), titles):
        ax.set_title(title, loc="left", fontsize=16)
    fig.tight_layout(h_pad=2.5)
    print(f"spread={spread:.0f} ms drain={drain:.0f} ms read={read_ms:.1f} ms")
    return save(fig, out_dir("lateness_investigation") / "5_bunching_evidence_simple.png", dpi=200)



@style(STYLE_14, {"axes.labelsize": 17, "xtick.labelsize": 15, "ytick.labelsize": 15, "legend.fontsize": 16})
def evidence_simple(data=None):
    """Figure 5s (1 x 2, slide), two versions: 5s_bunching_simple_a.png (left with arrivals) and _b (starts only).
    Left: filled histogram of poll starts (and of values arriving in OPC UA) in a typical 5 s cycle at N = 1000,
    devices per 10 ms in one typical cycle (closest to the median width and last-value time of cycles 2-60). Right: per position in the burst, the read stays ~20 ms and only
    the wait for a free slot grows (median and 5-95 %)."""
    run = RESULTS / "new_bridge_gcfreeze_N1000"
    conc = settings(run, 1000)["concurrency"]
    p = pd.read_csv(run / "polls_N1000.csv")
    p = p[p.error.isna()].copy()
    p["start_ms"] = (p.start_unix_s - p.groupby("cycle").start_unix_s.transform("min")) * 1000
    p["finish_ms"] = p.start_ms + p.total_ms
    p["rank"] = p.groupby("cycle").start_unix_s.rank(method="first").astype(int)
    later = p[p.cycle > p.cycle.min()]           # cycle 1: slow emulator replies at start-up
    per = later.groupby("cycle").agg(width=("start_ms", "max"), last=("finish_ms", "max"))
    med = per.median()
    typical = ((per.width - med.width).abs() / med.width + (per["last"] - med["last"]).abs() / med["last"]).idxmin()
    one = later[later.cycle == typical]          # the cycle closest to the median width and last-value time
    spread, drain = one.start_ms.max(), one.finish_ms.max()
    edges = np.arange(0, 1001, 10)
    print(f"typical cycle {typical}: starts within {spread:.0f} ms, last value {drain:.0f} ms "
          f"(medians {med.width:.0f} / {med['last']:.0f} ms)")

    bins = np.arange(0, 1001, 50); x = (bins[:-1] + bins[1:]) / 2
    g = p.groupby(pd.cut(p["rank"], bins), observed=True)

    paths = []
    for version, arrivals in (("a", True), ("b", False)):
        fig, (a, b) = plt.subplots(1, 2, figsize=(16, 6.5))

        a.hist(one.start_ms, bins=edges, color=ORANGE, alpha=0.85, label="polls starting")
        if arrivals:
            a.hist(one.finish_ms, bins=edges, color=BLUE, alpha=0.6, label="values arriving in OPC UA")
        top = a.get_ylim()[1]
        a.annotate(f"all started after {spread:.0f} ms", (spread, top * 0.02), xytext=(spread + 60, top * 0.6),
                   color=ORANGE, fontsize=17, weight="bold", arrowprops=dict(arrowstyle="-", color=ORANGE, lw=1.5))
        if arrivals:
            a.annotate(f"last value after {drain:.0f} ms", (drain, top * 0.02), xytext=(drain + 20, top * 0.35),
                       color=BLUE, fontsize=17, weight="bold", ha="center",
                       arrowprops=dict(arrowstyle="-", color=BLUE, lw=1.5))
        a.set_xlim(0, 1000)
        a.set_xlabel("Time since the cycle started (ms)"); a.set_ylabel("Devices per 10 ms")
        a.legend(loc="upper right")
        a.set_title("All devices start together, N = 1000", loc="left", fontsize=19)

        b.fill_between(x, g.queue_ms.quantile(0.05), g.queue_ms.quantile(0.95), color=RED, alpha=0.15, lw=0,
                       label="waiting, 5–95 %")
        b.plot(x, g.queue_ms.median(), "o-", color=RED, lw=3, ms=7, label="waiting for a free slot, median")
        b.plot(x, g.query_ms.median(), "o-", color=GREEN, lw=3, ms=7, label="reading the device, median")
        b.set_xlim(0, 1000); b.set_ylim(0, 750)
        b.set_xlabel("Position in the start burst"); b.set_ylabel("Time (ms)")
        b.legend(loc="upper left")
        b.set_title(f"Only the waiting grows ({conc} read slots)", loc="left", fontsize=19)

        fig.tight_layout(w_pad=3)
        paths.append(save(fig, out_dir("lateness_investigation") / f"5s_bunching_simple_{version}.png", dpi=200))
    return paths

def _circular_width(phases, per):
    """Burst width: period minus the largest empty gap (handles a burst drifting past the end of the period)."""
    x = np.sort(phases)
    gaps = np.diff(np.concatenate([x, [x[0] + per]]))
    return per - gaps.max()


def per_cycle(data):
    """Per cycle (each device's k-th poll) of a --log-polls run: burst width, queue wait (median, 95 %), read time,
    peak load (starts in the busiest 250 ms bin / even spread). Returns (table, polls, N, period, concurrency)."""
    path, n = polls_file(data)
    st = settings(data, n)
    per, conc = st["period_s"], st["concurrency"]
    p_all = pd.read_csv(path, usecols=["cycle", "start_phase_s", "queue_ms", "query_ms", "error"])
    p = p_all[p_all.error.isna()]
    bins = np.arange(0, per + BIN_S / 2, BIN_S)
    even = n * BIN_S / per
    rows = []
    for k, g in p.groupby("cycle"):
        if len(g) < 0.95 * n:  # last, incomplete cycle
            continue
        counts, _ = np.histogram(g.start_phase_s, bins=bins)
        rows.append({"cycle": k, "minutes": k * per / 60,
                     "width_ms": _circular_width(g.start_phase_s.values, per) * 1000,
                     "queue_med_ms": g.queue_ms.median(), "queue_p95_ms": g.queue_ms.quantile(0.95),
                     "read_ms": g.query_ms.median(), "peak_load": counts.max() / even})
    return pd.DataFrame(rows), p_all, n, per, conc


@style({"font.size": 13, "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False})
def long_run(data):
    """Diagnostic figure of a long --log-polls run: burst width, queue wait, peak load and a start-phase heat map
    per cycle, with the 'queue gone' and 'evenly spread' thresholds. Also writes bunching_over_time_N<N>.csv."""
    c, p, n, per, conc = per_cycle(data)
    p = p[p.error.isna()]
    work_ms = n / conc * c.read_ms.median()
    out = out_dir(data.name)
    c.round(3).to_csv(out / f"bunching_over_time_N{n}.csv", index=False)
    print(out / f"bunching_over_time_N{n}.csv")

    def first(mask):
        hit = c[mask & mask.iloc[::-1].cummin().iloc[::-1]]  # first cycle after which it stays true
        return None if hit.empty else hit.iloc[0]
    gone = first(c.queue_p95_ms < c.read_ms.median())
    flat = first(c.peak_load < 1.5)

    fig, axs = plt.subplots(4, 1, figsize=(13, 14), sharex=True,
                            gridspec_kw={"height_ratios": [1.3, 1, 1, 1.3]})
    a, b, d, h = axs
    a.plot(c.minutes, c.width_ms, color=ORANGE, lw=2.2, label="burst width (first to last start)")
    a.axhline(work_ms, color=INK, ls="--", lw=1.5, label=f"work per cycle: {n}/{conc} × read ≈ {work_ms:.0f} ms")
    a.axhline(per * 1000, color=GREY, ls=":", lw=1.5, label=f"whole period ({per:g} s)")
    a.set_ylabel("Burst width (ms)"); a.set_ylim(0, per * 1000 * 1.05); a.legend(loc="upper left", fontsize=11.5)
    a.set_title(f"Does the start burst dissolve by itself? N = {n}, {len(c)} cycles", loc="left", fontsize=15)
    b.plot(c.minutes, c.queue_p95_ms, color=RED, lw=2, label="queue wait, 95 %")
    b.plot(c.minutes, c.queue_med_ms, color=RED, lw=1.5, alpha=0.5, label="queue wait, median")
    b.axhline(c.read_ms.median(), color=GREEN, ls="--", lw=1.5, label=f"one read ({c.read_ms.median():.0f} ms)")
    b.set_ylabel("Queue wait (ms)"); b.set_ylim(0, c.queue_p95_ms.iloc[1:].max() * 1.15 if len(c) > 1 else None); b.legend(loc="upper right", fontsize=11.5)
    d.plot(c.minutes, c.peak_load, color=BLUE, lw=2)
    d.axhline(1, color=GREY, ls=":", lw=1.5); d.axhline(1.5, color=BLUE, ls="--", lw=1, alpha=0.6)
    d.set_yscale("log"); d.set_ylabel(f"Peak load\n(busiest {BIN_S * 1000:.0f} ms / even)")
    d.text(c.minutes.iloc[-1], 1.5, "1.5 = 'evenly spread'", ha="right", va="bottom", fontsize=11, color=BLUE)
    H = np.array([np.histogram(g.start_phase_s, bins=np.linspace(0, per, 201))[0]
                  for k, g in p.groupby("cycle") if k in set(c.cycle)])
    h.imshow(H.T, aspect="auto", origin="lower", cmap="magma_r",
             extent=[c.minutes.iloc[0], c.minutes.iloc[-1], 0, per], interpolation="nearest")
    h.set_ylabel("Start time within\nthe period (s)"); h.set_xlabel("Time since measurement start (min)")
    for row, label, col in ((gone, "queue gone", RED), (flat, "evenly spread", BLUE)):
        if row is not None:
            for ax in axs:
                ax.axvline(row.minutes, color=col, lw=1.2, alpha=0.7)
            a.text(row.minutes, per * 1000 * 1.02, f" {label}: {row.minutes:.0f} min (cycle {int(row.cycle)})",
                   color=col, fontsize=11.5, va="top", rotation=0)
    fig.tight_layout()
    print(f"width: {c.width_ms.iloc[0]:.0f} -> {c.width_ms.iloc[-1]:.0f} ms | queue p95: {c.queue_p95_ms.iloc[0]:.0f} -> "
          f"{c.queue_p95_ms.iloc[-1]:.0f} ms | peak load: {c.peak_load.iloc[0]:.1f} -> {c.peak_load.iloc[-1]:.1f}")
    print("queue gone:", "not reached" if gone is None else f"{gone.minutes:.1f} min (cycle {int(gone.cycle)})")
    print("evenly spread:", "not reached" if flat is None else f"{flat.minutes:.1f} min (cycle {int(flat.cycle)})")
    return save(fig, out / f"bunching_over_time_N{n}.png", dpi=160)


def _panel(ax, tag):
    ax.text(0.06, 0.95, f"({tag})", transform=ax.transAxes, va="top", ha="left", fontsize=20, weight="bold")


def _draw_queue(ax, c, wait, done, tag="a"):
    ax.plot(c.t, wait, color=DUNE[1], label="95th percentile")
    ax.axvline(done * c.t_scale, color="k", ls=":", lw=2, label=rf"queue empty, $t \approx$ {done:.0f} min")
    ax.set_xlim(0, c.t.iloc[-1]); ax.set_ylim(0, wait.max() * 1.2)
    ax.set_ylabel("Queue time (ms)")
    ax.legend(loc="upper right"); _panel(ax, tag)


def _draw_width(ax, c, per, snaps=None, colors=None, tag="b"):
    ax.plot(c.t, c.width_ms / 1000, color=DUNE[6], label="burst width")
    ax.axhline(per, color="k", ls="--", lw=2, label=f"period {per:g} s")
    if snaps is not None:
        for s, col in zip(snaps, colors):
            ax.plot(s.t, s.width_ms / 1000, "o", ms=13, color=col, mec="white", mew=2, zorder=3, clip_on=False)
    ax.set_xlim(0, c.t.iloc[-1]); ax.set_ylim(0, per * 1.35)
    ax.set_ylabel("Burst width (s)"); ax.set_xlabel(c.t_label)
    ax.legend(loc="upper right", ncol=2, columnspacing=1.2, handlelength=1.6); _panel(ax, tag)


@style(STYLE_DUNE)
def slide(data):
    """Slides of a long run (16:9, DUNE style): 1_wait (queue time, 95 % per cycle, 1 min running median),
    2_spread (burst width), bunching_slide (both + start-time distributions at a few moments)."""
    c, p, n, per, _ = per_cycle(data)
    c = c.round(3)  # as in bunching_over_time_N<N>.csv, which this slide used to read
    out = out_dir(data.name)
    long_run_ = c.minutes.iloc[-1] > 300  # runs longer than 5 h in hours
    c.t_scale, c.t_label = (1 / 60, "Time (h)") if long_run_ else (1, "Time (min)")
    c["t"] = c.minutes * c.t_scale

    # 1 min running median of the per-cycle 95th percentile hides single-cycle emulator stalls (Weber03);
    # queue empty = first cycle where it drops below two read times
    wait = c.queue_p95_ms.rolling(round(60 / per), center=True, min_periods=1).median()
    done = c.minutes[wait < 2 * c.read_ms.median()].iloc[0]

    fig, ax = plt.subplots(figsize=SLIDE)
    _draw_queue(ax, c, wait, done); ax.set_xlabel(c.t_label)
    paths = [save(fig, out / "1_wait.png", dpi=150)]
    fig, ax = plt.subplots(figsize=SLIDE)
    _draw_width(ax, c, per)
    paths.append(save(fig, out / "2_spread.png", dpi=150))

    snap_min = [0, 20, 120, 300, c.minutes.iloc[-1]] if long_run_ else [0, 5, 20, 60, c.minutes.iloc[-1]]
    snaps = [c.iloc[(c.minutes - m).abs().argmin()] for m in snap_min]
    colors = DUNE[:5]
    p = p[p.cycle.isin({int(s.cycle) for s in snaps})]

    fig = plt.figure(figsize=SLIDE)
    gs = fig.add_gridspec(2, 2, width_ratios=[1.15, 1], wspace=0.12, hspace=0.07)
    aq = fig.add_subplot(gs[0, 0]); aw = fig.add_subplot(gs[1, 0], sharex=aq); ad = fig.add_subplot(gs[:, 1])
    _draw_queue(aq, c, wait, done); aq.tick_params(labelbottom=False)
    _draw_width(aw, c, per, snaps, colors)
    aq.legend(loc="upper right", fontsize=15); aw.legend(loc="upper right", ncol=2, fontsize=15, columnspacing=1.0)

    # (c) start-phase histograms, 20 ms bins, normalised to peak, vertically offset
    bins = np.arange(0, per + 1e-9, 0.02)
    for i, (s, col) in enumerate(zip(snaps, colors)):
        y0 = 1.1 * (len(snaps) - 1 - i)
        h, _ = np.histogram(p.start_phase_s[p.cycle == s.cycle], bins=bins)
        ad.stairs(y0 + h / h.max(), bins, baseline=y0, fill=True, color=col, alpha=0.3, lw=0)
        ad.stairs(y0 + h / h.max(), bins, baseline=y0, color=col, lw=2)
        lab = "start" if s.minutes < 1 else f"{s.minutes:.0f} min" if s.minutes < 120 else f"{s.minutes / 60:.1f} h"
        ad.text(per * 1.02, y0 + 0.4, lab, ha="left", va="center", fontsize=18, color=col, weight="bold",
                clip_on=False)
    ad.set_xlim(0, per); ad.set_ylim(-0.15, 1.1 * len(snaps) + 0.6)
    ad.tick_params(axis="y", which="both", left=False, right=False, labelleft=False)
    ad.set_xlabel("Start time within period (s)"); ad.set_ylabel("Devices starting (normalised)")
    _panel(ad, "c")
    paths.append(save(fig, out / "bunching_slide.png", dpi=150))
    return paths


def _waiting(arrivals_ms, slots=32, read_ms=10.0, t_end=400.0):
    """Devices waiting for a free slot vs time (first come, first served)."""
    free = np.zeros(slots)
    starts = []
    for a in np.sort(arrivals_ms):
        i = free.argmin(); s = max(a, free[i]); free[i] = s + read_ms; starts.append(s)
    t = np.arange(0, t_end, 0.5)
    arr, st = np.sort(arrivals_ms), np.sort(starts)
    return t, np.searchsorted(arr, t, side="right") - np.searchsorted(st, t, side="right"), max(np.array(starts) - np.sort(arrivals_ms))


@style(STYLE_DUNE)
def schematic(data):
    """Explanations (DUNE style): schematic_queue (simulated: 1000 devices on 32 slots, all at once vs spread over
    0.8 s) and schematic_clock (the 5 s period as a clock, measured start times at a few moments of the run)."""
    out = out_dir(data.name)
    # queue
    fig, axs = plt.subplots(1, 2, figsize=SLIDE, sharey=True)
    rng = np.random.default_rng(1)
    cases = [(np.zeros(1000), "All 1000 devices start together", DUNE[1]),
             (rng.uniform(0, 800, 1000), "The same 1000 devices spread over 0.8 s", DUNE[6])]
    for ax, (arr, title, col) in zip(axs, cases):
        t, w, last = _waiting(arr, t_end=1000)
        h, edges = np.histogram(arr, bins=np.arange(0, 1001, 10))
        ax.stairs(h, edges, fill=True, color="#999999", alpha=0.6, lw=0, label="devices starting (per 10 ms)")
        ax.fill_between(t, w, step="post", color=col, alpha=0.3, lw=0)
        ax.step(t, w, where="post", color=col, label="devices waiting for a slot")
        ax.set_xlim(0, 1000); ax.set_ylim(0, 1150)
        ax.set_xlabel("Time in the cycle (ms)")
        ax.set_title(title, fontsize=20, pad=12)
        ax.text(0.95, 0.9, f"last device waits\n{last:.0f} ms", transform=ax.transAxes, ha="right", va="top",
                fontsize=19, color=col, weight="bold")
    axs[0].set_ylabel("Number of devices")
    axs[0].legend(loc="upper right", bbox_to_anchor=(1, 0.78), fontsize=16)
    axs[0].annotate("32 devices read\nevery 10 ms", xy=(150, 520), xytext=(360, 330), fontsize=17,
                    arrowprops=dict(arrowstyle="->", lw=1.5))
    axs[1].annotate("~12 start per 10 ms,\n32 can be read\n→ nobody waits", xy=(400, 14), xytext=(330, 380),
                    fontsize=17, arrowprops=dict(arrowstyle="->", lw=1.5))
    fig.text(0.5, -0.04, "32 read slots, one read takes 10 ms: at most 3.2 devices per ms can be read",
             ha="center", fontsize=17)
    paths = [save(fig, out / "schematic_queue.png", dpi=150)]

    # clock
    path, n = polls_file(data)
    per = period(data, n)
    last = pd.read_csv(path, usecols=["cycle"]).cycle.max() - 1
    wanted = [(1, "start"), (round(20 * 60 / per), "20 min"), (round(60 * 60 / per), "1 h"), (last, "2.5 h")]
    wanted = [(k, lab) for k, lab in wanted if k <= last]
    p = pd.read_csv(path, usecols=["cycle", "start_phase_s"])
    p = p[p.cycle.isin({k for k, _ in wanted})]
    fig = plt.figure(figsize=SLIDE)
    bins = np.linspace(0, 2 * np.pi, 101)
    for i, ((k, lab), col) in enumerate(zip(wanted, [DUNE[0], DUNE[1], DUNE[2], DUNE[3]])):
        ax = fig.add_subplot(1, len(wanted), i + 1, projection="polar")
        ax.set_theta_zero_location("N"); ax.set_theta_direction(-1)
        theta = p.start_phase_s[p.cycle == k].values / per * 2 * np.pi
        h, _ = np.histogram(theta, bins=bins)
        ax.bar(bins[:-1], h / h.max(), width=np.diff(bins), align="edge", color=col, alpha=0.85, lw=0)
        ax.set_ylim(0, 1.05); ax.set_yticks([])
        ax.set_xticks(np.arange(5) / 5 * 2 * np.pi); ax.set_xticklabels([f"{s} s" for s in range(5)], fontsize=15)
        ax.tick_params(axis="x", pad=2); ax.grid(color="#bbbbbb", lw=0.8)
        ax.set_title(lab, fontsize=22, color=col, weight="bold", pad=22)
    lines = ["One turn of the clock = one 5 s cycle.   Bars = how many devices start at that moment.",
             "Every cycle is ~1.7 ms longer than 5 s  →  the group turns slowly clockwise (one full turn ≈ 4 h)",
             "Some devices are delayed a bit more than others  →  the group slowly spreads out"]
    for y, line in zip((0.22, 0.14, 0.06), lines):
        fig.text(0.5, y, line, ha="center", fontsize=18)
    fig.subplots_adjust(left=0.03, right=0.97, top=0.88, bottom=0.32, wspace=0.35)
    paths.append(save(fig, out / "schematic_clock.png", dpi=150))
    return paths


@style({"font.size": 12, "axes.titlesize": 15, "axes.spines.top": False, "axes.spines.right": False,
        "legend.frameon": False})
def poll_profile(data, devices=None):
    """Per-device view of any --log-polls run: lateness heat map (device x cycle), lateness per cycle of chosen
    devices (default: first, last, most late; full GCs marked if gc_N<N>.csv exists), start time within the
    period. Also all three in poll_profile_N<N>.pdf."""
    colors = [BLUE, ORANGE, GREEN, "#9333ea", RED, "#0891b2"]
    path, n = polls_file(data)
    polls = pd.read_csv(path)
    st = settings(data, n)
    per = st.get("period_s") if st else None
    gc_path = data / f"gc_N{n}.csv"
    gcs = None
    if gc_path.exists():
        gcs = pd.read_csv(gc_path)
        gcs = gcs[gcs["window"] > 0]
    out = out_dir(data.name)
    paths = []

    def keep(fig, pdf, name):
        fig.tight_layout()
        pdf.savefig(fig)
        paths.append(save(fig, out / name, dpi=200))

    with PdfPages(out / f"poll_profile_N{n}.pdf") as pdf:
        # 1. heat map: every device, every cycle
        grid = polls.pivot_table(index="device", columns="cycle", values="lateness_ms", aggfunc="max")
        fig, ax = plt.subplots(figsize=(13, 6))
        floor = 0.1  # lateness 0 (first poll) cannot go on a log scale
        mesh = ax.pcolormesh(grid.columns, grid.index, grid.clip(lower=floor).to_numpy(), shading="nearest",
                             cmap="magma_r", norm=LogNorm(vmin=floor, vmax=max(floor * 10, np.nanmax(grid.to_numpy()))))
        fig.colorbar(mesh, ax=ax, label="Start lateness (ms, log scale)")
        ax.set_xlabel("Poll cycle of the device")
        ax.set_ylabel("Device number")
        ax.set_title(f"Poll start lateness per device and cycle | N = {n}", loc="left")
        keep(fig, pdf, f"lateness_heatmap_N{n}.png")

        # 2. lateness versus cycle for selected devices
        worst = int(polls.loc[polls["lateness_ms"].idxmax(), "device"])
        chosen = devices or sorted({1, n, worst})
        fig, ax = plt.subplots(figsize=(13, 5.2))
        if gcs is not None:
            for i, window in enumerate(sorted(gcs["window"].unique())):
                ax.axvline(window, color=GREY, linestyle=":", linewidth=1.2,
                           label="Window with a full GC" if i == 0 else None)
        for color, device in zip(colors * 10, chosen):
            d = polls[polls["device"] == device].sort_values("cycle")
            if d.empty:
                print(f"No polls for device {device}", file=sys.stderr)
                continue
            ax.plot(d["cycle"], d["lateness_ms"], "-o", ms=3.5, lw=1.5, color=color,
                    label=f"Device {device}" + (" (largest lateness)" if device == worst else ""))
        ax.set_xlabel("Poll cycle of the device (≈ measurement window)")
        ax.set_ylabel("Start lateness (ms)")
        ax.set_ylim(bottom=0)
        ax.set_title(f"Start lateness per cycle for selected devices | N = {n}", loc="left")
        ax.grid(axis="y", alpha=0.3)
        ax.legend()
        keep(fig, pdf, f"lateness_devices_N{n}.png")

        # 3. start phase within the period: shows whether devices poll in one burst
        fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), gridspec_kw={"width_ratios": [2, 1]})
        last = polls[polls["cycle"] == polls["cycle"].max()]
        axes[0].scatter(polls["start_phase_s"], polls["device"], s=1, color=colors[0], alpha=0.15,
                        label="All cycles")
        axes[0].scatter(last["start_phase_s"], last["device"], s=4, color=colors[1], label="Last cycle")
        axes[0].set_xlabel("Start time within the period (s)")
        axes[0].set_ylabel("Device number")
        axes[0].set_title("When each device starts its poll", loc="left")
        axes[0].legend(markerscale=4, loc="lower right")
        bins = np.arange(0, (per or polls["start_phase_s"].max()) + 0.05, 0.05)
        axes[1].hist(polls["start_phase_s"], bins=bins, color=colors[0])
        axes[1].set_xlabel("Start time within the period (s)")
        axes[1].set_ylabel("Poll starts per 50 ms")
        axes[1].set_title("Bunching", loc="left")
        if per:
            axes[1].set_xlim(0, per)
            spread = polls["start_phase_s"].max()
            # zoom the scatter on the burst when all starts fall in a small part of the period
            axes[0].set_xlim(0, per if spread > per / 2 else spread * 1.15)
            if spread <= per / 2:
                # the pooled range is NOT the burst width: each cycle's burst drifts later and widens
                g = polls.groupby("cycle")["start_phase_s"]
                width = (g.max() - g.min()) * 1000
                cyc = sorted(polls["cycle"].unique())
                axes[0].set_title(f"Poll starts, all {len(cyc)} cycles overlaid\n"
                                  f"one burst: {width.loc[cyc[0]]:.0f} ms wide (cycle 1) → "
                                  f"{width.loc[cyc[-1]]:.0f} ms (cycle {len(cyc)}), drifting later",
                                  loc="left", fontsize=13)
        keep(fig, pdf, f"start_phase_N{n}.png")
    print(out / f"poll_profile_N{n}.pdf", f"(devices shown: {chosen})")
    return paths
