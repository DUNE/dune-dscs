#!/usr/bin/env python3
"""Slides explaining why the poll start times drift ("wrap") in a long --log-polls run.

    ~/DSCS/opcua-env/bin/python new_bridge/plot_wrap_explained.py --data-dir results/new_bridge_bunching_10h

Every poll starts period + lateness after the previous one (bridge.py:276 sleeps period - elapsed, and the
event loop wakes ~1 ms late); a poll never starts early. Summing the lateness gives each device's delay
against a perfect 5 s clock, which only grows: the device makes fewer polls than time / period. The
"start time within the period" of the bunching heatmap is this delay modulo 5 s, so it jumps from 5 s back
to 0 s whenever the delay passes a multiple of 5 s.

  7a_wrap_one_device.png       delay and the same delay modulo the period, for 3 devices
  7b_wrapped_vs_unwrapped.png  every 10th device: modulo the period (as in the heatmap) and not wrapped
  7c_peel_off.png              groups of 100 devices leave the crowd one after the other; drift per poll of first/last group
  7d_missed_polls.png          time between polls is never below the period -> missed polls per device
  8_wrap_and_lost.png          main slide: start time wraps around + missed polls (lost % from the median)
Colours: device start order, blue (first) to orange (last). Writes into figures/<data-dir name>/.
"""
import argparse
import json
import re
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
import pandas as pd

R = Path(__file__).resolve().parents[1]
ORANGE, BLUE, GREY, INK, LIGHT = "#d97706", "#2563eb", "#6b7280", "#111827", "#e5e7eb"
ORDER = LinearSegmentedColormap.from_list("order", [BLUE, "#9ca3af", ORANGE])  # first -> last device
plt.rcParams.update({"font.size": 18, "axes.labelsize": 20, "xtick.labelsize": 17, "ytick.labelsize": 17,
                     "legend.frameon": False, "lines.linewidth": 3, "axes.linewidth": 1.2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 20,
                     "axes.titlelocation": "left", "axes.titlepad": 14, "savefig.bbox": "tight"})
GROUP = 100  # devices per group in 7c
WIDE = (16, 6.5)


def style(ax, grid="y"):
    if grid:
        ax.grid(axis=grid, color=LIGHT, lw=1); ax.set_axisbelow(True)
    ax.tick_params(length=6, width=1.2)


def end_labels(ax, x, ys, texts, colors, min_gap, **kw):
    """Labels at the right end of lines, pushed apart so they never overlap."""
    order = np.argsort(ys)
    pos = np.array(ys, dtype=float)[order]
    for k in range(1, len(pos)):
        pos[k] = max(pos[k], pos[k - 1] + min_gap)
    for k, i in enumerate(order):
        ax.text(x, pos[k], texts[i], color=colors[i], va="center", ha="left", **kw)


def load(data):
    polls = next(data.glob("polls_N*.csv"))
    n = int(re.search(r"N(\d+)", polls.name).group(1))
    period = json.loads((data / f"bridge_N{n}_settings.json").read_text())["period_s"]
    p = pd.read_csv(polls, usecols=["device", "cycle", "start_unix_s"],
                    dtype={"device": "int32", "cycle": "int32"})
    s = p.pivot(index="cycle", columns="device", values="start_unix_s")
    s = s[s.notna().mean(axis=1) > 0.95]  # drop the last, incomplete cycle
    cycles = s.index.values
    # delay against a perfect clock that ticks every period from the very first start of the run
    delay = s.values - (np.nanmin(s.values[0]) + (cycles[:, None] - cycles[0]) * period)
    hours = (cycles - cycles[0]) * period / 3600
    return n, period, hours, s.columns.values, delay


def wrapped(d, period):
    w = np.mod(d, period)
    w[1:][np.diff(w) < -period / 2] = np.nan  # break the line at the jump instead of drawing it
    return w


def three(devices):
    n = len(devices)
    return [(0, BLUE), (n // 2, GREY), (n - 1, ORANGE)]


def fig_one_device(out, period, hours, devices, delay):
    fig, (a, b) = plt.subplots(2, 1, figsize=(14, 9), sharex=True, gridspec_kw={"hspace": 0.3})
    top = np.nanmax(delay) * 1.1
    for i, col in three(devices):
        a.plot(hours, delay[:, i], color=col)
        b.plot(hours, wrapped(delay[:, i], period), color=col)
    end_labels(a, hours[-1] + 0.12, [delay[-1, i] for i, _ in three(devices)],
               [f"device {devices[i]}" for i, _ in three(devices)], [c for _, c in three(devices)], 1.2,
               fontsize=17)
    a.set_title("Delay of the poll start")
    a.set_ylabel("Delay (s)"); a.set_ylim(0, top); a.set_yticks(np.arange(0, top, period))
    b.set_title(f"Same delay, modulo {period:g} s")
    b.set_ylabel("Delay mod 5 s (s)"); b.set_ylim(0, period); b.set_yticks(np.arange(0, period + 1e-9, 1))
    b.set_xlabel("Time (h)"); b.set_xlim(0, hours[-1])
    for ax in (a, b):
        style(ax)
    fig.savefig(out / "7a_wrap_one_device.png", dpi=200); plt.close(fig)


def fig_lines(out, period, hours, devices, delay):
    n = len(devices)
    pick = np.arange(0, n, 10)
    fig, (a, b) = plt.subplots(1, 2, figsize=WIDE, gridspec_kw={"wspace": 0.25})
    for i in pick:
        col = ORDER(i / (n - 1))
        a.plot(hours, wrapped(delay[:, i], period), color=col, lw=1, alpha=0.8)
        b.plot(hours, delay[:, i], color=col, lw=1, alpha=0.8)
    a.set_title(f"Modulo {period:g} s (as in the heatmap)")
    a.set_ylabel("Delay mod 5 s (s)"); a.set_ylim(0, period)
    top = np.nanmax(delay) * 1.1
    b.set_title("Not wrapped")
    b.set_ylabel("Delay (s)"); b.set_ylim(0, top); b.set_yticks(np.arange(0, top, period))
    for ax in (a, b):
        ax.set_xlim(0, hours[-1]); ax.set_xlabel("Time (h)"); style(ax)
    b.text(0.04, 0.98, "device 1", color=BLUE, fontsize=17, va="top", transform=b.transAxes)
    b.text(0.30, 0.98, f"device {devices[-1]}", color=ORANGE, fontsize=17, va="top", transform=b.transAxes)
    fig.savefig(out / "7b_wrapped_vs_unwrapped.png", dpi=200); plt.close(fig)


def fig_peel_off(out, period, hours, devices, delay):
    n = len(devices)
    groups = np.arange(n) // GROUP
    ng = groups.max() + 1
    fig, (a, b) = plt.subplots(1, 2, figsize=WIDE, gridspec_kw={"width_ratios": [1.3, 1], "wspace": 0.5})
    first = np.nanmedian(delay[:, groups == 0], axis=1)
    last = np.nanmedian(delay[:, groups == ng - 1], axis=1)
    a.fill_between(hours, first, last, color=GREY, alpha=0.18, lw=0)
    a.plot(hours, last, color=ORANGE)
    a.plot(hours, first, color=BLUE)
    end_labels(a, hours[-1] + 0.12, [first[-1], last[-1]], [f"devices\n1–{GROUP}", f"devices\n{(ng - 1) * GROUP + 1}–{n}"],
               [BLUE, ORANGE], 1.6, fontsize=16)
    a.annotate("", xy=(hours[-1] * 0.97, last[-1]), xytext=(hours[-1] * 0.97, first[-1]),
               arrowprops=dict(arrowstyle="<->", color=INK, lw=1.8))
    a.text(hours[-1] * 0.95, first[-1] + 0.35 * (last[-1] - first[-1]), f"{last[-1] - first[-1]:.1f} s", ha="right", va="center",
           fontsize=18, color=INK)
    a.set_title("Delay of first and last devices")
    a.set_xlim(0, hours[-1]); a.set_ylim(0, None); a.set_xlabel("Time (h)")
    a.set_ylabel("Delay (s)")
    style(a)

    # drift per poll over time (20 min steps), first vs. last group: faster while in the crowd
    step = int(round(1200 / period))
    idx = np.arange(0, len(hours) - step, step)
    t_mid = hours[idx + step // 2]
    for g, col in ((0, BLUE), (ng - 1, ORANGE)):
        d = delay[:, groups == g]
        rate = np.nanmedian((d[idx + step] - d[idx]) / step * 1000, axis=1)
        b.plot(t_mid, rate, color=col, marker="o", ms=6)
    b.text(0.97, 0.97, f"devices {(ng - 1) * GROUP + 1}–{n}", color=ORANGE, fontsize=16, ha="right", va="top",
           transform=b.transAxes)
    b.text(0.97, 0.88, f"devices 1–{GROUP}", color=BLUE, fontsize=16, ha="right", va="top", transform=b.transAxes)
    b.set_title("Drift per poll")
    b.set_xlabel("Time (h)"); b.set_ylabel("Drift per poll (ms)")
    b.set_xlim(0, hours[-1]); b.set_ylim(0, None)
    style(b)
    fig.savefig(out / "7c_peel_off.png", dpi=200); plt.close(fig)
    width = np.nanmax(delay, axis=1) - np.nanmin(delay, axis=1)
    print(f"burst width: end {width[-1]:.2f} s")


def fig_missed(out, period, hours, devices, delay):
    gap_ms = (np.diff(delay, axis=0).ravel()) * 1000  # time between two polls minus the period
    gap_ms = gap_ms[~np.isnan(gap_ms)]
    med = np.median(gap_ms)
    fig, (a, b) = plt.subplots(1, 2, figsize=WIDE, gridspec_kw={"wspace": 0.3})
    a.hist(gap_ms, bins=np.arange(0, 5.01, 0.1), color=GREY, alpha=0.85)
    a.axvline(0, color=INK, lw=2.5)
    a.axvline(med, color=ORANGE, lw=2.5, ls="--")
    ymax = a.get_ylim()[1]
    a.text(1.9, ymax * 0.8, f"median\n{period:g} s + {med:.1f} ms", color=ORANGE, fontsize=18, va="top")
    a.set_xlim(-0.5, 5); a.set_xticks(range(0, 6))
    a.set_xticklabels([f"{period:g} s"] + [f"+{k}" for k in range(1, 6)])
    a.set_xlabel("Time between two polls (ms)")
    a.set_yticks([]); a.spines["left"].set_visible(False)
    a.set_title(f"Never shorter than {period:g} s")
    style(a, grid=None)

    for i, col in three(devices):
        b.plot(hours, delay[:, i] / period, color=col)
    end_labels(b, hours[-1] + 0.12, [delay[-1, i] / period for i, _ in three(devices)],
               [f"device {devices[i]}" for i, _ in three(devices)], [c for _, c in three(devices)], 0.2,
               fontsize=17)
    b.set_xlim(0, hours[-1]); b.set_ylim(0, None); b.set_yticks(range(0, int(np.nanmax(delay) / period) + 2))
    b.set_xlabel("Time (h)"); b.set_ylabel("Missed polls")
    b.set_title("Missed polls per device")
    style(b)
    fig.savefig(out / "7d_missed_polls.png", dpi=200); plt.close(fig)
    print(f"gap: min {gap_ms.min():.3f} ms, median {med:.2f} ms | missed after {hours[-1]:.1f} h: "
          f"{np.nanmin(delay[-1]) / period:.1f}-{np.nanmax(delay[-1]) / period:.1f} | "
          f"{med / 1000 * 86400 / period / period:.1f} polls/day of {86400 / period:.0f}")


def fig_main(out, period, hours, devices, delay):
    """One slide: the start time wraps around, and measurements are lost."""
    gap_ms = np.diff(delay, axis=0).ravel() * 1000
    med = np.nanmedian(gap_ms)
    lost_pct = med / (period * 1000 + med) * 100
    fig, (a, b) = plt.subplots(1, 2, figsize=WIDE, gridspec_kw={"wspace": 0.35})
    for i, col in three(devices):
        a.plot(hours, wrapped(delay[:, i], period), color=col)
        b.plot(hours, delay[:, i] / period, color=col)
    a.set_title("Start time wraps around")
    a.set_ylabel("Start time in period (s)"); a.set_ylim(0, period)
    b.set_title("Lost measurements")
    b.set_ylabel("Missed polls per device"); b.set_ylim(0, None)
    b.set_yticks(range(0, int(np.nanmax(delay) / period) + 2))
    b.text(0.04, 0.97, f"period = {period:g} s + {med:.1f} ms\n→ ≈ {lost_pct:.2f} % fewer measurements",
           transform=b.transAxes, va="top", fontsize=18, color=INK)
    end_labels(b, hours[-1] + 0.15, [delay[-1, i] / period for i, _ in three(devices)],
               [f"device {devices[i]}" for i, _ in three(devices)], [c for _, c in three(devices)], 0.22,
               fontsize=16)
    for ax in (a, b):
        ax.set_xlim(0, hours[-1]); ax.set_xlabel("Time (h)"); style(ax)
    fig.savefig(out / "8_wrap_and_lost.png", dpi=200); plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data-dir", type=Path, default=Path("results/new_bridge_bunching_10h"))
    args = ap.parse_args()
    data = args.data_dir if args.data_dir.is_absolute() else R / args.data_dir
    n, period, hours, devices, delay = load(data)
    out = R / "figures" / data.name; out.mkdir(parents=True, exist_ok=True)
    fig_one_device(out, period, hours, devices, delay)
    fig_lines(out, period, hours, devices, delay)
    fig_peel_off(out, period, hours, devices, delay)
    fig_missed(out, period, hours, devices, delay)
    fig_main(out, period, hours, devices, delay)
    for f in ("7a_wrap_one_device.png", "7b_wrapped_vs_unwrapped.png", "7c_peel_off.png", "7d_missed_polls.png",
              "8_wrap_and_lost.png"):
        print(out / f)


if __name__ == "__main__":
    main()
