"""Slide: what garbage collection is, why it freezes the bridge, and the gc.freeze() fix (N = 1000 numbers).

    ~/DSCS/opcua-env/bin/python new_bridge/plot_gc_slide.py
Writes figures/lateness_investigation/4_gc_explained.png.
"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "figures/lateness_investigation"; OUT.mkdir(parents=True, exist_ok=True)
BLUE, GREEN, GREY, RED, INK = "#2563eb", "#059669", "#6b7280", "#dc2626", "#111827"

fig = plt.figure(figsize=(16, 9))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 100); ax.set_ylim(0, 56.25); ax.axis("off")
ax.text(3, 53, "What is garbage collection?", fontsize=30, fontweight="bold", va="top", color=INK)

blocks = [
    (GREY, "What it is",
     "Python frees memory by itself.\nSometimes objects point to each other in a loop,\nso every now and then "
     "Python checks ALL objects\nto find the ones nobody uses any more."),
    (RED, "The problem in the bridge",
     "While it checks, the bridge is FROZEN.\nN = 1000: ~3 million objects  →  ~650 ms,\nabout once a minute "
     "— and it finds nothing to delete."),
    (GREEN, "The fix: gc.freeze()",
     "Right after start-up, tell Python:\n\"these objects are permanent, stop checking them\".\n"
     "The pause drops from 650 ms to 25 ms."),
]
y = 44.5
for color, title, body in blocks:
    ax.add_patch(Rectangle((3, y - 11.2), 0.7, 11.2, fc=color, ec="none"))
    ax.text(5.2, y, title, fontsize=21, fontweight="bold", color=color, va="top")
    ax.text(5.2, y - 3.6, body, fontsize=16, color=INK, va="top", linespacing=1.45)
    y -= 14.5

# right: the bridge's single thread, before and after
bx = fig.add_axes([0.56, 0.36, 0.41, 0.42])
for row, (label, pause, color) in enumerate([("Without fix", 650, RED), ("With gc.freeze()", 25, GREEN)]):
    yy = 1 - row
    t = 0
    while t < 2000:  # short green slices = the bridge working normally
        bx.add_patch(Rectangle((t, yy - 0.28), 45, 0.56, fc=BLUE, ec="none", alpha=0.85))
        t += 70
    start = 600
    bx.add_patch(Rectangle((start - 10, yy - 0.34), pause + 20, 0.68, fc="white", ec="none"))
    bx.add_patch(Rectangle((start, yy - 0.34), pause, 0.68, fc=color, ec="none", hatch="//" if pause > 100 else None))
    txt = f"FROZEN {pause} ms" if pause > 100 else f"{pause} ms"
    if pause > 100:
        bx.text(start + pause / 2, yy, txt, ha="center", va="center", fontsize=16, fontweight="bold", color="white",
                bbox=dict(fc=RED, ec="none", pad=2))
    else:
        bx.annotate(txt, (start + pause / 2, yy - 0.34), xytext=(start + 260, yy - 0.8), va="top", fontsize=16,
                    fontweight="bold", color=color, ha="center", arrowprops=dict(arrowstyle="-", color=color, lw=1.5))
    bx.text(-40, yy, label, ha="right", va="center", fontsize=16, fontweight="bold", color=color)
bx.set_xlim(0, 2000); bx.set_ylim(-1.2, 1.6)
bx.set_yticks([]); bx.set_xticks([0, 500, 1000, 1500, 2000]); bx.set_xlabel("Time (ms)", fontsize=14)
bx.tick_params(labelsize=13)
for s in ("top", "right", "left"):
    bx.spines[s].set_visible(False)
fig.text(0.765, 0.81, "The bridge (one Python thread) during a full GC", ha="center", fontsize=16, color=INK)
fig.text(0.60, 0.29, "■", color=BLUE, fontsize=16, va="center"); fig.text(0.617, 0.29, "bridge working normally",
                                                                        fontsize=14, va="center", color=INK)

# analogy box
ax.add_patch(FancyBboxPatch((57, 3.5), 39.5, 9.5, boxstyle="round,pad=0.5,rounding_size=1.2", fc="#fef9c3", ec="none"))
ax.text(76.75, 8.25, "Like a cleaner who searches the whole warehouse for rubbish\nevery minute, finds none, "
        "and nobody can work meanwhile.\ngc.freeze() labels the boxes: \"permanent, don't search\".",
        ha="center", va="center", fontsize=14.5, color=INK, linespacing=1.4, style="italic")

out = OUT / "4_gc_explained.png"
fig.savefig(out, dpi=150)
print(out)
