"""Slide scheme (simple): one bridge, two measurement paths, and the mode switch on the snapshot path.

    ~/DSCS/opcua-env/bin/python new_bridge/plot_metrics_scheme_simple.py
Writes figures/lateness_investigation/0_metrics_scheme_simple.png. Detailed version: plot_metrics_scheme.py.
"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "figures/lateness_investigation"; OUT.mkdir(parents=True, exist_ok=True)
BLUE, GREEN, GREY, RED, INK = "#2563eb", "#059669", "#6b7280", "#dc2626", "#111827"
FILL = {BLUE: "#dbeafe", GREEN: "#d1fae5", GREY: "#f3f4f6", RED: "#fee2e2"}

fig, ax = plt.subplots(figsize=(16, 9))
fig.subplots_adjust(0, 0, 1, 1)
ax.set_xlim(0, 100); ax.set_ylim(0, 56.25); ax.axis("off")


def box(x, y, w, h, color, title, body, fs=17):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.5",
                                fc=FILL[color], ec=color, lw=3))
    ax.text(x + w / 2, y + h - 1.8, title, ha="center", va="top", fontsize=fs + 3, fontweight="bold", color=color)
    ax.text(x + w / 2, y + h - 6.0, body, ha="center", va="top", fontsize=fs, color=INK, linespacing=1.45)


def arrow(a, b, color, text=None, above=True):
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="-|>", color=color, lw=3, mutation_scale=28))
    if text:
        ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + (1.2 if above else -1.2), text, ha="center",
                va="bottom" if above else "top", fontsize=14, color=color)


ax.text(2, 54.5, "How the bridge is measured", fontsize=26, va="top", fontweight="bold", color=INK)

box(1, 21, 13, 14, GREEN, "BRIDGE", "polls\n1000 devices\nevery 5 s", fs=15)

# continuous monitoring inside the bridge (on in modes 2 and 3)
ax.add_patch(FancyBboxPatch((18, 14), 18, 28, boxstyle="round,pad=0.4,rounding_size=1.5",
                            fc="#fff7ed", ec="#d97706", lw=3))
ax.text(27, 40.6, "Continuous\nmonitoring", ha="center", va="top", fontsize=17, fontweight="bold", color="#d97706",
        linespacing=1.15)
ax.text(27, 34.8, "inside the bridge\n(--metrics)", ha="center", va="top", fontsize=13, color=GREY, linespacing=1.2)
ax.text(27, 29.2, "• records every\n   poll's timings\n• loop-lag probe\n   every 100 ms", ha="center", va="top",
        fontsize=14, color=INK, linespacing=1.3)
ax.text(27, 16.6, "cheap · always on\nin modes 2 and 3", ha="center", va="center", fontsize=13,
        fontweight="bold", color="#d97706", linespacing=1.2)
arrow((14.6, 28), (17.4, 28), GREEN)

# path A: bridge's own snapshot
box(42, 31, 19, 13.5, RED, "Bridge snapshot", "summarises everything\nbridge FROZEN ≈ 100 ms", fs=15)
box(65, 31, 10, 13.5, GREY, "JSON", "live view", fs=15)
arrow((36.6, 34), (41.4, 37.5), RED)
arrow((61.6, 37.75), (64.4, 37.75), GREY)

# path B: our diagnostic
box(42, 9.5, 19, 13.5, BLUE, "Our diagnostic", "lateness, loop lag,\nCPU, garbage coll.", fs=15)
box(65, 9.5, 10, 13.5, GREEN, "CSV", "ALL our\nplots", fs=15)
arrow((36.6, 22), (41.4, 16.5), BLUE)
arrow((61.6, 16.25), (64.4, 16.25), GREEN)
ax.text(39, 27.5, "same\ndata", ha="center", va="center", fontsize=13, color=INK, linespacing=1.1)

# the mode switch on path A
ax.add_patch(FancyBboxPatch((78.5, 20), 20.5, 28.5, boxstyle="round,pad=0.4,rounding_size=1.5",
                            fc="white", ec=RED, lw=2, ls="--"))
ax.text(88.75, 47, "THE MODE =\nhow often the\nsnapshot runs", ha="center", va="top", fontsize=15,
        fontweight="bold", color=RED, linespacing=1.2)
modes = [("Mode 2: snapshot ON", "every 5 s", RED),
         ("Mode 3: snapshot OFF", "only at start + end", INK),
         ("Mode 1: normal use", "no --metrics: no monitoring,\nno snapshot, no diagnostic", GREY)]
for i, (name, how, c) in enumerate(modes):
    y = 38.5 - i * 6
    ax.text(79.8, y, name, fontsize=14, fontweight="bold", color=c, va="top")
    ax.text(79.8, y - 2.3, how, fontsize=12.5, color=c, va="top", linespacing=1.2)
ax.annotate("", xy=(78, 46.5), xytext=(53, 45.4), arrowprops=dict(arrowstyle="-", color=RED, lw=2, ls="--",
            connectionstyle="arc3,rad=-0.12"))

ax.text(50, 3.2, "Modes 2 and 3: same continuous monitoring, same data in our plots. "
        "Only difference: how often the bridge freezes for the snapshot.", ha="center", va="center", fontsize=16, color=INK,
        bbox=dict(boxstyle="round,pad=0.6", fc="#fef9c3", ec="none"))

out = OUT / "0_metrics_scheme_simple.png"
fig.savefig(out, dpi=150)
print(out)
