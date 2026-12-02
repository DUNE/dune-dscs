#!/usr/bin/env python3
"""Explanatory slides for the bunching (DUNE plot style, 16:9).

    ~/DSCS/opcua-env/bin/python new_bridge/plot_bunching_schematic.py --data-dir results/new_bridge_bunching_long

  schematic_queue.png  why a queue forms: 1000 devices on 32 read slots (10 ms per read), all at once vs.
                       spread over 0.8 s (simple simulation, not measured)
  schematic_clock.png  the 5 s period drawn as a clock: measured start times of all devices at a few moments.
                       Each cycle is ~1.7 ms longer than 5 s, so the group turns clockwise and spreads out.
"""
import argparse
import json
import re
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import plot_bunching_long_simple as style  # DUNE rcParams, colours, slide size

ROOT = Path(__file__).resolve().parents[1]
DUNE, SLIDE = style.DUNE, style.SLIDE


def waiting(arrivals_ms, slots=32, read_ms=10.0, t_end=400.0):
    """Devices waiting for a free slot vs time (first come, first served)."""
    free = np.zeros(slots)
    starts = []
    for a in np.sort(arrivals_ms):
        i = free.argmin(); s = max(a, free[i]); free[i] = s + read_ms; starts.append(s)
    t = np.arange(0, t_end, 0.5)
    arr, st = np.sort(arrivals_ms), np.sort(starts)
    return t, np.searchsorted(arr, t, side="right") - np.searchsorted(st, t, side="right"), max(np.array(starts) - np.sort(arrivals_ms))


def queue_slide(out):
    fig, axs = plt.subplots(1, 2, figsize=SLIDE, sharey=True)
    rng = np.random.default_rng(1)
    cases = [(np.zeros(1000), "All 1000 devices start together", DUNE[1]),
             (rng.uniform(0, 800, 1000), "The same 1000 devices spread over 0.8 s", DUNE[6])]
    for ax, (arr, title, col) in zip(axs, cases):
        t, w, last = waiting(arr, t_end=1000)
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
    fig.savefig(out, dpi=150); plt.close(fig)


def clock_slide(data, out):
    polls_path = next(data.glob("polls_N*.csv"))
    n = int(re.search(r"N(\d+)", polls_path.name).group(1))
    period = json.loads((data / f"bridge_N{n}_settings.json").read_text())["period_s"]
    last = pd.read_csv(polls_path, usecols=["cycle"]).cycle.max() - 1
    wanted = [(1, "start"), (round(20 * 60 / period), "20 min"), (round(60 * 60 / period), "1 h"), (last, "2.5 h")]
    wanted = [(k, lab) for k, lab in wanted if k <= last]
    p = pd.read_csv(polls_path, usecols=["cycle", "start_phase_s"])
    p = p[p.cycle.isin({k for k, _ in wanted})]

    fig = plt.figure(figsize=SLIDE)
    bins = np.linspace(0, 2 * np.pi, 101)
    for i, ((k, lab), col) in enumerate(zip(wanted, [DUNE[0], DUNE[1], DUNE[2], DUNE[3]])):
        ax = fig.add_subplot(1, len(wanted), i + 1, projection="polar")
        ax.set_theta_zero_location("N"); ax.set_theta_direction(-1)
        theta = p.start_phase_s[p.cycle == k].values / period * 2 * np.pi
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
    fig.savefig(out, dpi=150); plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data-dir", type=Path, required=True)
    args = ap.parse_args()
    data = args.data_dir if args.data_dir.is_absolute() else ROOT / args.data_dir
    out_dir = ROOT / "figures" / data.name; out_dir.mkdir(parents=True, exist_ok=True)
    queue_slide(out_dir / "schematic_queue.png")
    clock_slide(data, out_dir / "schematic_clock.png")
    print(out_dir / "schematic_queue.png"); print(out_dir / "schematic_clock.png")


if __name__ == "__main__":
    main()
