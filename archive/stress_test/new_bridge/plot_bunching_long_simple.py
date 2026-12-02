#!/usr/bin/env python3
"""Slide figures (16:9, DUNE plot style) of the long bunching run (N devices, one period T).

    ~/DSCS/opcua-env/bin/python new_bridge/plot_bunching_long_simple.py --data-dir results/new_bridge_bunching_long

Needs the CSV written by plot_bunching_long.py (figures/<data-dir name>/bunching_over_time_N<N>.csv).
  1_wait.png         (a) queue time: 95th percentile per cycle, 1 min running median (hides single-cycle
                         emulator stalls)
  2_spread.png       (b) burst width: first to last device start in a cycle
  bunching_slide.png (a) + (b) + (c) start-phase distributions at a few times, each normalised to its peak
Style follows DUNE/dune_plot_style (dune.mplstyle): Okabe-Ito colour cycle (first colours = DUNE logo),
Helvetica-like sans font, inward ticks on all sides with minor ticks, no grid, no legend frame.
Figures are 13.33 x 7.5 in (a 16:9 slide), so the font sizes are their real size on the slide.
"""
import argparse
import json
import re
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
# DUNE plot style colour cycle (Okabe-Ito variant #1): black, vermilion, sky blue, orange, green, purple, blue, yellow
DUNE = ["#000000", "#D55E00", "#56B4E9", "#E69F00", "#009E73", "#CC79A7", "#0072B2", "#F0E442"]
SLIDE = (13.33, 7.5)
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Helvetica", "Nimbus Sans", "Liberation Sans", "Arial"],
    "mathtext.fontset": "custom", "mathtext.rm": "Nimbus Sans", "mathtext.it": "Nimbus Sans:italic",
    "mathtext.bf": "Nimbus Sans:bold",
    "font.size": 18, "axes.labelsize": 22, "xtick.labelsize": 18, "ytick.labelsize": 18, "legend.fontsize": 17,
    "axes.linewidth": 1.3, "lines.linewidth": 3.0, "axes.prop_cycle": plt.cycler(color=DUNE),
    "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
    "xtick.minor.visible": True, "ytick.minor.visible": True,
    "xtick.major.size": 10, "ytick.major.size": 10, "xtick.minor.size": 5, "ytick.minor.size": 5,
    "xtick.major.width": 1.3, "ytick.major.width": 1.3, "xtick.major.pad": 8, "ytick.major.pad": 8,
    "legend.frameon": False, "savefig.bbox": "tight", "savefig.pad_inches": 0.15,
})
Q_COL, W_COL = DUNE[1], DUNE[6]   # queue time: vermilion, burst width: blue


def panel(ax, tag):
    ax.text(0.06, 0.95, f"({tag})", transform=ax.transAxes, va="top", ha="left", fontsize=20, weight="bold")


def draw_queue(ax, c, wait, done, tag="a"):
    ax.plot(c.t, wait, color=Q_COL, label="95th percentile")
    ax.axvline(done * c.t_scale, color="k", ls=":", lw=2, label=rf"queue empty, $t \approx$ {done:.0f} min")
    ax.set_xlim(0, c.t.iloc[-1]); ax.set_ylim(0, wait.max() * 1.2)
    ax.set_ylabel("Queue time (ms)")
    ax.legend(loc="upper right"); panel(ax, tag)


def draw_width(ax, c, period, snaps=None, colors=None, tag="b"):
    ax.plot(c.t, c.width_ms / 1000, color=W_COL, label="burst width")
    ax.axhline(period, color="k", ls="--", lw=2, label=f"period {period:g} s")
    if snaps is not None:
        for s, col in zip(snaps, colors):
            ax.plot(s.t, s.width_ms / 1000, "o", ms=13, color=col, mec="white", mew=2, zorder=3, clip_on=False)
    ax.set_xlim(0, c.t.iloc[-1]); ax.set_ylim(0, period * 1.35)
    ax.set_ylabel("Burst width (s)"); ax.set_xlabel(c.t_label)
    ax.legend(loc="upper right", ncol=2, columnspacing=1.2, handlelength=1.6); panel(ax, tag)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data-dir", type=Path, required=True)
    args = ap.parse_args()
    data = args.data_dir if args.data_dir.is_absolute() else ROOT / args.data_dir
    polls_path = next(data.glob("polls_N*.csv"))
    n = int(re.search(r"N(\d+)", polls_path.name).group(1))
    period = json.loads((data / f"bridge_N{n}_settings.json").read_text())["period_s"]
    out_dir = ROOT / "figures" / data.name
    c = pd.read_csv(out_dir / f"bunching_over_time_N{n}.csv")
    long_run = c.minutes.iloc[-1] > 300  # plot runs longer than 5 h in hours
    c.t_scale, c.t_label = (1 / 60, "Time (h)") if long_run else (1, "Time (min)")
    c["t"] = c.minutes * c.t_scale

    # 1 min running median of the per-cycle 95th percentile hides single-cycle emulator stalls (Weber03)
    wait = c.queue_p95_ms.rolling(round(60 / period), center=True, min_periods=1).median()
    # queue empty: first cycle where the smoothed 95th percentile drops below two read times (later
    # single bumps of ~1 read are emulator stalls, not the start burst)
    done = c.minutes[wait < 2 * c.read_ms.median()].iloc[0]

    fig, ax = plt.subplots(figsize=SLIDE)
    draw_queue(ax, c, wait, done); ax.set_xlabel(c.t_label)
    fig.savefig(out_dir / "1_wait.png", dpi=150); plt.close(fig)
    fig, ax = plt.subplots(figsize=SLIDE)
    draw_width(ax, c, period)
    fig.savefig(out_dir / "2_spread.png", dpi=150); plt.close(fig)

    # combined slide
    snap_min = [0, 20, 120, 300, c.minutes.iloc[-1]] if long_run else [0, 5, 20, 60, c.minutes.iloc[-1]]
    snaps = [c.iloc[(c.minutes - m).abs().argmin()] for m in snap_min]
    colors = DUNE[:5]  # black, vermilion, sky blue, orange, green
    p = pd.read_csv(polls_path, usecols=["cycle", "start_phase_s"])
    p = p[p.cycle.isin({int(s.cycle) for s in snaps})]

    fig = plt.figure(figsize=SLIDE)
    gs = fig.add_gridspec(2, 2, width_ratios=[1.15, 1], wspace=0.12, hspace=0.07)
    aq = fig.add_subplot(gs[0, 0]); aw = fig.add_subplot(gs[1, 0], sharex=aq); ad = fig.add_subplot(gs[:, 1])
    draw_queue(aq, c, wait, done); aq.tick_params(labelbottom=False)
    draw_width(aw, c, period, snaps, colors)
    aq.legend(loc="upper right", fontsize=15); aw.legend(loc="upper right", ncol=2, fontsize=15, columnspacing=1.0)

    # (c) start-phase histograms, 20 ms bins, normalised to peak, vertically offset
    bins = np.arange(0, period + 1e-9, 0.02)
    for i, (s, col) in enumerate(zip(snaps, colors)):
        y0 = 1.1 * (len(snaps) - 1 - i)
        h, _ = np.histogram(p.start_phase_s[p.cycle == s.cycle], bins=bins)
        ad.stairs(y0 + h / h.max(), bins, baseline=y0, fill=True, color=col, alpha=0.3, lw=0)
        ad.stairs(y0 + h / h.max(), bins, baseline=y0, color=col, lw=2)
        lab = "start" if s.minutes < 1 else f"{s.minutes:.0f} min" if s.minutes < 120 else f"{s.minutes / 60:.1f} h"
        ad.text(period * 1.02, y0 + 0.4, lab, ha="left", va="center", fontsize=18, color=col, weight="bold",
                clip_on=False)
    ad.set_xlim(0, period); ad.set_ylim(-0.15, 1.1 * len(snaps) + 0.6)
    ad.tick_params(axis="y", which="both", left=False, right=False, labelleft=False)
    ad.set_xlabel("Start time within period (s)"); ad.set_ylabel(f"Devices starting (normalised)")
    panel(ad, "c")
    fig.savefig(out_dir / "bunching_slide.png", dpi=150); plt.close(fig)
    for f in ("1_wait.png", "2_spread.png", "bunching_slide.png"):
        print(out_dir / f)


if __name__ == "__main__":
    main()
