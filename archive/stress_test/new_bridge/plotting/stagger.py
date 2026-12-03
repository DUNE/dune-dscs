"""Staggered start and fixed timetable vs the bridge as it is, and the CPU clock (governor powersave) puzzle.

Three runs, N = 1000, all --log-polls, snapshot off, gc.freeze(), on etapweber09:
  bunched              results/new_bridge_bunching_long     (the bridge as it is)
  staggered            results/new_bridge_stagger_1h        (--stagger)
  staggered + fixed    results/new_bridge_fixed_stagger_1h  (--stagger --fixed-schedule)
"""
import matplotlib.pyplot as plt
from matplotlib.legend_handler import HandlerTuple
from matplotlib.patches import Patch
import numpy as np
import pandas as pd

from .common import BLUE, GREY, INK, LIGHT, ORANGE, ORDER, RESULTS, STYLE_18, out_dir, period, polls_file, save, style

CASES = [("Bunched start", "new_bridge_bunching_long", GREY),
         ("Staggered start", "new_bridge_stagger_1h", BLUE),
         ("Staggered + fixed timetable", "new_bridge_fixed_stagger_1h", ORANGE)]
STYLE_CASES = {**STYLE_18, "axes.titlesize": 19}


def _out():
    return out_dir("three_cases")


@style({"font.size": 15, "xtick.labelsize": 15, "legend.fontsize": 14, "legend.frameon": False})
def scheme(data=None):
    """Scheme (not to scale): bunched vs staggered start. 6 devices, 2 read slots, one read 0.45 s, period 5 s
    (real: 1000 devices, 32 slots, ~19 ms). Device i of the staggered case starts at i/N x period."""
    n_dev, slots, read, per = 6, 2, 0.45, 5.0
    wait_c = "#d1d5db"

    def schedule(starts):
        """First come, first served on the read slots: (start, read begins) per device."""
        free = [0.0] * slots
        out = []
        for s in starts:
            i = min(range(slots), key=free.__getitem__)
            begin = max(s, free[i]); free[i] = begin + read
            out.append((s, begin))
        return out

    def draw(ax, starts, color, label, note):
        for dev, (s, begin) in enumerate(schedule(starts)):
            y = n_dev - dev
            if begin > s:
                ax.barh(y, begin - s, left=s, height=0.8, color=wait_c)
            ax.barh(y, read, left=begin, height=0.8, color=color)
        ax.set_xlim(0, per); ax.set_ylim(0.5, n_dev + 0.5); ax.set_yticks([])
        for side in ("left", "top", "right"):
            ax.spines[side].set_visible(False)
        ax.text(-0.03, (n_dev + 1) / 2, label, transform=ax.get_yaxis_transform(), ha="right", va="center",
                fontsize=15, weight="bold", color=color)
        ax.text(per, (n_dev + 1) / 2, note, ha="right", va="center", fontsize=15, color=INK)

    fig, (a, b) = plt.subplots(2, 1, figsize=(16, 3.9), sharex=True)
    draw(a, [0.0] * n_dev, ORANGE, "Now: all start\ntogether", "the last devices wait for a free read slot")
    draw(b, [i * per / n_dev for i in range(n_dev)], BLUE, "Stagger: device i\nstarts at i/N × 5 s", "")
    b.text(per, n_dev - 0.2, "nobody waits", ha="right", va="center", fontsize=15, color=INK)
    a.tick_params(axis="x", length=0)
    b.set_xlabel("Time in the 5 s cycle (s)", fontsize=15)
    fig.legend([Patch(color=wait_c), (Patch(color=ORANGE), Patch(color=BLUE))],
               ["waiting for a free read slot", "reading the device"], handler_map={tuple: HandlerTuple(ndivide=None)},
               loc="upper right", ncol=2, bbox_to_anchor=(0.99, 1.02), handlelength=3)
    fig.text(0.995, 0.01, "schematic: 6 devices, 2 read slots (real: 1000 devices, 32 slots)",
             ha="right", va="bottom", fontsize=11.5, color=GREY)
    fig.subplots_adjust(left=0.17, right=0.99, top=0.86, bottom=0.2, hspace=0.25)
    return save(fig, out_dir("lateness_investigation") / "6_stagger_scheme.png", dpi=200)


# CPU benchmark on etapweber09 (cpu_idle_benchmark.py --cpu 2 --pieces 2000 --pause-ms 5, governor powersave,
# 2026-12-01), median per round: (CPU time per piece in µs, clock in GHz)
BENCH = {"all at once": [(55, 4.34), (52, 4.50), (52, 4.50)],
         "spread out\n(5 ms pauses)": [(273, 1.07), (280, 1.05), (279, 1.06)]}


@style({"font.size": 14, "axes.labelsize": 16, "xtick.labelsize": 16, "ytick.labelsize": 14,
        "axes.spines.top": False, "axes.spines.right": False})
def cpu_benchmark(data=None):
    """Backup slide: the same Python work 2000 x, back to back vs with 5 ms pauses (values typed in from the
    benchmark output). With pauses the core clocks down to ~1 GHz, so the same work costs ~5 x the CPU time."""
    fig, axes = plt.subplots(1, 2, figsize=(14, 6.5))
    names, colors = list(BENCH), [ORANGE, BLUE]
    panels = [(0, "CPU time for the same piece of work", "CPU time (µs)", "{:.0f} µs"),
              (1, "Clock speed of the core", "Clock (GHz)", "{:.1f} GHz")]
    for ax, (k, title, ylabel, fmt) in zip(axes, panels):
        for i, (name, color) in enumerate(zip(names, colors)):
            values = [r[k] for r in BENCH[name]]
            ax.bar(i, np.median(values), width=0.6, color=color, alpha=0.85)
            ax.plot([i] * len(values), values, "o", color=INK, ms=6, zorder=3)
            ax.text(i, max(values) * 1.06, fmt.format(np.median(values)), ha="center", va="bottom",
                    fontsize=18, weight="bold", color=color)
        ax.set_xticks(range(len(names)), names)
        ax.set_title(title, loc="left", fontsize=18); ax.set_ylabel(ylabel)
        ax.set_ylim(0, max(r[k] for rs in BENCH.values() for r in rs) * 1.25)
        ax.grid(axis="y", color=LIGHT, lw=0.8); ax.set_axisbelow(True)
    fig.text(0.5, -0.02, "etapweber09, governor powersave, same Python work 2000×, 3 rounds (dots = each round)",
             ha="center", fontsize=13, color="#4b5563")
    fig.tight_layout(w_pad=4)
    return save(fig, out_dir("lateness_investigation") / "6c_cpu_idle_benchmark.png", dpi=200, bbox_inches="tight")


def _grid(ax):
    ax.grid(axis="y", color=LIGHT, lw=1); ax.set_axisbelow(True)
    ax.tick_params(length=6, width=1.2)


def _load_case(name, max_cycles):
    data = RESULTS / name
    path, n = polls_file(data)
    per = period(data, n)
    p = pd.read_csv(path, usecols=["device", "cycle", "start_unix_s", "queue_ms"])
    # from cycle 2: the bunched run has a one-off 0.33 s pause between its first two measured cycles
    # (all devices alike, at the start of the measurement), which is not drift
    p = p[(p.cycle >= 2) & (p.cycle <= max_cycles + 1)]
    s = p.pivot(index="cycle", columns="device", values="start_unix_s")
    s = s[s.notna().mean(axis=1) > 0.95]
    c = s.index.values
    start = s.values
    b = pd.read_csv(data / f"bridge_N{n}.csv").iloc[:max_cycles]
    return {"period": per, "minutes": (c - c[0]) * per / 60,
            "delay": start - (start[0] + (c[:, None] - c[0]) * per),
            "phase": np.mod(start - np.nanmin(start[0]), per),
            "queue_p95": p.groupby("cycle").queue_ms.quantile(0.95).reindex(c).values,
            "queue_all_p95": p.queue_ms.quantile(0.95), "cpu": b.cpu_percent.median(),
            "loop_lag": b.loop_lag_max_ms.median(), "errors": int(b.timeouts.sum() + b.comm_errors.sum())}


def _wrapped(w, per):
    w = w.copy()
    w[1:][np.abs(np.diff(w)) > per / 2] = np.nan
    return w


@style(STYLE_CASES)
def three_cases(data=None, minutes=60):
    """Bunched vs staggered vs staggered + fixed timetable, first hour (from cycle 2):
    10a start time within the period (every 50th device, colour = start order), 10b queue time (95 % per cycle,
    1 min running median), 10c missed polls (median device), 10e = 10b + 10c side by side, 10d table."""
    runs = [(title, col, _load_case(name, int(minutes * 12))) for title, name, col in CASES]
    out = _out()
    end = min(r["minutes"][-1] for _, _, r in runs)
    paths = []

    # 10a: start time within the period
    fig, axs = plt.subplots(1, 3, figsize=(18, 6.5), sharey=True, gridspec_kw={"wspace": 0.1})
    for ax, (title, col, r) in zip(axs, runs):
        n = r["phase"].shape[1]
        for i in range(0, n, 50):
            ax.plot(r["minutes"], _wrapped(r["phase"][:, i], r["period"]), color=ORDER(i / (n - 1)), lw=1.6)
        ax.set_title(title, color=col if col != GREY else INK)
        ax.set_xlim(0, end); ax.set_ylim(0, r["period"]); ax.set_xlabel("Time (min)")
        _grid(ax)
    axs[0].set_ylabel("Start time in period (s)")
    paths.append(save(fig, out / "10a_start_times.png", dpi=200))

    # 10b: queue time
    fig, ax = plt.subplots(figsize=(13, 6.5))
    for title, col, r in runs:
        q = pd.Series(r["queue_p95"]).rolling(12, center=True, min_periods=1).median()
        ax.plot(r["minutes"], q, color=col, label=title)
    ax.set_xlim(0, end); ax.set_ylim(0, None)
    ax.set_xlabel("Time (min)"); ax.set_ylabel("Wait for a read slot (ms)")
    ax.set_title("Queue time, 95 % of polls")
    ax.legend(frameon=False, loc="upper right")
    _grid(ax)
    paths.append(save(fig, out / "10b_queue.png", dpi=200))

    # 10c: missed polls
    fig, ax = plt.subplots(figsize=(13, 6.5))
    ends = []
    for title, col, r in runs:
        m = np.nanmedian(r["delay"] / r["period"], axis=1)
        ax.plot(r["minutes"], m, color=col, label=title)
        ends.append(m[r["minutes"] <= end][-1])
    ax.set_xlim(0, end); ax.set_ylim(min(0, ax.get_ylim()[0]), None)
    ax.set_xlabel("Time (min)"); ax.set_ylabel("Missed polls per device")
    ax.set_title("Missed polls (median device)")
    ax.legend(frameon=False, loc="upper left")
    _grid(ax)
    paths.append(save(fig, out / "10c_missed_polls.png", dpi=200))

    # 10e: queue time and missed polls side by side, legend in the left panel
    fig, (aq, am) = plt.subplots(1, 2, figsize=(18, 6.8), gridspec_kw={"wspace": 0.28})
    for title, col, r in runs:
        q = pd.Series(r["queue_p95"]).rolling(12, center=True, min_periods=1).median()
        aq.plot(r["minutes"], q, color=col, label=title, ls=(0, (3, 2)) if col == ORANGE else "-")
        am.plot(r["minutes"], np.nanmedian(r["delay"] / r["period"], axis=1), color=col, label=title)
    aq.set_ylim(-20, None); aq.set_ylabel("Wait for a read slot (ms)")
    aq.annotate("Both staggered cases:\n0.02 ms", xy=(45, 0), xytext=(45, 180),
                ha="center", fontsize=17, color=INK, arrowprops=dict(arrowstyle="->", color=INK, lw=1.2))
    aq.set_title("Queue time, 95 % of polls")
    am.set_ylim(min(0, am.get_ylim()[0]), None); am.set_ylabel("Missed polls per device")
    am.set_title("Missed polls (median device)")
    for ax in (aq, am):
        ax.set_xlim(0, end); ax.set_xlabel("Time (min)"); _grid(ax)
    aq.legend(*am.get_legend_handles_labels(), loc="upper right", frameon=False, fontsize=17)
    paths.append(save(fig, out / "10e_queue_and_missed.png", dpi=200))

    # 10d: summary table
    rows = [("Queue time, 95 % of polls", [f"{r['queue_all_p95']:.0f} ms" if r["queue_all_p95"] >= 1
                                            else f"{r['queue_all_p95']:.2f} ms" for _, _, r in runs]),
            (f"Delay after {end:.0f} min (median)", [f"{max(0.0, np.nanmedian(r['delay'][-1]) * 1000):.0f} ms" for _, _, r in runs]),
            (f"Missed polls per device ({end:.0f} min)", [f"{max(0, e):.2f}" for e in ends]),
            ("Lost measurements", [f"{max(0, e) / (end * 12) * 100:.3f} %" for e in ends]),
            ("Bridge CPU (median)", [f"{r['cpu']:.0f} %" for _, _, r in runs]),
            ("Errors", [str(r["errors"]) for _, _, r in runs])]
    fig, ax = plt.subplots(figsize=(16, 4.6)); ax.axis("off")
    tab = ax.table(cellText=[v for _, v in rows], rowLabels=[k for k, _ in rows],
                   colLabels=[t for t, _, _ in runs], cellLoc="center", rowLoc="left", loc="center")
    tab.auto_set_font_size(False); tab.set_fontsize(17); tab.scale(1, 2.6)
    for (i, j), cell in tab.get_celld().items():
        cell.set_edgecolor(LIGHT)
        if i == 0:
            cell.set_text_props(weight="bold", color=[GREY, BLUE, ORANGE][j] if j >= 0 else INK)
            if j == 0:
                cell.get_text().set_color(INK)
    paths.append(save(fig, out / "10d_summary.png", dpi=200))
    for k, v in rows:
        print(f"{k:38s}", " | ".join(f"{x:>12s}" for x in v))
    return paths


@style({k: v for k, v in STYLE_CASES.items() if k not in ("lines.linewidth", "legend.frameon")})
def three_cases_cpu(data=None, minutes=60):
    """10f: why the CPU load differs. Left: bridge CPU. Right: time to write one device's values into the OPC UA
    server (publish_mean_ms) - pure CPU and the same work in all three cases, so longer = slower clock
    (governor powersave). Medians over the first hour, from window 2."""
    last = int(minutes * 12) + 1
    labels = {"Bunched start": "Bunched\nstart", "Staggered start": "Staggered\nstart",
              "Staggered + fixed timetable": "Staggered +\nfixed timetable"}
    rows = []
    for title, name, col in CASES:
        b = pd.read_csv(next((RESULTS / name).glob("bridge_N*.csv")))
        b = b[(b.window >= 2) & (b.window <= last)]
        rows.append((labels[title], col, b.cpu_percent.median(), b.publish_mean_ms.median()))

    fig, axs = plt.subplots(1, 2, figsize=(18, 6.8), gridspec_kw={"wspace": 0.3})
    panels = [("Bridge CPU", "CPU (% of one core)", 2, "{:.0f} %"),
              ("Writing one device's values (same work)", "Time per device (ms)", 3, "{:.2f} ms")]
    for ax, (title, ylabel, k, fmt) in zip(axs, panels):
        vals = [r[k] for r in rows]
        bars = ax.bar(range(3), vals, color=[r[1] for r in rows], width=0.6)
        for bar, v in zip(bars, vals):
            ax.text(bar.get_x() + bar.get_width() / 2, v, fmt.format(v), ha="center", va="bottom",
                    fontsize=18, color=INK)
        ax.set_xticks(range(3), [r[0] for r in rows])
        ax.set_ylim(0, max(vals) * 1.18); ax.set_ylabel(ylabel); ax.set_title(title)
        ax.grid(axis="y", color=LIGHT, lw=1); ax.set_axisbelow(True)
        ax.tick_params(length=6, width=1.2); ax.tick_params(axis="x", length=0)
    for label, _, cpu, pub in rows:
        print(f"{label.replace(chr(10), ' '):32s} CPU {cpu:5.1f} %   write {pub:.3f} ms")
    return save(fig, _out() / "10f_cpu.png", dpi=200)
