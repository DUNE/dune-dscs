#!/usr/bin/env python3
"""Per-device lateness profile from a run made with bridge_diagnostic.py --log-polls.

Run from archive/stress_test with the plotting environment:
    ~/DSCS/opcua-env/bin/python new_bridge/plot_poll_profile.py \
        --data-dir results/new_bridge_gclog_N1000 [--device 1 500 1000]

Reads polls_N<N>.csv (one row per poll) and, if present, gc_N<N>.csv (full garbage
collections, from --log-gc). Writes to figures/<data-dir name>/:
  lateness_heatmap_N<N>.png    device number x cycle, colour = start lateness
  lateness_devices_N<N>.png    lateness versus cycle for the chosen devices (+ full GCs)
  start_phase_N<N>.png         when in the period each device starts (shows bunching)
  poll_profile_N<N>.pdf        all of the above
"""

import argparse
import re
import sys
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import LogNorm

matplotlib.use("Agg")

ROOT = Path(__file__).resolve().parents[1]
COLORS = ["#2563eb", "#d97706", "#059669", "#9333ea", "#dc2626", "#0891b2"]
GREY = "#6b7280"


def parse_arguments():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--device", type=int, nargs="+",
                        help="device numbers (1-based, config order) for the line plot "
                             "(default: first, last and the one with the largest lateness)")
    parser.add_argument("--output-dir", type=Path, help="default: figures/<data-dir name>")
    args = parser.parse_args()
    args.data_dir = args.data_dir.expanduser().resolve()
    files = sorted(args.data_dir.glob("polls_N*.csv"))
    if len(files) != 1:
        parser.error(f"expected exactly one polls_N<N>.csv in {args.data_dir} (run with --log-polls)")
    args.polls_file = files[0]
    args.n = int(re.fullmatch(r"polls_N(\d+)\.csv", files[0].name).group(1))
    args.output_dir = (args.output_dir.expanduser().resolve() if args.output_dir
                       else ROOT / "figures" / args.data_dir.name)
    return args


def full_gc_windows(args):
    path = args.data_dir / f"gc_N{args.n}.csv"
    if not path.exists():
        return None
    gc = pd.read_csv(path)
    return gc[gc["window"] > 0]


def save(fig, pdf, path):
    fig.tight_layout()
    pdf.savefig(fig)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main():
    args = parse_arguments()
    polls = pd.read_csv(args.polls_file)
    n, period = args.n, None
    settings = args.data_dir / f"bridge_N{n}_settings.json"
    if settings.exists():
        period = pd.read_json(settings, typ="series").get("period_s")
    gcs = full_gc_windows(args)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 12, "axes.titlesize": 15, "axes.spines.top": False,
                         "axes.spines.right": False, "legend.frameon": False})

    with PdfPages(args.output_dir / f"poll_profile_N{n}.pdf") as pdf:
        # 1. Heatmap: every device, every cycle.
        grid = polls.pivot_table(index="device", columns="cycle", values="lateness_ms", aggfunc="max")
        fig, ax = plt.subplots(figsize=(13, 6))
        floor = 0.1  # lateness 0 (first poll) cannot go on a log scale
        mesh = ax.pcolormesh(grid.columns, grid.index, grid.clip(lower=floor).to_numpy(), shading="nearest",
                             cmap="magma_r", norm=LogNorm(vmin=floor, vmax=max(floor * 10, np.nanmax(grid.to_numpy()))))
        fig.colorbar(mesh, ax=ax, label="Start lateness (ms, log scale)")
        ax.set_xlabel("Poll cycle of the device")
        ax.set_ylabel("Device number")
        ax.set_title(f"Poll start lateness per device and cycle | N = {n}", loc="left")
        save(fig, pdf, args.output_dir / f"lateness_heatmap_N{n}.png")

        # 2. Lateness versus cycle for selected devices.
        worst = int(polls.loc[polls["lateness_ms"].idxmax(), "device"])
        chosen = args.device or sorted({1, n, worst})
        fig, ax = plt.subplots(figsize=(13, 5.2))
        if gcs is not None:
            for i, window in enumerate(sorted(gcs["window"].unique())):
                ax.axvline(window, color=GREY, linestyle=":", linewidth=1.2,
                           label="Window with a full GC" if i == 0 else None)
        for color, device in zip(COLORS * 10, chosen):
            data = polls[polls["device"] == device].sort_values("cycle")
            if data.empty:
                print(f"No polls for device {device}", file=sys.stderr)
                continue
            ax.plot(data["cycle"], data["lateness_ms"], "-o", ms=3.5, lw=1.5, color=color,
                    label=f"Device {device}" + (" (largest lateness)" if device == worst else ""))
        ax.set_xlabel("Poll cycle of the device (≈ measurement window)")
        ax.set_ylabel("Start lateness (ms)")
        ax.set_ylim(bottom=0)
        ax.set_title(f"Start lateness per cycle for selected devices | N = {n}", loc="left")
        ax.grid(axis="y", alpha=0.3)
        ax.legend()
        save(fig, pdf, args.output_dir / f"lateness_devices_N{n}.png")

        # 3. Start phase within the period: shows whether devices poll in one burst.
        fig, axes = plt.subplots(1, 2, figsize=(13, 5.2), gridspec_kw={"width_ratios": [2, 1]})
        last = polls[polls["cycle"] == polls["cycle"].max()]
        axes[0].scatter(polls["start_phase_s"], polls["device"], s=1, color=COLORS[0], alpha=0.15,
                        label="All cycles")
        axes[0].scatter(last["start_phase_s"], last["device"], s=4, color=COLORS[1], label="Last cycle")
        axes[0].set_xlabel("Start time within the period (s)")
        axes[0].set_ylabel("Device number")
        axes[0].set_title("When each device starts its poll", loc="left")
        axes[0].legend(markerscale=4, loc="lower right")
        bins = np.arange(0, (period or polls["start_phase_s"].max()) + 0.05, 0.05)
        axes[1].hist(polls["start_phase_s"], bins=bins, color=COLORS[0])
        axes[1].set_xlabel("Start time within the period (s)")
        axes[1].set_ylabel("Poll starts per 50 ms")
        axes[1].set_title("Bunching", loc="left")
        if period:
            axes[1].set_xlim(0, period)
            spread = polls["start_phase_s"].max()
            # Zoom the scatter on the burst when all starts fall in a small part of the period.
            axes[0].set_xlim(0, period if spread > period / 2 else spread * 1.15)
            if spread <= period / 2:
                # The pooled range is NOT the burst width: each cycle's burst drifts later and widens.
                g = polls.groupby("cycle")["start_phase_s"]
                width = (g.max() - g.min()) * 1000
                cyc = sorted(polls["cycle"].unique())
                axes[0].set_title(f"Poll starts, all {len(cyc)} cycles overlaid\n"
                                  f"one burst: {width.loc[cyc[0]]:.0f} ms wide (cycle 1) → "
                                  f"{width.loc[cyc[-1]]:.0f} ms (cycle {len(cyc)}), drifting later",
                                  loc="left", fontsize=13)
        save(fig, pdf, args.output_dir / f"start_phase_N{n}.png")

    print(f"Saved to {args.output_dir}: lateness_heatmap_N{n}.png, lateness_devices_N{n}.png, "
          f"start_phase_N{n}.png, poll_profile_N{n}.pdf (devices shown: {chosen})")


if __name__ == "__main__":
    main()
