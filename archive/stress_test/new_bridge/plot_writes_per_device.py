"""Backup slide: the 18 OPC UA writes per device and poll (14 WIB values + 4 status nodes).

    ~/DSCS/opcua-env/bin/python new_bridge/plot_writes_per_device.py
Writes figures/new_bridge_scaling/writes_per_device.png.
Variables from examples/bridge-varying.yaml (template of the scaling runs); status nodes from
src/dune_dscs/bridge.py (Available, LastError, LastSuccess, Sequence).
"""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "figures/new_bridge_scaling"; OUT.mkdir(parents=True, exist_ok=True)
# same palette as the other slide figures: blue = WIB values, orange = bridge status, grey = neutral
BLUE, ORANGE, GREY, INK = "#2563eb", "#d97706", "#6b7280", "#111827"
FILL = {BLUE: "#dbeafe", ORANGE: "#ffedd5", GREY: "#f3f4f6"}

fig = plt.figure(figsize=(16, 8.25))
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 100); ax.set_ylim(-4.3, 47.5); ax.axis("off")


def box(x, y, w, h, color, lw=3):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2",
                                fc=FILL[color], ec=color, lw=lw))


def arrow(a, b, color, text, dy=1.0):
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle="-|>", color=color, lw=3, mutation_scale=28))
    ax.text((a[0] + b[0]) / 2, a[1] + dy, text, ha="center", va="bottom", fontsize=16, color=color,
            linespacing=1.25)


# WIB and bridge
box(1.5, 20, 15, 11, GREY)
ax.text(9, 28.8, "WIB", ha="center", va="top", fontsize=24, fontweight="bold", color=INK)
ax.text(9, 24.6, "(emulator)", ha="center", va="top", fontsize=17, color=GREY)
box(27.5, 20, 15, 11, GREY)
ax.text(35, 28.8, "Bridge", ha="center", va="top", fontsize=24, fontweight="bold", color=INK)
ax.text(35, 24.6, "every 5 s", ha="center", va="top", fontsize=17, color=GREY)
arrow((17.2, 25.5), (27, 25.5), INK, "1 read\n14 values")

# OPC UA nodes of one device
values = [("Temperature", "TemperatureC"),
          ("FEMB power", "Femb0On … Femb3On  (4)"),
          ("Board voltages", "0V85, 0V9, 1V2, 1V8,\n2V5, 3V3, 5V  (7)"),
          ("Timing", "TimingEndpointStatus"),
          ("Software", "ServerSoftwareVersion")]
status = [("Available", "read OK?"), ("LastError", "error text"),
          ("LastSuccess", "time of last good read"), ("Sequence", "count of good reads")]

box(54, 19.5, 44.5, 26, BLUE)
ax.text(56, 44.3, "14 WIB values", fontsize=22, fontweight="bold", color=BLUE, va="top")
y = 39.6
for group, names in values:
    ax.text(56, y, group, fontsize=17, fontweight="bold", color=INK, va="top")
    ax.text(71, y, names, fontsize=17, color=INK, va="top", linespacing=1.25)
    y -= 6.2 if "\n" in names else 3.9

box(54, -2.8, 44.5, 17.3, ORANGE)
ax.text(56, 12.8, "4 status nodes (set by the bridge)", fontsize=22, fontweight="bold", color=ORANGE, va="top")
y = 7.6
for i, (name, what) in enumerate(status):
    x = 56 + (i % 2) * 22
    ax.text(x, y - (i // 2) * 5.8, name, fontsize=17, fontweight="bold", color=INK, va="top")
    ax.text(x, y - (i // 2) * 5.8 - 2.1, what, fontsize=14.5, color=GREY, va="top")

arrow((43.2, 28), (53.3, 32), BLUE, "")
arrow((43.2, 23), (53.3, 5), ORANGE, "")
ax.text(46.5, 31.6, "14 writes", ha="center", va="bottom", fontsize=17, fontweight="bold", color=BLUE, rotation=22)
ax.text(46.6, 12.6, "4 writes", ha="center", va="center", fontsize=17, fontweight="bold", color=ORANGE, rotation=-58)

# total
ax.text(22, 8, "= 18 OPC UA writes\nper device every 5 s", ha="center", va="center", fontsize=24,
        fontweight="bold", color=INK, linespacing=1.3)
ax.text(22, 0.5, "N = 1000  →  18 000 writes per 5 s", ha="center", va="center", fontsize=17, color=GREY)

out = OUT / "writes_per_device.png"
fig.savefig(out, dpi=150, bbox_inches="tight", pad_inches=0.2)
print(out)
