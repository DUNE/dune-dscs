"""Scaling series and old vs new bridge: CPU, RAM, OPC UA publish cost, writes per device, request times.

Old bridge = stress_test/results/bridge_cpu_both (one row per polling cycle). New bridge scans:
new_bridge_scaling (first full scan, snapshot every 5 s) and new_bridge_normal_scan (normal use, no --metrics).
"""
import json

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import numpy as np
import pandas as pd

from .common import (BLUE, GREEN, GREY, INK, LIGHT, OLD_BRIDGE, ORANGE, RESULTS, STYLE_14, STYLE_18, out_dir,
                     save, scan, style)

MIN_N = 100  # CPU per read: N = 10 left out, fixed background CPU (server, timers) divided by very few reads
NODES = {"old": 6, "new": 35}  # OPC UA nodes per device, from the code (see ram())


@style(STYLE_14, {"legend.fontsize": 18})
def cpu(data=None):
    """CPU time per device read and per variable vs N, new vs old bridge.

    CPU time in a window (new) or cycle (old) = cpu_percent / 100 x its length; both bridges measure the whole
    process (user + system, all threads, including the in-process OPC UA server). Normalised per device read
    (new polls, old attempts) and per variable (new 14, old 3 per read). Median and 5-95 % per N.
    """
    def load(folder, length_col, reads_col, variables):
        rows = []
        for n, path in scan(folder).items():
            if n < MIN_N:
                continue
            d = pd.read_csv(path)
            d = d[d[reads_col] > 0]
            cpu_ms = d.cpu_percent / 100 * d[length_col] * 1000
            row = {"N": n}
            for key, values in (("read", cpu_ms / d[reads_col]), ("var", 1000 * cpu_ms / (d[reads_col] * variables))):
                row[key], row[key + "_p05"], row[key + "_p95"] = values.median(), values.quantile(0.05), values.quantile(0.95)
            rows.append(row)
        return pd.DataFrame(rows).sort_values("N")

    new = load(RESULTS / "new_bridge_normal_scan", "window_s", "polls", 14)
    old = load(OLD_BRIDGE, "cycle_s", "attempts", 3)
    fig, axs = plt.subplots(1, 2, figsize=(16, 6.5))
    panels = [("read", "CPU time per device read", "CPU time (ms)"),
              ("var", "CPU time per variable delivered", "CPU time (µs)")]
    for ax, (key, title, ylabel) in zip(axs, panels):
        for s, color, name in ((old, ORANGE, "old bridge"), (new, BLUE, "new bridge")):
            ax.fill_between(s.N, s[key + "_p05"], s[key + "_p95"], color=color, alpha=0.18, lw=0)
            ax.plot(s.N, s[key], "o-", color=color, ms=7, label=name)
        ax.set_title(title, loc="left", fontsize=18)
        ax.set_xlabel("Number of devices N"); ax.set_ylabel(ylabel); ax.set_xlim(0, 1050)
        ax.set_ylim(0, max(old[key + "_p95"].max(), new[key + "_p95"].max()) * 1.3)
        ax.grid(axis="y", color=LIGHT, lw=0.8); ax.set_axisbelow(True)
        ax.legend(loc="upper right")
    fig.tight_layout(w_pad=3)
    print(pd.merge(new, old, on="N", suffixes=("_new", "_old"))[["N", "read_new", "read_old", "var_new", "var_old"]]
          .round(3).to_string(index=False))
    return save(fig, out_dir("new_bridge_scaling") / "cpu_normalised_vs_N.png", dpi=200)


@style(STYLE_14, {"axes.labelsize": 15, "legend.fontsize": 15})
def ram(data=None):
    """RAM vs N: old bridge, new bridge with metrics on (new_bridge_scaling) and off (new_bridge_normal_scan).

    Per N the median RSS; extra RAM per device = slope of a straight-line fit. OPC UA nodes per device: old
    1 device object + 2 sensor objects + 3 variables = 6; new 1 folder + 6 status variables + 14 values +
    14 Unit properties = 35.
    """
    def load(folder):
        s = pd.DataFrame([{"N": n, "ram": pd.read_csv(p).ram_mb.median()} for n, p in scan(folder).items()])
        return s, np.polyfit(s.N, s.ram, 1)[0] * 1000  # kB per device

    series = [("Old bridge", OLD_BRIDGE, ORANGE, "old"),
              ("New bridge, metrics on", RESULTS / "new_bridge_scaling", BLUE, "new"),
              ("New bridge, metrics off", RESULTS / "new_bridge_normal_scan", GREEN, "new")]
    data = [(name, *load(folder), color, kind) for name, folder, color, kind in series]

    fig = plt.figure(figsize=(14, 5.2))
    gs = fig.add_gridspec(1, 3, width_ratios=[2.2, 1.3, 1], wspace=0.25)
    a, b, c = fig.add_subplot(gs[0]), fig.add_subplot(gs[1]), fig.add_subplot(gs[2])
    for name, s, slope, color, _ in data:
        a.plot(s.N, s.ram, "o-", color=color, ms=6, label=name)
        a.text(1025, s.ram.iloc[-1], f"{s.ram.iloc[-1]:.0f} MB", color=color, va="center", ha="left", fontsize=14)
    a.set_xlim(-20, 1150); a.set_ylim(75, 640)
    a.set_xlabel("Number of devices, N"); a.set_ylabel("RAM (MB)")
    a.set_title("Memory used by the bridge", loc="left", fontsize=17)
    a.grid(axis="y", color=LIGHT, lw=0.8); a.set_axisbelow(True)
    a.legend(loc="upper left")

    slopes = [slope for _, _, slope, _, _ in data]
    b.bar(range(3), slopes, color=[d[3] for d in data], width=0.65)
    for i, v in enumerate(slopes):
        b.text(i, v, f"{v:.0f} kB", ha="center", va="bottom", fontsize=14)
    b.set_xticks(range(3), ["Old", "New\n(on)", "New\n(off)"])
    b.set_title("Extra RAM per device", loc="left", fontsize=15)
    c.bar(range(2), [NODES["old"], NODES["new"]], color=[ORANGE, GREY], width=0.65)
    for i, v in enumerate([NODES["old"], NODES["new"]]):
        c.text(i, v, str(v), ha="center", va="bottom", fontsize=14)
    c.set_xticks(range(2), ["Old", "New"])
    c.set_title("OPC UA nodes per device", loc="left", fontsize=15)
    for ax, top in ((b, max(slopes) * 1.2), (c, NODES["new"] * 1.2)):
        ax.set_ylim(0, top); ax.set_yticks([]); ax.spines["left"].set_visible(False)

    per_node = [f"{slope / NODES[kind]:.0f}" for _, _, slope, _, kind in data]
    fig.text(0.5, -0.04, f"Extra RAM per device = slope of the RAM line. Per OPC UA node: old ≈ {per_node[0]} kB, "
             f"new ≈ {per_node[1]} kB (metrics on) / ≈ {per_node[2]} kB (metrics off).\nThe new bridge needs more "
             "memory mainly because it publishes more per device (14 values + 6 status variables + 14 unit properties).",
             ha="center", va="top", fontsize=12.5)
    for name, s, slope, _, kind in data:
        print(f"{name}: N=1000 {s.ram.iloc[-1]:.0f} MB, {slope:.0f} kB/device, {slope / NODES[kind]:.1f} kB/node")
    out = out_dir("new_bridge_scaling/slides")
    return save(fig, out / "ram_old_vs_new_metrics_off.png", dpi=200, bbox_inches="tight")


@style(STYLE_14)
def publish_per_write(data=None):
    """OPC UA publish time per write vs N, new vs old bridge.

    Per write removes both workload differences (new: 18 writes per device read, per 5 s window; old: 3 writes
    per device read, per polling cycle of 1.3-3.9 s). New: publish_total_ms / opcua_writes per window
    (new_bridge_scaling); old: update_total_ms / node_writes per cycle. Median and 5-95 % per N.
    Note: the library alone is not cheaper per write (old 7 µs, new 15 µs); the old run's 37 µs comes from its
    work pattern (CPU clocked down between devices).
    """
    def load(folder, time_col, writes_col):
        rows = []
        for n, path in scan(folder).items():
            d = pd.read_csv(path)
            d = d[d[writes_col] > 0]
            us = 1000 * d[time_col] / d[writes_col]
            rows.append({"N": n, "median": us.median(), "p05": us.quantile(0.05), "p95": us.quantile(0.95),
                         "samples": len(us)})
        return pd.DataFrame(rows).sort_values("N")

    new = load(RESULTS / "new_bridge_scaling", "publish_total_ms", "opcua_writes")
    old = load(OLD_BRIDGE, "update_total_ms", "node_writes")
    fig, ax = plt.subplots(figsize=(12, 6.5))
    for s, color, name in ((old, ORANGE, "old bridge (python-opcua, 3 writes per device)"),
                           (new, BLUE, "new bridge (asyncua, 18 writes per device)")):
        ax.fill_between(s.N, s.p05, s.p95, color=color, alpha=0.18, lw=0)
        ax.plot(s.N, s["median"], "o-", color=color, ms=7, label=name)
    ax.plot([], [], " ", label="band: 5–95 % of windows")
    ax.set_xlim(0, 1050); ax.set_ylim(0, max(old.p95.max(), new.p95.max()) * 1.35)
    ax.set_xlabel("Number of devices N"); ax.set_ylabel("Publish time per OPC UA write (µs)")
    ax.set_title("OPC UA publish time per write", loc="left", fontsize=18)
    ax.grid(axis="y", color=LIGHT, lw=0.8); ax.set_axisbelow(True)
    ax.legend(loc="upper right")
    fig.tight_layout()
    print(pd.merge(new, old, on="N", suffixes=("_new", "_old"))[["N", "median_new", "median_old", "samples_new",
                                                                 "samples_old"]].round(1).to_string(index=False))
    return save(fig, out_dir("new_bridge_scaling") / "publish_per_write_vs_N.png", dpi=200)


@style(STYLE_14, {"legend.fontsize": 20})
def publish_total(data=None):
    """Total OPC UA publish time per window vs N (new_bridge_scaling) with its model:
    N x 18 writes per device read (14 values + 4 status nodes) x median time per write."""
    rows, per_write = [], []
    for n, path in scan(RESULTS / "new_bridge_scaling").items():
        d = pd.read_csv(path)
        rows.append({"N": n, "median": d.publish_total_ms.median(),
                     "p05": d.publish_total_ms.quantile(0.05), "p95": d.publish_total_ms.quantile(0.95)})
        per_write.append(1000 * (d.publish_total_ms / d.opcua_writes).median())  # µs
    s = pd.DataFrame(rows).sort_values("N")
    us = float(np.median(per_write))
    fig, ax = plt.subplots(figsize=(12, 6.5))
    n = np.linspace(0, 1000, 101)
    ax.fill_between(s.N, s.p05, s.p95, color=BLUE, alpha=0.18, lw=0, label="5–95 % of windows")
    ax.plot(s.N, s["median"], "o-", color=BLUE, ms=7, label="median of windows")
    ax.plot(n, n * 18 * us / 1000, "--", color=INK, lw=2, label="model")
    ax.set_xlim(0, 1050); ax.set_ylim(0, s.p95.max() * 1.15)
    ax.set_xlabel("Number of devices N"); ax.set_ylabel("Total publish time per 5 s window (ms)")
    ax.set_title("OPC UA publish time, total per window", loc="left", fontsize=18)
    ax.grid(axis="y", color=LIGHT, lw=0.8); ax.set_axisbelow(True)
    ax.legend(loc="upper left")
    fig.tight_layout()
    print(f"{us:.1f} us/write x 18")
    return save(fig, out_dir("new_bridge_scaling") / "publish_total_vs_N.png", dpi=200)


@style()
def writes_per_device(data=None):
    """Scheme: the 18 OPC UA writes per device and poll (14 WIB values + 4 status nodes).
    Variables from examples/bridge-varying.yaml, status nodes from src/dune_dscs/bridge.py."""
    fill = {BLUE: "#dbeafe", ORANGE: "#ffedd5", GREY: "#f3f4f6"}
    fig = plt.figure(figsize=(16, 8.25))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 100); ax.set_ylim(-4.3, 47.5); ax.axis("off")

    def box(x, y, w, h, color, lw=3):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=1.2",
                                    fc=fill[color], ec=color, lw=lw))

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

    ax.text(22, 8, "= 18 OPC UA writes\nper device every 5 s", ha="center", va="center", fontsize=24,
            fontweight="bold", color=INK, linespacing=1.3)
    ax.text(22, 0.5, "N = 1000  →  18 000 writes per 5 s", ha="center", va="center", fontsize=17, color=GREY)
    return save(fig, out_dir("new_bridge_scaling") / "writes_per_device.png", dpi=150, bbox_inches="tight",
                pad_inches=0.2)


@style(STYLE_14)
def lateness_vs_n(data):
    """Poll-start lateness and event-loop lag vs N, side by side: maximum per window, median and 5-95 % per N."""
    rows = []
    for n, path in scan(data).items():
        d = pd.read_csv(path)
        row = {"N": n, "windows": len(d)}
        for col in ("lateness_max_ms", "loop_lag_max_ms"):
            row[col + "_med"] = d[col].median()
            row[col + "_p05"] = d[col].quantile(0.05)
            row[col + "_p95"] = d[col].quantile(0.95)
        rows.append(row)
    s = pd.DataFrame(rows).sort_values("N")

    fig, axs = plt.subplots(1, 2, figsize=(16, 6.5))
    panels = [("lateness_max_ms", "Lateness (poll start)", ORANGE), ("loop_lag_max_ms", "Event-loop lag", BLUE)]
    for ax, (col, title, color) in zip(axs, panels):
        ax.fill_between(s.N, s[col + "_p05"], s[col + "_p95"], color=color, alpha=0.18, lw=0,
                        label="5–95 % of windows")
        ax.plot(s.N, s[col + "_med"], "o-", color=color, ms=7, label="median of windows")
        ax.set_title(f"{title}, maximum per 5 s window", loc="left", fontsize=17)
        ax.set_xlabel("Number of devices N"); ax.set_xlim(0, 1050)
        ax.legend(loc="upper left")
        ax.grid(axis="y", color=LIGHT, lw=0.8); ax.set_axisbelow(True)
        ax.set_ylabel("Time (ms)"); ax.set_ylim(0, s[col + "_p95"].max() * 1.3)
    fig.tight_layout(w_pad=3)
    print(s[["N", "windows", "lateness_max_ms_med", "lateness_max_ms_p95", "loop_lag_max_ms_med",
             "loop_lag_max_ms_p95"]].round(1).to_string(index=False))
    return save(fig, out_dir(data.name) / "lateness_and_loop_lag_vs_N.png", dpi=200)


REQ = ["sensors", "femb", "timing", "version"]
REQ_COLORS = {"sensors": "#0072B2", "femb": "#56B4E9", "timing": "#009E73", "version": "#E69F00",
              "bridge overhead": "#9ca3af"}
STALL_MS = 100


@style({k: v for k, v in STYLE_18.items() if k not in ("lines.linewidth", "axes.linewidth", "legend.frameon")})
def request_types(data):
    """One device read split into its four WIB requests (ZMQ round trips) and the bridge overhead.

    Needs a --log-polls run with the req_*_ms columns (runs from 2026-12-01 on). Bridge overhead = query_ms minus
    the four round trips (decoding, asyncio scheduling). Means per 10 min (1 min for runs up to 5 h), without
    polls that hit an emulator stall (four requests together > 100 ms, ~0.06 %). Left: stacked over time.
    Right: remote emulator hosts vs the host the bridge ran on.
    """
    st = json.loads(next(data.glob("bridge_N*_settings.json")).read_text())
    cols = [f"req_{r}_ms" for r in REQ]
    p = pd.read_csv(next(data.glob("polls_N*.csv")), usecols=["device", "start_unix_s", "query_ms", "error"] + cols,
                    dtype={c: "float32" for c in cols + ["query_ms"]})
    p = p[p.error.isna()].dropna(subset=cols)
    p.columns = [c[4:-3] if c.startswith("req_") else c for c in p.columns]
    stalled = p[REQ].sum(axis=1) > STALL_MS
    p = p[~stalled].copy()
    p["bridge overhead"] = p.query_ms - p[REQ].sum(axis=1)
    parts = REQ + ["bridge overhead"]
    p["t"] = (p.start_unix_s - p.start_unix_s.min()) / 3600
    long_run = p.t.max() > 5
    p["bin"] = (p.t * 6).astype(int) / 6 if long_run else (p.t * 60).astype(int) / 60  # 10 min or 1 min
    m = p.groupby("bin")[parts].mean()

    # host the bridge ran on (its emulators are reached without the network)
    hosts = [h["name"] for h in st["hosts"]]
    bridge_host = next((h for h in hosts if h.lower().replace("weber", "") in st["host"].lower().replace("etapweber", "")), None)
    p["local"] = np.array(hosts)[(p.device.values - 1) % len(hosts)] == bridge_host

    fig, (a, b) = plt.subplots(1, 2, figsize=(16, 6.5), gridspec_kw={"width_ratios": [1.7, 1], "wspace": 0.25})
    a.stackplot(m.index, [m[c] for c in parts], colors=[REQ_COLORS[c] for c in parts], alpha=0.9, lw=0)
    a.set_xlim(0, m.index[-1]); a.set_ylim(0, m.sum(axis=1).max() * 1.15)
    a.set_xlabel("Time (h)"); a.set_ylabel("Device read (ms)")
    a.set_title("One device read, split by request")
    a.grid(axis="y", color=LIGHT); a.set_axisbelow(True)

    groups = [("remote hosts", p[~p.local])] + ([("same host\nas bridge", p[p.local])] if bridge_host else [])
    for k, (name, g) in enumerate(groups):
        left = 0
        for c in parts:
            v = g[c].mean()
            b.barh(k, v, left=left, color=REQ_COLORS[c], height=0.6)
            if v > 1.5:
                b.text(left + v / 2, k, f"{v:.1f}", ha="center", va="center", fontsize=15, color="white")
            left += v
        b.text(left + 0.2, k, f"{left:.1f} ms", va="center", fontsize=17, color=INK)
    b.set_yticks(range(len(groups))); b.set_yticklabels([n for n, _ in groups]); b.invert_yaxis()
    b.set_xlim(0, max(g[parts].mean().sum() for _, g in groups) * 1.3)
    b.set_xlabel("Mean (ms)"); b.set_title("Remote vs. local emulators")
    b.spines["left"].set_visible(False); b.tick_params(axis="y", length=0)
    handles = [plt.Rectangle((0, 0), 1, 1, color=REQ_COLORS[c]) for c in parts]
    fig.legend(handles, parts, loc="lower center", ncol=5, frameon=False, bbox_to_anchor=(0.5, -0.08), fontsize=17)
    print(f"stalled polls left out: {stalled.sum()} of {len(stalled)} ({100 * stalled.mean():.3f} %) | "
          f"bridge host: {bridge_host}")
    for name, g in groups:
        print(name.replace("\n", " "), {c: round(float(g[c].mean()), 2) for c in parts},
              "total", round(float(g[parts].mean().sum()), 2))
    return save(fig, out_dir(data.name) / "request_types.png", dpi=200)
