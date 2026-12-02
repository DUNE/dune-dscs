"""Slide: what garbage collection is, why it freezes the bridge, and the gc.freeze() fix (N = 1000 numbers).

    ~/DSCS/opcua-env/bin/python new_bridge/plot_gc_slide.py
Writes figures/lateness_investigation/4_gc_explained.png.
"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "figures/lateness_investigation"; OUT.mkdir(parents=True, exist_ok=True)
# neutral academic palette (same as 0_metrics_scheme_simple): orange = the problem, blue = the fix, grey = neutral
BLUE, ORANGE, GREY, INK = "#2563eb", "#d97706", "#6b7280", "#111827"
LIGHT = "#cbd5e1"   # bridge working normally

fig = plt.figure(figsize=(17, 8))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 100); ax.set_ylim(-5, 45); ax.axis("off")

blocks = [
    (GREY, "Garbage collection in Python",
     "Most objects are freed as soon as they are no longer used.\nObjects that refer to each other in a cycle are not:\n"
     "a periodic full collection traverses ALL tracked objects."),
    (ORANGE, "Effect on the bridge",
     "The collection runs in the bridge's single thread,\nso polling stops until it finishes.\n"
     "N = 1000: ~3 million objects  →  ~650 ms, about once\nper minute, and almost nothing is collected."),
    (BLUE, "Fix: gc.freeze() after start-up",
     "Moves all existing objects to a permanent generation,\nexcluded from later collections.\n"
     "Full-collection pause: ~650 ms  →  ~25 ms."),
]
y = 42.5
for color, title, body in blocks:
    ax.add_patch(Rectangle((2, y - 13.6), 0.6, 13.6, fc=color, ec="none"))
    ax.text(4, y, title, fontsize=25, fontweight="bold", color=color, va="top")
    ax.text(4, y - 4.0, body, fontsize=20, color=INK, va="top", linespacing=1.45)
    y -= 16.4

# right: the bridge's single thread, without and with gc.freeze()
bx = fig.add_axes([0.66, 0.17, 0.33, 0.66])
for row, (label, pause, color) in enumerate([("Default", 650, ORANGE), ("gc.freeze()", 25, BLUE)]):
    yy = 1 - row
    t = 0
    while t < 2000:  # short slices = the bridge working normally
        bx.add_patch(Rectangle((t, yy - 0.28), 45, 0.56, fc=LIGHT, ec="none"))
        t += 70
    start = 600
    bx.add_patch(Rectangle((start - 10, yy - 0.34), pause + 20, 0.68, fc="white", ec="none"))
    bx.add_patch(Rectangle((start, yy - 0.34), pause, 0.68, fc=color, ec="none"))
    if pause > 100:
        bx.text(start + pause / 2, yy, f"{pause} ms", ha="center", va="center", fontsize=20,
                fontweight="bold", color="white")
    else:
        bx.annotate(f"{pause} ms", (start + pause / 2, yy - 0.34), xytext=(start + 260, yy - 0.75), va="top",
                    fontsize=20, fontweight="bold", color=color, ha="center",
                    arrowprops=dict(arrowstyle="-", color=color, lw=1.5))
    bx.text(-40, yy, label, ha="right", va="center", fontsize=21, fontweight="bold", color=color)
bx.set_xlim(0, 2000); bx.set_ylim(-1.2, 1.5)
bx.set_yticks([]); bx.set_xticks([0, 500, 1000, 1500, 2000]); bx.set_xlabel("Time (ms)", fontsize=19)
bx.tick_params(labelsize=17)
for s in ("top", "right", "left"):
    bx.spines[s].set_visible(False)
bx.text(1000, 1.5, "Bridge thread during a full collection (N = 1000)", ha="center", va="bottom", fontsize=19,
        color=INK)
bx.add_patch(Rectangle((0, -1.9), 45, 0.2, fc=LIGHT, ec="none", clip_on=False))
bx.text(70, -1.8, "bridge working normally", fontsize=18, va="center", color=GREY, clip_on=False)

out = OUT / "4_gc_explained.png"
fig.savefig(out, dpi=150, bbox_inches="tight", pad_inches=0.2)
print(out)
