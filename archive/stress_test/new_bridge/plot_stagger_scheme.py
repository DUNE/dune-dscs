#!/usr/bin/env python3
"""Slide scheme: bunched vs staggered start of the device polls (schematic, not to scale).

    ~/DSCS/opcua-env/bin/python new_bridge/plot_stagger_scheme.py

6 devices, 2 read slots, one read = 0.45 s, period 5 s (the real bridge: 1000 devices, 32 slots, ~19 ms).
Top: all devices start at 0, later ones wait for a free slot. Bottom: device i starts at i/N x period, nobody waits.
The two cases are stacked on one time axis. Writes figures/lateness_investigation/6_stagger_scheme.png.
"""
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.legend_handler import HandlerTuple
from matplotlib.patches import Patch

R = Path(__file__).resolve().parents[1]
N, SLOTS, READ, PERIOD = 6, 2, 0.45, 5.0
ORANGE, BLUE, WAIT, INK, MUTED = "#d97706", "#2563eb", "#d1d5db", "#111827", "#6b7280"
plt.rcParams.update({"font.size": 15, "xtick.labelsize": 15, "legend.fontsize": 14, "legend.frameon": False})


def schedule(starts):
    """First come, first served on SLOTS read slots: (start, read begins) per device."""
    free = [0.0] * SLOTS
    out = []
    for s in starts:
        i = min(range(SLOTS), key=free.__getitem__)
        begin = max(s, free[i]); free[i] = begin + READ
        out.append((s, begin))
    return out


def draw(ax, starts, color, label, note):
    for dev, (s, begin) in enumerate(schedule(starts)):
        y = N - dev
        if begin > s:
            ax.barh(y, begin - s, left=s, height=0.8, color=WAIT)
        ax.barh(y, READ, left=begin, height=0.8, color=color)
    ax.set_xlim(0, PERIOD); ax.set_ylim(0.5, N + 0.5); ax.set_yticks([])
    for side in ("left", "top", "right"):
        ax.spines[side].set_visible(False)
    ax.text(-0.03, (N + 1) / 2, label, transform=ax.get_yaxis_transform(), ha="right", va="center",
            fontsize=15, weight="bold", color=color)
    ax.text(PERIOD, (N + 1) / 2, note, ha="right", va="center", fontsize=15, color=INK)


def main():
    fig, (a, b) = plt.subplots(2, 1, figsize=(16, 3.9), sharex=True)
    draw(a, [0.0] * N, ORANGE, "Now: all start\ntogether", "the last devices wait for a free read slot")
    draw(b, [i * PERIOD / N for i in range(N)], BLUE, "Stagger: device i\nstarts at i/N × 5 s", "")
    b.text(PERIOD, N - 0.2, "nobody waits", ha="right", va="center", fontsize=15, color=INK)
    a.tick_params(axis="x", length=0)
    b.set_xlabel("Time in the 5 s cycle (s)", fontsize=15)
    fig.legend([Patch(color=WAIT), (Patch(color=ORANGE), Patch(color=BLUE))],
               ["waiting for a free read slot", "reading the device"], handler_map={tuple: HandlerTuple(ndivide=None)},
               loc="upper right", ncol=2, bbox_to_anchor=(0.99, 1.02), handlelength=3)
    fig.text(0.995, 0.01, "schematic: 6 devices, 2 read slots (real: 1000 devices, 32 slots)",
             ha="right", va="bottom", fontsize=11.5, color=MUTED)
    fig.subplots_adjust(left=0.17, right=0.99, top=0.86, bottom=0.2, hspace=0.25)
    out = R / "figures/lateness_investigation/6_stagger_scheme.png"
    fig.savefig(out, dpi=200)
    print(out)


if __name__ == "__main__":
    main()
