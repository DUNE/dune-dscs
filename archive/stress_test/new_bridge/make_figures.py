#!/usr/bin/env python3
"""Make the figures and slides of the new-bridge stress test (everything except the main scan report,
which plot_new_bridge_results.py makes).

Run from archive/stress_test with the plotting environment:
    ~/DSCS/opcua-env/bin/python new_bridge/make_figures.py --list           # what exists, defaults
    ~/DSCS/opcua-env/bin/python new_bridge/make_figures.py 10 8             # by figure id
    ~/DSCS/opcua-env/bin/python new_bridge/make_figures.py stagger          # a whole topic
    ~/DSCS/opcua-env/bin/python new_bridge/make_figures.py all
    ~/DSCS/opcua-env/bin/python new_bridge/make_figures.py bunching-slide --data new_bridge_bunching_10h

Figures that show one run take --data (a folder in results/; default in --list) and write to
figures/<that folder>/. The code is in plotting/, one module per topic.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plotting import bunching, drift, lateness, overview, scaling, stagger  # noqa: E402
from plotting.common import data_dir  # noqa: E402

# id: (topic, function, default run folder or None, output)
FIGURES = {
    # how the bridge works -> figures/overview/
    "bridge":            ("overview", overview.scheme, None, "bridge_scheme.png"),
    "bridge-read":       ("overview", overview.read_scheme, None, "bridge_read_scheme.png"),
    # scaling series and old vs new bridge -> figures/new_bridge_scaling/
    "cpu":               ("scaling", scaling.cpu, None, "cpu_normalised_vs_N.png"),
    "ram":               ("scaling", scaling.ram, None, "slides/ram_old_vs_new_metrics_off.png"),
    "publish-per-write": ("scaling", scaling.publish_per_write, None, "publish_per_write_vs_N.png"),
    "publish-total":     ("scaling", scaling.publish_total, None, "publish_total_vs_N.png"),
    "writes":            ("scaling", scaling.writes_per_device, None, "writes_per_device.png"),
    "lateness-vs-n":     ("scaling", scaling.lateness_vs_n, "new_bridge_scaling", "lateness_and_loop_lag_vs_N.png"),
    "requests":          ("scaling", scaling.request_types, "new_bridge_bunching_10h", "request_types.png"),
    # lateness study: metrics snapshot and garbage collection -> figures/lateness_investigation/
    "0":                 ("lateness", lateness.scheme, None, "0_metrics_scheme_simple.png"),
    "1":                 ("lateness", lateness.metrics_evidence, None, "1_metrics_evidence.png"),
    "2":                 ("lateness", lateness.gc_timeline, None, "2a_symptoms.png, 2_gc_timeline.png"),
    "3":                 ("lateness", lateness.gc_cost, None, "3_gc_cost_and_freeze.png"),
    "4":                 ("lateness", lateness.gc_explained, None, "4_gc_explained.png"),
    # start burst (bunching)
    "5":                 ("bunching", bunching.evidence, None, "5_bunching_evidence_simple.png (lateness_investigation)"),
    "5s":                ("bunching", bunching.evidence_simple, None, "5s_bunching_simple_a.png (with arrivals), _b.png (starts only) (lateness_investigation)"),
    "bunching-long":     ("bunching", bunching.long_run, "new_bridge_bunching_long", "bunching_over_time_N<N>.png + .csv"),
    "bunching-slide":    ("bunching", bunching.slide, "new_bridge_bunching_long", "1_wait.png, 2_spread.png, bunching_slide.png"),
    "schematic":         ("bunching", bunching.schematic, "new_bridge_bunching_long", "schematic_queue.png, schematic_clock.png"),
    "poll-profile":      ("bunching", bunching.poll_profile, "new_bridge_gcfreeze_N1000", "lateness_heatmap, lateness_devices, start_phase (+ pdf)"),
    # staggered start, fixed timetable, CPU clock
    "6":                 ("stagger", stagger.scheme, None, "6_stagger_scheme.png (lateness_investigation)"),
    "6c":                ("stagger", stagger.cpu_benchmark, None, "6c_cpu_idle_benchmark.png (lateness_investigation)"),
    "10":                ("stagger", stagger.three_cases, None, "10a-10e (three_cases)"),
    "10f":               ("stagger", stagger.three_cases_cpu, None, "10f_cpu.png (three_cases)"),
    # start-time drift and lost polls
    "7":                 ("drift", drift.drift, "new_bridge_bunching_10h", "7a-7d"),
    "8":                 ("drift", drift.wrap_and_lost, "new_bridge_bunching_10h", "8_wrap_and_lost.png"),
}
TOPICS = sorted({t for t, *_ in FIGURES.values()})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("figures", nargs="*", help="figure ids, topics (" + ", ".join(TOPICS) + ") or 'all'")
    ap.add_argument("--list", action="store_true", help="list the figures and exit")
    ap.add_argument("--data", help="run folder for the figures that show one run (results/<folder> or a path)")
    ap.add_argument("--minutes", type=float, default=60, help="figures 10, 10f: length compared (default 60)")
    ap.add_argument("--device", type=int, nargs="+", help="poll-profile: devices to show (1-based)")
    args = ap.parse_args()

    if args.list or not args.figures:
        for topic in TOPICS:
            print(f"\n{topic}")
            for key, (t, fn, default, out) in FIGURES.items():
                if t == topic:
                    run = f"  [--data, default {default}]" if default else ""
                    print(f"  {key:18s} {out}{run}")
                    print(f"  {'':18s} {fn.__doc__.split(chr(10))[0]}")
        return

    wanted = []
    for name in args.figures:
        if name == "all":
            wanted += list(FIGURES)
        elif name in TOPICS:
            wanted += [k for k, v in FIGURES.items() if v[0] == name]
        elif name in FIGURES:
            wanted.append(name)
        else:
            ap.error(f"unknown figure or topic: {name} (see --list)")
    for key in dict.fromkeys(wanted):
        topic, fn, default, _ = FIGURES[key]
        print(f"--- {key}")
        kwargs = {}
        if key in ("10", "10f"):
            kwargs["minutes"] = args.minutes
        if key == "poll-profile" and args.device:
            kwargs["devices"] = args.device
        data = data_dir(args.data or default) if default else None
        fn(data, **kwargs)


if __name__ == "__main__":
    main()
