#!/usr/bin/env python3
"""Does the same work cost more CPU time when it is done in small pieces with pauses in between?

    python3 new_bridge/cpu_idle_benchmark.py [--cpu 2] [--pieces 2000] [--pause-ms 5]

No root, no emulators. Pins itself to one core and does a fixed piece of Python work (~0.06 ms at full clock) many times:
  bunched : all pieces back to back                     (like the bunched start: one busy burst)
  spread  : one piece, then a pause, then the next one  (like the staggered start: a little work every 5 ms)
Reports CPU time per piece and the clock of that core (scaling_cur_freq) during each pattern.
If "spread" needs clearly more CPU time per piece at a lower clock, the CPU's power saving (clock and sleep
states between the pieces) explains why the staggered bridge run used more CPU for the same work.
"""
import argparse
import os
import statistics
import threading
import time


def piece():
    """Fixed work: dict/str/float operations similar in kind to building and writing OPC UA values."""
    d = {}
    for i in range(300):
        d[f"v{i}"] = (i * 1.000001) ** 0.5
    return sum(d.values())


def sample_freq(cpu, out, stop):
    path = f"/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_cur_freq"
    while not stop.is_set():
        try:
            out.append(int(open(path).read()) / 1e6)  # GHz
        except OSError:
            return
        time.sleep(0.05)


def run(pattern, pieces, pause_s, cpu):
    freqs, stop = [], threading.Event()
    sampler = threading.Thread(target=sample_freq, args=(cpu, freqs, stop), daemon=True)
    sampler.start()
    costs = []
    for _ in range(pieces):
        start = time.thread_time()
        piece()
        costs.append(time.thread_time() - start)
        if pattern == "spread":
            time.sleep(pause_s)
    stop.set(); sampler.join()
    return statistics.median(costs) * 1e6, statistics.mean(costs) * 1e6, (statistics.median(freqs) if freqs else float("nan"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cpu", type=int, default=2, help="core to pin to (default 2)")
    ap.add_argument("--pieces", type=int, default=2000)
    ap.add_argument("--pause-ms", type=float, default=5.0)
    ap.add_argument("--rounds", type=int, default=3)
    args = ap.parse_args()
    os.sched_setaffinity(0, {args.cpu})
    gov = open(f"/sys/devices/system/cpu/cpu{args.cpu}/cpufreq/scaling_governor").read().strip()
    print(f"host {os.uname().nodename}, core {args.cpu}, governor {gov}, {args.pieces} pieces, pause {args.pause_ms} ms")
    for r in range(args.rounds):
        for pattern in ("bunched", "spread"):
            med, mean, ghz = run(pattern, args.pieces, args.pause_ms / 1000, args.cpu)
            print(f"  round {r + 1} {pattern:8s}: CPU time per piece median {med:6.0f} us, mean {mean:6.0f} us, clock {ghz:.2f} GHz")


if __name__ == "__main__":
    main()
