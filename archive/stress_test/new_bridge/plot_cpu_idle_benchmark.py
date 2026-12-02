#!/usr/bin/env python3
"""Backup slide: CPU power-saving benchmark on etapweber09 (cpu_idle_benchmark.py, 3 rounds, 2026-12-01).

    ~/DSCS/opcua-env/bin/python new_bridge/plot_cpu_idle_benchmark.py

Same fixed piece of Python work, 2000 times, pinned to core 2, governor powersave:
  all at once     = pieces back to back           (like the bunched start)
  spread out      = one piece, 5 ms pause, next    (like the staggered start)
Values typed in from the benchmark output (median per round). Bars: median of the 3 rounds; dots: each round.
Writes figures/lateness_investigation/6c_cpu_idle_benchmark.png.
"""
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

R = Path(__file__).resolve().parents[1]
ORANGE, BLUE = "#d97706", "#2563eb"
ROUNDS = {  # pattern: (CPU time per piece in us, clock in GHz) per round, etapweber09
    "all at once": [(55, 4.34), (52, 4.50), (52, 4.50)],
    "spread out\n(5 ms pauses)": [(273, 1.07), (280, 1.05), (279, 1.06)],
}
plt.rcParams.update({"font.size": 14, "axes.labelsize": 16, "xtick.labelsize": 16, "ytick.labelsize": 14,
                     "axes.spines.top": False, "axes.spines.right": False})


def main():
    fig, axes = plt.subplots(1, 2, figsize=(14, 6.5))
    names, colors = list(ROUNDS), [ORANGE, BLUE]
    panels = [(0, "CPU time for the same piece of work", "CPU time (µs)", "{:.0f} µs"),
              (1, "Clock speed of the core", "Clock (GHz)", "{:.1f} GHz")]
    for ax, (k, title, ylabel, fmt) in zip(axes, panels):
        for i, (name, color) in enumerate(zip(names, colors)):
            values = [r[k] for r in ROUNDS[name]]
            ax.bar(i, np.median(values), width=0.6, color=color, alpha=0.85)
            ax.plot([i] * len(values), values, "o", color="#111827", ms=6, zorder=3)
            ax.text(i, max(values) * 1.06, fmt.format(np.median(values)), ha="center", va="bottom",
                    fontsize=18, weight="bold", color=color)
        ax.set_xticks(range(len(names)), names)
        ax.set_title(title, loc="left", fontsize=18); ax.set_ylabel(ylabel)
        ax.set_ylim(0, max(r[k] for rs in ROUNDS.values() for r in rs) * 1.25)
        ax.grid(axis="y", color="#e5e7eb", lw=0.8); ax.set_axisbelow(True)
    fig.text(0.5, -0.02, "etapweber09, governor powersave, same Python work 2000×, 3 rounds (dots = each round)",
             ha="center", fontsize=13, color="#4b5563")
    fig.tight_layout(w_pad=4)
    out = R / "figures/lateness_investigation/6c_cpu_idle_benchmark.png"
    fig.savefig(out, dpi=200, bbox_inches="tight")
    print(out)


if __name__ == "__main__":
    main()
