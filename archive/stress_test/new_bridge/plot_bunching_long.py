#!/usr/bin/env python3
"""Does the start burst dissolve by itself? Per-cycle bunching measures from a long --log-polls run.

    ~/DSCS/opcua-env/bin/python new_bridge/plot_bunching_long.py --data-dir results/new_bridge_bunching_long

Per cycle (= each device's k-th poll), from polls_N<N>.csv:
  burst width   circular span of the start phases: period minus the largest empty gap
                (handles the burst drifting past the end of the period)
  queue wait    median and 95th percentile of queue_ms
  peak load     starts in the busiest 250 ms bin / starts per bin if spread evenly (1 = even)
Thresholds marked: queue gone (95 % queue wait below one read time) and evenly spread
(peak load below 1.5). Writes figures/<data-dir name>/bunching_over_time_N<N>.png and a CSV.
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
ORANGE, RED, BLUE, GREEN, GREY, INK = "#d97706", "#dc2626", "#2563eb", "#059669", "#6b7280", "#111827"
plt.rcParams.update({"font.size": 13, "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False})
BIN_S = 0.25


def circular_width(phases, period):
    x = np.sort(phases)
    gaps = np.diff(np.concatenate([x, [x[0] + period]]))
    return period - gaps.max()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data-dir", type=Path, required=True)
    args = ap.parse_args()
    data = args.data_dir if args.data_dir.is_absolute() else ROOT / args.data_dir
    polls_path = next(data.glob("polls_N*.csv"))
    n = int(re.search(r"N(\d+)", polls_path.name).group(1))
    st = json.loads((data / f"bridge_N{n}_settings.json").read_text())
    period, conc = st["period_s"], st["concurrency"]
    p = pd.read_csv(polls_path, usecols=["cycle", "start_phase_s", "queue_ms", "query_ms", "error"])
    p = p[p.error.isna()]
    bins = np.arange(0, period + BIN_S / 2, BIN_S)
    even = n * BIN_S / period
    rows = []
    for k, g in p.groupby("cycle"):
        if len(g) < 0.95 * n:  # last, incomplete cycle
            continue
        counts, _ = np.histogram(g.start_phase_s, bins=bins)
        rows.append({"cycle": k, "minutes": k * period / 60,
                     "width_ms": circular_width(g.start_phase_s.values, period) * 1000,
                     "queue_med_ms": g.queue_ms.median(), "queue_p95_ms": g.queue_ms.quantile(0.95),
                     "read_ms": g.query_ms.median(), "peak_load": counts.max() / even})
    c = pd.DataFrame(rows)
    work_ms = n / conc * c.read_ms.median()
    out_dir = ROOT / "figures" / data.name; out_dir.mkdir(parents=True, exist_ok=True)
    c.round(3).to_csv(out_dir / f"bunching_over_time_N{n}.csv", index=False)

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
    a.axhline(period * 1000, color=GREY, ls=":", lw=1.5, label=f"whole period ({period:g} s)")
    a.set_ylabel("Burst width (ms)"); a.set_ylim(0, period * 1000 * 1.05); a.legend(loc="upper left", fontsize=11.5)
    a.set_title(f"Does the start burst dissolve by itself? N = {n}, {len(c)} cycles", loc="left", fontsize=15)
    b.plot(c.minutes, c.queue_p95_ms, color=RED, lw=2, label="queue wait, 95 %")
    b.plot(c.minutes, c.queue_med_ms, color=RED, lw=1.5, alpha=0.5, label="queue wait, median")
    b.axhline(c.read_ms.median(), color=GREEN, ls="--", lw=1.5, label=f"one read ({c.read_ms.median():.0f} ms)")
    b.set_ylabel("Queue wait (ms)"); b.set_ylim(0, c.queue_p95_ms.iloc[1:].max() * 1.15 if len(c) > 1 else None); b.legend(loc="upper right", fontsize=11.5)
    d.plot(c.minutes, c.peak_load, color=BLUE, lw=2)
    d.axhline(1, color=GREY, ls=":", lw=1.5); d.axhline(1.5, color=BLUE, ls="--", lw=1, alpha=0.6)
    d.set_yscale("log"); d.set_ylabel(f"Peak load\n(busiest {BIN_S * 1000:.0f} ms / even)")
    d.text(c.minutes.iloc[-1], 1.5, "1.5 = 'evenly spread'", ha="right", va="bottom", fontsize=11, color=BLUE)
    # heat map: start phase vs time
    H = np.array([np.histogram(g.start_phase_s, bins=np.linspace(0, period, 201))[0]
                  for k, g in p.groupby("cycle") if k in set(c.cycle)])
    h.imshow(H.T, aspect="auto", origin="lower", cmap="magma_r",
             extent=[c.minutes.iloc[0], c.minutes.iloc[-1], 0, period], interpolation="nearest")
    h.set_ylabel("Start time within\nthe period (s)"); h.set_xlabel("Time since measurement start (min)")
    for row, label, col in ((gone, "queue gone", RED), (flat, "evenly spread", BLUE)):
        if row is not None:
            for ax in axs:
                ax.axvline(row.minutes, color=col, lw=1.2, alpha=0.7)
            a.text(row.minutes, period * 1000 * 1.02, f" {label}: {row.minutes:.0f} min (cycle {int(row.cycle)})",
                   color=col, fontsize=11.5, va="top", rotation=0)
    fig.tight_layout()
    out = out_dir / f"bunching_over_time_N{n}.png"
    fig.savefig(out, dpi=160)
    print(out)
    print(f"width: {c.width_ms.iloc[0]:.0f} -> {c.width_ms.iloc[-1]:.0f} ms | queue p95: {c.queue_p95_ms.iloc[0]:.0f} -> "
          f"{c.queue_p95_ms.iloc[-1]:.0f} ms | peak load: {c.peak_load.iloc[0]:.1f} -> {c.peak_load.iloc[-1]:.1f}")
    print("queue gone:", "not reached" if gone is None else f"{gone.minutes:.1f} min (cycle {int(gone.cycle)})")
    print("evenly spread:", "not reached" if flat is None else f"{flat.minutes:.1f} min (cycle {int(flat.cycle)})")


if __name__ == "__main__":
    main()
