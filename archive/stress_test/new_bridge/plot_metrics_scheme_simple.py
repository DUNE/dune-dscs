"""Slide scheme (simple): one bridge, two measurement paths, and the mode switch on the snapshot path.

    ~/DSCS/opcua-env/bin/python new_bridge/plot_metrics_scheme_simple.py
Writes figures/lateness_investigation/0_metrics_scheme_simple.png. Detailed version: plot_metrics_scheme.py.
"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "figures/lateness_investigation"; OUT.mkdir(parents=True, exist_ok=True)
# neutral orange/blue scheme: orange = the bridge's own monitoring and snapshot, blue = our diagnostic, grey = neutral
BLUE, ORANGE, GREY, INK = "#2563eb", "#d97706", "#6b7280", "#111827"
FILL = {BLUE: "#dbeafe", ORANGE: "#ffedd5", GREY: "#f3f4f6", INK: "#f3f4f6"}

fig, ax = plt.subplots(figsize=(16, 16 * 44 / 100))
fig.subplots_adjust(0, 0, 1, 1)
ax.set_xlim(0, 100); ax.set_ylim(6, 50); ax.axis("off")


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


out = OUT / "0_metrics_scheme_simple.png"
fig.savefig(out, dpi=150, bbox_inches="tight", pad_inches=0.15)
print(out)
