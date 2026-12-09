"""Overview of the bridge for the slides: devices -> bridge (polling + its own OPC UA server) -> Ignition, with
the FEMB power write path back."""
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch, FancyBboxPatch

from .common import BLUE, GREY, INK, LIGHT, ORANGE, out_dir, save


def scheme(data=None):
    """Horizontal scheme of how the bridge works (read path solid blue, write path dashed orange)."""
    fig, ax = plt.subplots(figsize=(13.33, 3.3))
    ax.set_xlim(0, 13.33); ax.set_ylim(0, 3.3); ax.axis("off")

    def box(x, y, w, h, colour, title, lines, fill=True):
        if fill:
            ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.15",
                                        fc=colour, alpha=0.10, ec="none"))
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.15",
                                    fc="none" if fill else "white", ec=colour, lw=2))
        ax.text(x + w / 2, y + h - 0.35, title, ha="center", va="center", fontsize=19, weight="bold", color=colour)
        for i, line in enumerate(lines):
            ax.text(x + w / 2, y + h - 0.85 - 0.4 * i, line, ha="center", va="center", fontsize=15, color=INK)

    def arrow(x0, x1, y, colour, dashed=False):
        ax.add_patch(FancyArrowPatch((x0, y), (x1, y), arrowstyle="-|>", mutation_scale=22, lw=2.2, color=colour,
                                     linestyle=(0, (4, 3)) if dashed else "-", shrinkA=0, shrinkB=0))

    def label(x, y, text, colour):
        ax.text(x, y, text, ha="center", va="center", fontsize=13, color=colour)

    y, h = 0.3, 2.15                     # outer boxes
    up, down = y + 1.45, y + 0.6         # read arrows (up), write arrows (down)

    box(0.05, y, 2.0, h, GREY, "Devices", ["WIB", "DAPHNE", "PDU"])
    # Bridge = polling + its own OPC UA server
    bx, bw = 3.55, 6.95
    ax.add_patch(FancyBboxPatch((bx, y - 0.2), bw, h + 0.75, boxstyle="round,pad=0,rounding_size=0.18",
                                fc="#eef3fe", ec=BLUE, lw=2))
    ax.text(bx + bw / 2, y + h + 0.3, "Bridge", ha="center", va="center", fontsize=20, weight="bold", color=BLUE)
    box(bx + 0.2, y, 3.9, h - 0.05, BLUE, "Polling",
        ["own timer per device", "≤ 32 reads in parallel", "no answer → Bad + error"], fill=False)
    box(bx + 4.85, y, 1.9, h - 0.05, BLUE, "OPC UA", ["value", "+ status"], fill=False)
    box(11.4, y, 1.9, h, GREY, "Ignition", ["displays", "historian", "switches"])

    arrow(2.1, 3.75, up, BLUE);             label(2.8, up + 0.25, "ZMQ / SNMP", BLUE)
    arrow(3.75, 2.1, down, ORANGE, True);   label(2.8, down - 0.25, "FEMB power", ORANGE)
    arrow(7.65, 8.4, up, BLUE)
    arrow(8.4, 7.65, down, ORANGE, True)
    arrow(10.3, 11.4, up, BLUE);            label(10.97, up + 0.25, "read", BLUE)
    arrow(11.4, 10.3, down, ORANGE, True);  label(10.97, down - 0.25, "write", ORANGE)

    return save(fig, out_dir("overview") / "bridge_scheme.png", dpi=200, bbox_inches="tight", pad_inches=0.05,
                facecolor="white")



def _clock(ax, x, y, r, colour, lw=1.8):
    """Clock icon (a device's own poll timer)."""
    ax.add_patch(Circle((x, y), r, fc="white", ec=colour, lw=lw))
    ax.plot([x, x], [y, y + 0.7 * r], color=colour, lw=lw * 0.9, solid_capstyle="round")
    ax.plot([x, x + 0.5 * r], [y, y], color=colour, lw=lw * 0.9, solid_capstyle="round")


def _step(ax, x, y, n, title, sub, colour):
    """Column header: numbered badge above a title and a grey subtitle."""
    if n is not None:
        ax.add_patch(Circle((x, y + 0.62), 0.2, fc=colour, ec="none", zorder=5))
        ax.text(x, y + 0.61, str(n), ha="center", va="center", fontsize=14, weight="bold", color="white", zorder=6)
    ax.text(x, y, title, ha="center", va="center", fontsize=17, weight="bold", color=colour)
    ax.text(x, y - 0.4, sub, ha="center", va="center", fontsize=14, color=GREY)


def read_scheme(data=None):
    """Slide scheme of how the bridge reads the devices (N = 1000): one poll task with its own timer per device,
    a shared pool of 32 read slots (request/reply to the device, Bad after the timeout), values + status written to the
    OPC UA server (read by Ignition), then sleep for the rest of the 5 s period and start again."""
    import numpy as np
    W, H = 13.33, 7.5
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")

    def rnd(x, y, w, h, **kw):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.12", **kw))

    def arr(p, q, colour, **kw):
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=20, lw=2.2, color=colour,
                                     shrinkA=0, shrinkB=0, **kw))

    WAIT, READ = ORANGE, BLUE              # slide colours: orange = waiting, blue = bridge work
    top, mid = 6.3, 4.25                     # column titles, flow line
    y0, h0 = 3.0, 2.55                       # the big boxes

    # 0) one poll task per device, each with its own timer
    _step(ax, 1.25, top, None, "One task per device", "N = 1000, each on its own", INK)
    for i, name in enumerate(["wib-001", "wib-002", "wib-003", None, "daphne-07", "pdu-12"]):
        yy = 5.2 - 0.62 * i
        if name is None:
            ax.text(1.25, yy + 0.18, "⋮", ha="center", va="center", fontsize=20, color=GREY)
            continue
        rnd(0.3, yy, 1.9, 0.46, fc="white", ec=GREY, lw=1.6)
        _clock(ax, 0.58, yy + 0.23, 0.15, GREY)
        ax.text(0.85, yy + 0.23, name, va="center", fontsize=13.5, color=INK, family="monospace")

    # 1) waiting room in front of the read slots
    _step(ax, 3.95, top, 1, "Wait for a slot", "all start together", WAIT)
    rnd(2.85, y0, 2.2, h0, fc=WAIT, alpha=0.07, ec="none")
    rnd(2.85, y0, 2.2, h0, fc="none", ec=WAIT, lw=1.6, ls=(0, (4, 3)))
    rng = np.random.default_rng(3)
    for k in range(34):
        col, row = k % 6, k // 6
        ax.add_patch(Circle((3.12 + 0.33 * col + rng.uniform(-0.04, 0.04),
                             5.25 - 0.4 * row + rng.uniform(-0.04, 0.04)), 0.1, fc=WAIT, alpha=0.75, ec="none"))
    ax.text(3.95, 2.7, "up to ~650 ms", ha="center", fontsize=14, color=WAIT, weight="bold")
    arr((2.25, mid), (2.8, mid), GREY)

    # 2) 32 read slots, request/reply to the devices below
    _step(ax, 6.7, top, 2, "Read the device", "32 at the same time", READ)
    for k in range(32):
        col, row = k % 4, k // 4
        busy = k not in (13, 22, 30)
        ax.add_patch(FancyBboxPatch((5.85 + 0.45 * col, 5.2 - 0.29 * row), 0.36, 0.2,
                                    boxstyle="round,pad=0,rounding_size=0.04",
                                    fc=READ if busy else "white", alpha=0.85 if busy else 1, ec=READ, lw=1.2))
    ax.text(6.7, 2.7, "~20 ms each", ha="center", fontsize=14, color=READ, weight="bold")
    arr((5.1, mid), (5.75, mid), WAIT)
    for i, (dev, proto) in enumerate((("WIB", "ZMQ"), ("DAPHNE", "ZMQ"), ("PDU", "SNMP"))):
        x = 5.55 + 1.05 * i
        rnd(x, 0.95, 0.95, 0.62, fc=LIGHT, ec=GREY, lw=1.6)
        ax.text(x + 0.475, 1.34, dev, ha="center", va="center", fontsize=12.5, weight="bold", color=INK)
        ax.text(x + 0.475, 1.1, proto, ha="center", va="center", fontsize=11, color=GREY)
    arr((6.45, 2.55), (6.45, 1.65), READ)
    arr((6.95, 1.65), (6.95, 2.55), READ)
    ax.text(6.35, 2.1, "request", ha="right", va="center", fontsize=12.5, color=READ)
    ax.text(7.05, 2.1, "reply", ha="left", va="center", fontsize=12.5, color=READ)
    ax.text(5.4, 1.26, "no reply before\nthe timeout → Bad", ha="right", va="center", fontsize=12.5, color=WAIT)

    # 3) write values + status into the bridge's OPC UA server; Ignition reads them there
    _step(ax, 9.55, top, 3, "Write to OPC UA", "~1 ms", BLUE)
    rnd(8.4, y0, 2.3, h0, fc="#eef3fe", ec=BLUE, lw=1.8)
    rows = [("wib-001", "", True), ("  TemperatureC", "41.2", False), ("  Femb0On", "True", False),
            ("  Available", "True", False), ("  LastError", '""', False), ("  Sequence", "1532", False)]
    for i, (k, v, head) in enumerate(rows):
        yy = 5.2 - 0.37 * i
        ax.text(8.55, yy, k, va="center", fontsize=12, color=BLUE if head else INK, family="monospace",
                weight="bold" if head else "normal")
        ax.text(10.55, yy, v, va="center", ha="right", fontsize=12, color=INK, family="monospace")
    ax.text(9.55, 2.7, "value + Good / Bad", ha="center", fontsize=14, color=BLUE, weight="bold")
    arr((7.7, mid), (8.35, mid), READ)
    rnd(8.8, 0.95, 1.5, 0.62, fc=LIGHT, ec=GREY, lw=1.6)
    ax.text(9.55, 1.26, "Ignition", ha="center", va="center", fontsize=15, weight="bold", color=GREY)
    arr((9.55, 2.55), (9.55, 1.65), BLUE)
    ax.text(9.65, 2.1, "reads", ha="left", va="center", fontsize=12.5, color=BLUE)

    # 4) sleep for the rest of the period, then the same task reads its device again
    _step(ax, 12.15, top, 4, "Sleep", "rest of the 5 s", GREY)
    rnd(11.35, y0, 1.6, h0, fc=LIGHT, alpha=0.5, ec=GREY, lw=1.6)
    _clock(ax, 12.15, 4.45, 0.5, GREY, lw=3)
    ax.text(12.15, 3.45, "~4.3–5 s", ha="center", fontsize=15, weight="bold", color=GREY)
    arr((10.75, mid), (11.3, mid), GREY)
    # loop back along the bottom to the task column
    path = [(12.15, 2.95), (12.15, 0.45), (1.25, 0.45), (1.25, 2.05)]
    ax.plot(*zip(*path[:-1]), color=GREY, lw=2, ls=(0, (4, 3)))
    arr(path[2], path[3], GREY, ls=(0, (4, 3)))
    ax.text(3.95, 0.6, "next period: the same task reads its device again", ha="center", va="bottom",
            fontsize=14, color=GREY)

    return save(fig, out_dir("overview") / "bridge_read_scheme.png", dpi=200, bbox_inches="tight", pad_inches=0.05,
                facecolor="white")
