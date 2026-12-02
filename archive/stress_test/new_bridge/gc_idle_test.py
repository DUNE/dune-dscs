#!/usr/bin/env python3
"""Idle GC test: cost of a full garbage collection in a started bridge that never polls a device.

    ~/DSCS/dscs-env/bin/python new_bridge/gc_idle_test.py [--config-dir results/new_bridge_gc_probe] [--n 1000 510]
    all N, as CSV (the red "Bridge idle (test)" curve of 3_gc_cost_and_freeze.png):
    ~/DSCS/dscs-env/bin/python new_bridge/gc_idle_test.py --config-dir results/new_bridge_nometrics_scan \
        --n 10 110 210 310 410 510 610 710 810 910 1000 --out results/lateness_offline/gc_cost_etapweber09.csv

For each N, in a fresh process: load the exact bridge configuration of a real run (bridge_N<N>.yaml),
move its OPC UA server to a free port, replace Bridge._poll with an idle wait (so no emulator is ever
contacted), start the bridge (server, all nodes, all device clients and tasks), then count the tracked
objects and time two full gc.collect() calls exactly as --gc-probe does at window 0.
Compare with results/new_bridge_gc_probe/gc_probe_N<N>.csv (window 0) and results/lateness_offline/gc_cost.csv.
Prints one line per N; no emulators, no root.
"""
import argparse
import asyncio
import gc
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def child(yaml_path, port):
    from dune_dscs import bridge as bridge_module
    text = Path(yaml_path).read_text()
    lines = [f"endpoint: opc.tcp://127.0.0.1:{port}/dune/" if l.startswith("endpoint:") else l for l in text.splitlines()]
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as tmp:
        tmp.write("\n".join(lines) + "\n")
    config = bridge_module.load_config(tmp.name)
    os.unlink(tmp.name)

    async def main():
        bridge = bridge_module.Bridge(config, None, 1e9)

        async def idle(device, limiter):  # never contact an emulator
            await asyncio.Event().wait()
        bridge._poll = idle
        started = time.perf_counter()
        await bridge.start()
        start_s = time.perf_counter() - started
        objects = gc.get_objects(); tracked = len(objects); del objects
        a = time.perf_counter(); collected = gc.collect(); first = (time.perf_counter() - a) * 1000
        a = time.perf_counter(); gc.collect(); second = (time.perf_counter() - a) * 1000
        await bridge.close()
        print(json.dumps({"N": len(config.devices), "tracked": tracked, "first_ms": round(first, 1),
                          "collected": collected, "second_ms": round(second, 1), "start_s": round(start_s, 1)}))
    asyncio.run(main())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config-dir", type=Path, default=Path("results/new_bridge_gc_probe"))
    ap.add_argument("--n", type=int, nargs="+", default=[1000, 510])
    ap.add_argument("--port", type=int, default=48555, help="OPC UA port for the test server (default 48555)")
    ap.add_argument("--out", type=Path, help="also write N,objects,gc_ms (second collection) to this CSV, "
                    "same format as results/lateness_offline/gc_cost.csv")
    ap.add_argument("--child", nargs=2, help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.child:
        return child(args.child[0], int(args.child[1]))
    folder = args.config_dir if args.config_dir.is_absolute() else ROOT / args.config_dir
    print(f"host {platform.node()}, python {platform.python_version()}, configs from {folder}")
    rows = []
    for n in args.n:
        out = subprocess.run([sys.executable, __file__, "--child", str(folder / f"bridge_N{n}.yaml"), str(args.port)],
                             capture_output=True, text=True)
        if out.returncode != 0:
            print(f"N={n}: failed\n{out.stderr[-2000:]}")
            continue
        r = json.loads(out.stdout.strip().splitlines()[-1])
        print(f"N={r['N']}: {r['tracked']} objects, full gc {r['first_ms']:.0f} ms (collected {r['collected']}), "
              f"again {r['second_ms']:.0f} ms  [bridge start {r['start_s']} s]", flush=True)
        rows.append(f"{r['N']},{r['tracked']},{r['second_ms']}")
    if args.out and rows:
        out = args.out if args.out.is_absolute() else ROOT / args.out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("N,objects,gc_ms\n" + "\n".join(rows) + "\n")
        print(f"written: {out}")


if __name__ == "__main__":
    main()
