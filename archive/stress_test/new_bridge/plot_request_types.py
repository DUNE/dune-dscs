#!/usr/bin/env python3
"""Slide: one device read split into its four WIB requests (ZMQ round trips) and the bridge overhead.

    ~/DSCS/opcua-env/bin/python new_bridge/plot_request_types.py --data-dir results/new_bridge_bunching_10h

Needs a --log-polls run with the req_*_ms columns (runs from 2026-12-01 on). Per poll:
  sensors, femb, timing, version   round trip of each WIB request (they run one after the other)
  bridge overhead                  query_ms minus the four round trips (decoding, asyncio scheduling)
Means per 10 min, without polls that hit an emulator stall (four requests together > 100 ms, ~0.06 %);
means are used because they add up exactly to the mean device read.
Left: stacked over time. Right: the same split for remote emulator hosts and for the host the bridge ran on.
Writes figures/<data-dir name>/request_types.png.
"""
import argparse
import json
from pathlib import Path

import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

R = Path(__file__).resolve().parents[1]
REQ = ["sensors", "femb", "timing", "version"]
COLORS = {"sensors": "#0072B2", "femb": "#56B4E9", "timing": "#009E73", "version": "#E69F00",
          "bridge overhead": "#9ca3af"}
INK, LIGHT = "#111827", "#e5e7eb"
plt.rcParams.update({"font.size": 18, "axes.labelsize": 20, "xtick.labelsize": 17, "ytick.labelsize": 17,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 20,
                     "axes.titlelocation": "left", "axes.titlepad": 14, "savefig.bbox": "tight"})
STALL_MS = 100


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data-dir", type=Path, default=Path("results/new_bridge_bunching_10h"))
    args = ap.parse_args()
    data = args.data_dir if args.data_dir.is_absolute() else R / args.data_dir
    st = json.loads(next(data.glob("bridge_N*_settings.json")).read_text())
    cols = [f"req_{r}_ms" for r in REQ]
    p = pd.read_csv(next(data.glob("polls_N*.csv")), usecols=["device", "start_unix_s", "query_ms", "error"] + cols,
                    dtype={c: "float32" for c in cols + ["query_ms"]})
    p = p[p.error.isna()].dropna(subset=cols)
    p.columns = [c[4:-3] if c.startswith("req_") else c for c in p.columns]
    four = p[REQ].sum(axis=1)
    stalled = four > STALL_MS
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
    a.stackplot(m.index, [m[c] for c in parts], colors=[COLORS[c] for c in parts], alpha=0.9, lw=0)
    a.set_xlim(0, m.index[-1]); a.set_ylim(0, m.sum(axis=1).max() * 1.15)
    a.set_xlabel("Time (h)" if long_run else "Time (h)"); a.set_ylabel("Device read (ms)")
    a.set_title("One device read, split by request")
    a.grid(axis="y", color=LIGHT); a.set_axisbelow(True)

    groups = [("remote hosts", p[~p.local])] + ([(f"same host\nas bridge", p[p.local])] if bridge_host else [])
    for k, (name, g) in enumerate(groups):
        left = 0
        for c in parts:
            v = g[c].mean()
            b.barh(k, v, left=left, color=COLORS[c], height=0.6)
            if v > 1.5:
                b.text(left + v / 2, k, f"{v:.1f}", ha="center", va="center", fontsize=15, color="white")
            left += v
        b.text(left + 0.2, k, f"{left:.1f} ms", va="center", fontsize=17, color=INK)
    b.set_yticks(range(len(groups))); b.set_yticklabels([n for n, _ in groups]); b.invert_yaxis()
    b.set_xlim(0, max(g[parts].mean().sum() for _, g in groups) * 1.3)
    b.set_xlabel("Mean (ms)"); b.set_title("Remote vs. local emulators")
    b.spines["left"].set_visible(False); b.tick_params(axis="y", length=0)
    handles = [plt.Rectangle((0, 0), 1, 1, color=COLORS[c]) for c in parts]
    fig.legend(handles, parts, loc="lower center", ncol=5, frameon=False, bbox_to_anchor=(0.5, -0.08), fontsize=17)
    out = R / "figures" / data.name; out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "request_types.png", dpi=200); plt.close(fig)
    print(out / "request_types.png")
    print(f"stalled polls left out: {stalled.sum()} of {len(stalled)} ({100 * stalled.mean():.3f} %) | "
          f"bridge host: {bridge_host}")
    for name, g in groups:
        print(name.replace("\n", " "), {c: round(float(g[c].mean()), 2) for c in parts},
              "total", round(float(g[parts].mean().sum()), 2))


if __name__ == "__main__":
    main()
