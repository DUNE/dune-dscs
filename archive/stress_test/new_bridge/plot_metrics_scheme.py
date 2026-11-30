"""Slide scheme: the two measurement systems (bridge --metrics vs our diagnostic) and the three modes.

    ~/DSCS/opcua-env/bin/python new_bridge/plot_metrics_scheme.py
Writes figures/lateness_investigation/0_metrics_scheme.png. Numbers are the N = 1000 results.
"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "figures/lateness_investigation"; OUT.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, GREEN, GREY, RED, INK = "#2563eb", "#d97706", "#059669", "#6b7280", "#dc2626", "#111827"
LIGHT = {BLUE: "#dbeafe", ORANGE: "#fef3c7", GREEN: "#d1fae5", GREY: "#f3f4f6", RED: "#fee2e2"}
plt.rcParams.update({"font.size": 14})

fig = plt.figure(figsize=(20, 13.5))
top = fig.add_axes([0.01, 0.40, 0.98, 0.57]); top.set_xlim(0, 100); top.set_ylim(0, 60); top.axis("off")


def box(ax, x, y, w, h, color, title=None, lines=(), fs=13, title_fs=15, bold_lines=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2",
                                fc=LIGHT.get(color, "white"), ec=color, lw=2.2))
    ty = y + h - 1.6
    if title:
        ax.text(x + w / 2, ty, title, ha="center", va="top", fontsize=title_fs, fontweight="bold", color=color)
        ty -= 3.2
    for line in lines:
        ax.text(x + w / 2, ty, line, ha="center", va="top", fontsize=fs, color=INK,
                fontweight="bold" if bold_lines else "normal")
        ty -= 2.6


def arrow(ax, a, b, color=INK, text=None, lw=2, rad=0.0, fs=12, tpos=0.5, toff=(0, 1.0)):
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, mutation_scale=20,
                                                     connectionstyle=f"arc3,rad={rad}"))
    if text:
        ax.text(a[0] + (b[0] - a[0]) * tpos + toff[0], a[1] + (b[1] - a[1]) * tpos + toff[1], text,
                ha="center", va="bottom", fontsize=fs, color=color)


top.text(0, 59.5, "Two independent measurement systems watch the same bridge", fontsize=19, va="top")

# Bridge (centre-left)
box(top, 1, 21, 22, 31, GREY, "Bridge event loop", ["(one Python thread)", "", "every 5 s, for each device:",
                                                     "wait for read slot", "read device (ZMQ)", "write OPC UA",
                                                     "", "→ calls metrics.record(timings)"])
top.text(12, 23.4, "lateness · queue · query · publish", ha="center", fontsize=11.5, color=GREY, style="italic")

# Bridge metrics (top row)
top.text(27, 55.6, "A.  Bridge's own metrics  (colleague's code, metrics.py, needs --metrics)",
         fontsize=15, fontweight="bold", color=ORANGE)
box(top, 28, 38, 17, 13, ORANGE, "Per-poll buffer", ["keep last 256 polls", "per device", "cheap: µs"], fs=12.5)
box(top, 48, 38, 17, 13, ORANGE, "Loop-lag probe", ["sleeps 100 ms,", "how late it wakes?", "cheap"], fs=12.5)
box(top, 68, 38, 15.5, 13, RED, "SNAPSHOT", ["sort all buffers,", "statistics for 1000 dev.", "≈ 100 ms ON THE LOOP"], fs=12.5)
top.text(75.75, 36.3, "every 5 s  (or only start + end\nwith --metrics-interval 1e9)", ha="center", va="top",
         fontsize=11.5, color=RED)
box(top, 87, 38, 12, 13, GREY, "JSON file", ["overwritten", "each time", "→ live view"], fs=12.5)
arrow(top, (36.5, 51.6), (73, 51.6), ORANGE, rad=-0.05)
arrow(top, (65.6, 44.5), (67.4, 44.5), ORANGE)
arrow(top, (84.1, 44.5), (86.4, 44.5), ORANGE)

# Our diagnostic (bottom row)
top.text(27, 31, "B.  Our diagnostic  (bridge_diagnostic.py, always on in the stress test)",
         fontsize=15, fontweight="bold", color=BLUE)
box(top, 28, 8, 13, 20, BLUE, "Hook", ["copies every", "poll's timings", "", "+ times every", "ZMQ request"], fs=12.5)
box(top, 43, 8, 13, 20, BLUE, "Own probes", ["loop lag", "(same code as A)", "", "GC timer", "CPU / RAM"], fs=12.5)
box(top, 58, 8, 17, 20, BLUE, "Window summary", ["once per 5 s window", "≈ 2 ms", "", "lateness, loop lag,",
                                                 "request times, CPU,", "failures, GC …"], fs=12.5)
box(top, 79, 8, 20, 20, GREEN, "CSV files", ["bridge_N<N>.csv", "gc_N<N>.csv", "one row per window", "",
                                             "ALL our plots", "come from here"], fs=12.5)
arrow(top, (41.6, 18), (42.4, 18), BLUE)
arrow(top, (56.6, 18), (57.4, 18), BLUE)
arrow(top, (75.6, 18), (78.4, 18), GREEN)

# record() feeds both
arrow(top, (23.6, 40), (27.4, 44.5), INK, lw=2.5)
arrow(top, (23.6, 33), (27.4, 18), INK, lw=2.5)
top.text(25.3, 27, "same\nnumbers", ha="center", va="center", fontsize=11.5, color=INK, rotation=0,
         bbox=dict(fc="white", ec="none", pad=1))

# ---------- bottom: the three modes on a timeline ----------
bot = fig.add_axes([0.20, 0.10, 0.55, 0.24])
T = 15
rows = [("1. Normal use\n(no --metrics)", False, False), ("2. Snapshot on\n(original stress runs)", True, True),
        ("3. Snapshot off\n(--metrics-interval 1e9)", "ends", True)]
for i, (label, snap, diag) in enumerate(rows):
    y = 2 - i
    bot.add_patch(Rectangle((0, y - 0.32), T, 0.64, fc=LIGHT[GREEN], ec="none"))
    for t in (1, 6, 11):  # all devices start their poll in one ~0.35 s burst per 5 s period
        bot.add_patch(Rectangle((t, y - 0.32), 0.35, 0.64, fc=GREEN, ec="none"))
    snaps = [5, 10] if snap is True else ([0.0, T - 0.45] if snap == "ends" else [])
    for t in snaps:
        bot.add_patch(Rectangle((t, y - 0.32), 0.45, 0.64, fc=RED, ec="none", hatch="//"))
    if snap is True:
        for t in snaps:
            bot.text(t + 0.22, y + 0.38, "100 ms", ha="center", va="bottom", fontsize=11, color=RED, fontweight="bold")
    if snap == "ends":
        bot.text(0.22, y + 0.38, "start", ha="center", va="bottom", fontsize=11, color=RED)
        bot.text(T - 0.22, y + 0.38, "end", ha="center", va="bottom", fontsize=11, color=RED)
    if diag:
        for t in (3, 8, 13):
            bot.plot([t, t], [y - 0.32, y + 0.32], color=BLUE, lw=2.5)
    bot.text(-0.3, y, label, ha="right", va="center", fontsize=13.5)
bot.set_xlim(0, T); bot.set_ylim(-0.6, 2.75); bot.set_yticks([])
bot.set_xticks([0, 5, 10, 15]); bot.set_xlabel("Time (s)  — sketch, block widths not to scale")
for s in ("top", "right", "left"):
    bot.spines[s].set_visible(False)
bot.set_title("The three modes: same bridge, same devices — only the red block changes", loc="left", fontsize=17)

# right-hand result column
res = fig.add_axes([0.765, 0.10, 0.23, 0.24]); res.set_xlim(0, 10); res.set_ylim(-0.6, 2.75); res.axis("off")
res.text(0, 2.72, "What we get   (N = 1000)", fontsize=14, fontweight="bold", va="bottom")
res.text(0, 2.0, "nothing measured\n(closest stand-in: mode 3)", va="center", fontsize=12.5, color=GREY)
res.text(0, 1.0, "CSV  +  live JSON\nloop lag max ≈ 20 ms, CPU ≈ 17 %", va="center", fontsize=12.5, color=INK)
res.text(0, 0.0, "CSV  +  JSON at end (same totals)\nloop lag max ≈ 6 ms, CPU ≈ 14.6 %", va="center",
         fontsize=12.5, color=INK)

# legend
lx, ly = 0.20, 0.012
items = [(GREEN, None, "all 1000 device polls (one burst per 5 s)"), (RED, "//", "bridge snapshot (A)"), (BLUE, None, "our window summary (B), ≈ 2 ms")]
for k, (c, h, t) in enumerate(items):
    x = lx + (0, 0.22, 0.36)[k]
    fig.patches.append(Rectangle((x, ly), 0.018, 0.016, transform=fig.transFigure, fc=c, ec="none", hatch=h))
    fig.text(x + 0.024, ly + 0.008, t, va="center", fontsize=13)
fig.text(0.79, 0.04, "Snapshot off loses only the live view;\nthe data in our plots is identical.",
         fontsize=13.5, va="center", color=INK, fontweight="bold")

out = OUT / "0_metrics_scheme.png"
fig.savefig(out, dpi=130)
print(out)
