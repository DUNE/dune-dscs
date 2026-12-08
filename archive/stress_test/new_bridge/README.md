# Emulator-increasing test with the new dune_dscs bridge

This is a repeat of the old bridge-only stress test (`diagnostics/run_bridge_test.sh` on the
`mainz-stress-test` branch). It uses the current code in `src/dune_dscs`:

- **Emulators:** `python -m dune_dscs.emulator wib --vary`, 100 per Weber host on ports
  5555–5654. Device i is on host `i % 10`, port `5555 + i // 10`, the same layout as before.
- **Bridge:** `dune_dscs.bridge.Bridge`, unchanged. It uses the WIB device from
  `examples/bridge-varying.yaml`: 14 variables, period 5 s, timeout 10 s, concurrency 32.
  The test bridge serves OPC UA on **port 4841** (`opc.tcp://127.0.0.1:4841/dune/`), not on the
  usual 4840, so it does not clash with another bridge on the same host. See
  [OPC UA port](#opc-ua-port).

The scripts live in `archive/stress_test/new_bridge/` and are run from `~/dune-dscs/archive/stress_test`.
Their output goes to `archive/stress_test/results/`, `figures/` and `.runtime/`, which git
ignores. Old-bridge results stay in `~/dune-dscs/stress_test/results/`, outside git.

These scripts need the branch with `src/dune_dscs` checked out (`mainz-test-stand/develop`).
Don't switch branches while emulators or the bridge are running.

## Files

| File | Purpose |
|---|---|
| `setup_env.sh` | `source` it: activates `dscs-env`, goes to `archive/stress_test`, adds short commands |
| `hosts.txt` | Emulator hosts and addresses, in device order |
| `emulator_fleet.py` | Start, stop or check the emulators on the host it runs on |
| `fleet.sh` | Runs `emulator_fleet.py` on every host over ssh (optional) |
| `check_fleet.py` | Checks from the bridge host that all 1000 emulators answer |
| `bridge_diagnostic.py` | Runs the bridge for one N and writes `bridge_N<N>.csv` |
| `run_bridge_test.sh` | Runs the series N = 10, 110, … 1000 |
| `plot_new_bridge_results.py` | Report of a scan vs N (adapted from the old `plotting/plot_bridge_results.py` on `mainz-stress-test`), section 4 |
| `make_figures.py` | All other figures and slides, by figure id (section 8) |
| `plotting/` | The figure code used by `make_figures.py`, one module per topic (section 8) |
| `gc_idle_test.py`, `cpu_idle_benchmark.py` | Small offline tests (section 7) |

## Short commands (setup_env.sh)

Instead of typing `~/DSCS/dscs-env/bin/python new_bridge/...` every time, run this once in each
new terminal or ssh session:

```bash
source ~/dune-dscs/archive/stress_test/new_bridge/setup_env.sh
```

It leaves any active venv (for example `opcua-env`), activates `~/DSCS/dscs-env`, goes to
`archive/stress_test`, warns if the branch is wrong or `dune_dscs` does not import, and defines:

| Command | Same as |
|---|---|
| `fleet_start`, `fleet_stop`, `fleet_status` | `python new_bridge/emulator_fleet.py start\|stop\|status` (this host) |
| `check_fleet --verbose` | `python new_bridge/check_fleet.py --verbose` |
| `bridge_diag --devices N ...` | `python new_bridge/bridge_diagnostic.py --devices N ...` |
| `run_full` | `new_bridge/run_bridge_test.sh` (env vars such as `RESULTS_DIR=...` still work) |
| `plot_results ...` | `~/DSCS/opcua-env/bin/python new_bridge/plot_new_bridge_results.py ...` |
| `make_figures ...` | `~/DSCS/opcua-env/bin/python new_bridge/make_figures.py ...` |
| `stress_port [PORT]` | Show the OPC UA port and whether it is free; with `PORT`, change it |

After sourcing, plain `python` is the `dscs-env` one. The script also prints the OPC UA
endpoint and warns if its port is already in use on this host.

## OPC UA port

The bridge in this test serves OPC UA on `opc.tcp://127.0.0.1:4841/dune/` by default. Port 4840
is left for other bridges: if a colleague's bridge already uses a port on the same host, the
test stops with `OSError: [Errno 98] ... address already in use`.

Check that a port is free, on the bridge host:

```bash
ss -ltn | grep -c ':4841 '      # 0 = free
```

To use another port, for example 4842, use one of these:

```bash
stress_port 4842                                   # after sourcing setup_env.sh; for this shell
STRESS_PORT=4842 source ~/dune-dscs/archive/stress_test/new_bridge/setup_env.sh   # when sourcing
export STRESS_ENDPOINT=opc.tcp://127.0.0.1:4842/dune/   # without setup_env.sh
bridge_diag --endpoint opc.tcp://127.0.0.1:4842/dune/ ...   # for one run only
```

`bridge_diagnostic.py` and `run_bridge_test.sh` both read `STRESS_ENDPOINT`, also under
`nohup`, because it is exported. The endpoint used is saved in `bridge_N<N>_settings.json`.

## Full run: commands in order

This is a summary of sections 0–5 with the short commands from `setup_env.sh`. See those
sections for the details and for what to do when a check fails.

```bash
# --- 0. Once: create the environment (skip if ~/DSCS/dscs-env exists) ---
python3 -m venv ~/DSCS/dscs-env
~/DSCS/dscs-env/bin/pip install -e ~/dune-dscs

# --- 1. On EACH host in hosts.txt (Weber02 03 06 07 09 10 11 12 13 14) ---
ssh etapweberXX
source ~/dune-dscs/archive/stress_test/new_bridge/setup_env.sh   # env, folder, branch check
pkill -u "$USER" -f 'emulators/zmq_emulator.py'         # stop the old emulators
ss -ltn | grep -cE ':(55[5-9][0-9]|56[0-5][0-9]) '      # must print 0
fleet_start
fleet_status                                            # 100/100 running
exit

# --- 2. On the bridge host: checks (all must pass) ---
source ~/dune-dscs/archive/stress_test/new_bridge/setup_env.sh
# setup_env.sh prints "OPC UA endpoint: ...:4841 (port 4841 is free)".
# If it warns that the port is in use, pick another one:  stress_port 4842
check_fleet --verbose                                   # 1000/1000 ... (exit 0)
bridge_diag --devices 10 --warmup 15 --windows 3 --require-all \
    --output-dir results/new_bridge_smoke_N10
bridge_diag --devices 1000 --warmup 30 --windows 3 --require-all \
    --output-dir results/new_bridge_smoke_N1000

# --- 3. Full series N = 10, 110, ... 1000, 300 windows each (about 4 h 45 min), inside screen ---
screen -S stress                                        # new screen session on the bridge host
source ~/dune-dscs/archive/stress_test/new_bridge/setup_env.sh   # must print "port 4841 is free"
check_fleet                                             # must end with 1000/1000
run_full 2>&1 | tee results/run_full.log
# Detach: Ctrl-A then D. Reattach on the same host: screen -r stress (see section 3)
# For a repeat, use a new folder: RESULTS_DIR=results/new_bridge_scaling_run2 run_full ...

# --- 4. Plot (plot_results uses ~/DSCS/opcua-env by itself) ---
plot_results --data-dir results/new_bridge_scaling \
    --compare-dir ~/dune-dscs/stress_test/results/bridge_cpu_both
# Report: figures/new_bridge_scaling/bridge_results.pdf

# --- 5. Stop the emulators: on each host ---
source ~/dune-dscs/archive/stress_test/new_bridge/setup_env.sh
fleet_stop
```

With password-less ssh to all hosts, `new_bridge/fleet.sh start|status|stop` replaces the
`fleet_start`, `fleet_status` and `fleet_stop` lines of steps 1 and 5. You still have to stop the
old emulators on each host.

## 0. One-time setup

Your home folder is shared by all hosts, so you only need to do this once, on any host.

```bash
# Environment for the emulators and the bridge (the old opcua-env has no pysnmp).
python3 -m venv ~/DSCS/dscs-env
~/DSCS/dscs-env/bin/pip install -e ~/dune-dscs
~/DSCS/dscs-env/bin/python -c "import dune_dscs.bridge, dune_dscs.emulator.wib; print('ok')"
```

Plots use the old environment `~/DSCS/opcua-env`, which has pandas and matplotlib.

## 1. Start the emulators by hand on each host

Repeat these steps on **every** host in `hosts.txt`: Weber02, 03, 06, 07, 09, 10, 11, 12, 13, 14.

```bash
ssh etapweberXX            # or log in at the machine
cd ~/dune-dscs/archive/stress_test
git -C ~/dune-dscs branch --show-current     # must be mainz-test-stand/develop
```

**a) Stop the old emulators** if they are still running. The old `zmq_emulator.py` uses
the same ports 5555–5654.

```bash
pgrep -u "$USER" -fc 'emulators/zmq_emulator.py'     # how many old emulators are running
pkill -u "$USER" -f 'emulators/zmq_emulator.py'      # stop them
ss -ltn | grep -cE ':(55[5-9][0-9]|56[0-5][0-9]) '   # must print 0: ports are free
```

If the last command does not print 0, someone else's process is using the ports. Find it
with `ss -ltnp | grep 5555`.

**b) Start the 100 new WIB emulators.**

```bash
~/DSCS/dscs-env/bin/python new_bridge/emulator_fleet.py start
```

The output should be `etapweberXX: 100 WIB emulators running on ports 5555-5654.`
The emulators keep running after you log out. Each one writes a log to
`archive/stress_test/.runtime/dscs_emulator_logs/<host>/wib_<port>.log`.

**c) Check on that host.**

```bash
~/DSCS/dscs-env/bin/python new_bridge/emulator_fleet.py status   # 100/100 recorded emulators running
ss -ltn | grep -cE ':(55[5-9][0-9]|56[0-5][0-9]) '                # 100
```

To stop them later, run this on each host:

```bash
~/DSCS/dscs-env/bin/python new_bridge/emulator_fleet.py stop
```

Alternative: if password-less ssh to every address in `hosts.txt` works, `new_bridge/fleet.sh
start|status|stop` does step b, c or the stop on all hosts at once. It does not do step a.

## 2. Verification procedure (run on the bridge host)

Run every step from `~/dune-dscs/archive/stress_test` on the host that will run the bridge.
Don't start the full test until all steps pass.

**Step 1. All emulators answer with the new protocol.**

```bash
~/DSCS/dscs-env/bin/python new_bridge/check_fleet.py --verbose
```

Expected: `OK` for all 10 hosts, then `1000/1000 emulators answer as new WIB emulators.` (exit 0).

| Result for a host | Meaning | Fix |
|---|---|---|
| `other/old 100` | The old `zmq_emulator.py` is still running there | Step 1a, then 1b on that host |
| `no-answer 100` | Nothing is running, or a firewall blocks it | Step 1b on that host; check `emulator_fleet.py status` |
| `no-answer` for some ports | Some emulators died | Look at their logs; run `stop` then `start` on that host |

**Step 2. Short bridge test with one device per host.**

```bash
~/DSCS/dscs-env/bin/python new_bridge/bridge_diagnostic.py --devices 10 \
    --warmup 15 --windows 3 --require-all --output-dir results/new_bridge_smoke_N10
```

Expected: no `WARNING` line. Every `Window` line shows `ok 10 fail 0.0%` and a request
median of a few ms.

**Step 3. Short bridge test with the full fleet.**

```bash
~/DSCS/dscs-env/bin/python new_bridge/bridge_diagnostic.py --devices 1000 \
    --warmup 30 --windows 3 --require-all --output-dir results/new_bridge_smoke_N1000
```

Expected: about `polls 1000 ok 1000 fail 0.0%` per window. Step 3 shows that every
emulator is reachable through the bridge, not only through `check_fleet.py`.
A run aborted with `not all emulators answered during warm-up` names the missing
endpoints; go back to step 1 for those hosts.

**Step 4. Check the output files of a smoke run.**

```bash
ls results/new_bridge_smoke_N10
# bridge_N10.csv  bridge_N10.yaml  bridge_N10_settings.json  bridge_metrics_N10.json
cut -d, -f2,10-15 results/new_bridge_smoke_N10/bridge_N10.csv     # window, polls ... failure_percent
```

`bridge_N10_settings.json` records the period, timeout, concurrency, git commit and the
list `devices_without_success_in_warmup`, which should be empty.

Smoke-test folders are separate experiments. Delete them, or leave them out of the plots.

## 3. Run the full test

Each N runs a 30 s warm-up and then **300 windows** of 5 s, so every device is polled 300 times.
This matches the old test's 300 cycles (300 polls per device, 300 CSV rows per N). It takes
25 min per N, about **4 h 45 min** for the 11 values of N. The old test was shorter in time
because its cycle was shorter than 5 s. For a quick series use, for example, `WINDOWS=60 run_full`
(5 min per N, about 1 h).
Run it inside `screen`, so it keeps running when you log out or the ssh connection drops.
On the bridge host:

```bash
screen -S stress
```

Inside the screen session:

```bash
source ~/dune-dscs/archive/stress_test/new_bridge/setup_env.sh   # must print "port 4841 is free"
check_fleet                                                      # must end with 1000/1000
run_full 2>&1 | tee results/run_full.log
```

| Action | Command |
|---|---|
| Detach, the test keeps running | `Ctrl-A`, then `D` |
| Log out | `exit` (after detaching) |
| Reattach later | `ssh` to the **same host**, then `screen -r stress` |
| List sessions | `screen -ls` |
| Follow progress without attaching | `tail -f ~/dune-dscs/archive/stress_test/results/run_full.log` |
| Stop the test | Reattach, then `Ctrl-C` |

When it has finished, plot in the same session (section 4), then close it with `exit`.
Without `setup_env.sh`, the run command is `new_bridge/run_bridge_test.sh`.

Another bridge on the same host shares its CPU and network and affects the results. Check
before you start, for example with `ps -ef | grep '[d]une_dscs.bridge'`.

Runner options are set through environment variables: `DEVICE_COUNTS`, `WINDOWS`, `WARMUP`,
`PERIOD`, `TIMEOUT`, `CONCURRENCY`, `RESULTS_DIR` (default `results/new_bridge_scaling`).
The runner refuses to overwrite existing results. Each N runs with `--require-all`, so a
missing emulator stops the series instead of producing bad data. The terminal output of
each N is also saved in `bridge_N<N>.log`.

A single N can run until you press Ctrl-C (endurance):
`~/DSCS/dscs-env/bin/python new_bridge/bridge_diagnostic.py --devices 1000 --windows 0`.

## 4. Plot

```bash
~/DSCS/opcua-env/bin/python new_bridge/plot_new_bridge_results.py \
    --data-dir results/new_bridge_scaling --compare-dir ~/dune-dscs/stress_test/results/bridge_cpu_both
```

The report goes to `figures/new_bridge_scaling/`: `bridge_results.pdf`, PNGs and summary CSVs.
`--extra-diagnostic-pictures` adds a time series for each N.

## 5. Stop the emulators

Run `emulator_fleet.py stop` on each host, as in step 1, or `new_bridge/fleet.sh stop`.

## 6. Extra options of bridge_diagnostic.py

These options were added for the follow-up studies (section 7). `bridge.py` itself is never
changed: the options wrap or replace parts of it from outside, only inside the test.

| Option | What it does | Extra output |
|---|---|---|
| `--no-bridge-metrics` | Bridge without its own `--metrics` (normal use, "mode 1") | no `bridge_metrics_N<N>.json` |
| `--metrics-interval S` | Period of the bridge's metrics snapshot. `5` = snapshot on ("mode 2"), `1e9` = snapshot off ("mode 3") | |
| `--log-gc` | Times every garbage collection | `gc_*` columns, `gc_N<N>.csv` (each full collection) |
| `--gc-freeze` | Calls `gc.freeze()` after start-up, so full collections skip the start-up objects | |
| `--gc-probe 0,6,24` | Forces and times two full collections at these windows (0 = right after start-up) | `gc_probe_N<N>.csv` |
| `--log-polls` | Writes every poll | `polls_N<N>.csv`, see below |
| `--stagger` | Device i starts after i/N of a period, instead of all devices at once | |
| `--fixed-schedule` | Polls at planned start + k × period, instead of 5 s after the actual start (no drift) | |

`polls_N<N>.csv` has one row per poll: `device`, `cycle` (the device's k-th poll), `start_unix_s`,
`start_phase_s` (start time within the period), `lateness_ms`, `queue_ms` (waiting for one of the
32 read slots), `query_ms` (device read), `publish_ms`, `total_ms`, `error`, and the round trip
of each of the four WIB requests: `req_sensors_ms`, `req_femb_ms`, `req_timing_ms`,
`req_version_ms` (runs from 1 Dec 2026 on). A 10 h run at N = 1000 gives about 760 MB.

With `--fixed-schedule`, a poll may start less than 5 s after the previous one (it makes up for
a late start). The bridge's `lateness_*` columns then no longer measure drift; use
`start_unix_s` in `polls_N<N>.csv` instead.

## 7. Follow-up experiments

All at N = 1000 unless noted, on the bridge host, inside `screen`, from
`~/dune-dscs/archive/stress_test` (prefix: `~/DSCS/dscs-env/bin/python -u new_bridge/bridge_diagnostic.py
--devices 1000 --warmup 30 --require-all`). Results go to `results/<folder>`.

| Experiment | Options | Folder | Figures (`make_figures.py`, section 8) |
|---|---|---|---|
| Metrics modes and `gc.freeze()` vs N, 60 windows per N (loop over N as in `run_bridge_test.sh`) | `--windows 60 --log-gc` + `--no-bridge-metrics` / `--metrics-interval 1e9` / `--metrics-interval 1e9 --gc-freeze` | `new_bridge_normal_scan`, `new_bridge_nometrics_scan`, `new_bridge_gcfreeze_scan` | `1`, `3`, `5`, `ram`, `cpu` |
| Three metrics modes, 25 min each | `--windows 300 --log-gc` + `--no-bridge-metrics` / `--metrics-interval 5` / `--metrics-interval 1e9` | `new_bridge_modes_25min/mode{1,2,3}` | `1` |
| GC cost over time | `--windows 120 --metrics-interval 1e9 --log-gc --gc-probe 0,6,24,60,120` (N = 1000 and 510) | `new_bridge_gc_probe` | table: `column -s, -t results/new_bridge_gc_probe/gc_probe_N1000.csv` |
| Start burst, 2.5 h and 10 h | `--windows 1800` (or `7200`) `--metrics-interval 1e9 --gc-freeze --log-gc --log-polls` | `new_bridge_bunching_long`, `new_bridge_bunching_10h` | `bunching-long`, `bunching-slide`, `schematic`, `7`, `8`, `requests`, `10` |
| Staggered start, 1 h | as above, `--windows 720 --stagger` | `new_bridge_stagger_1h` | `10`, `10f` |
| Staggered start + fixed timetable, 1 h | as above, `--windows 720 --stagger --fixed-schedule` | `new_bridge_fixed_stagger_1h` | `10`, `10f` |

Offline tests (no emulators, no OPC UA port 4841):

```bash
# Full-GC cost in a bridge that never polls (port 48555); --n = device counts to build
~/DSCS/dscs-env/bin/python new_bridge/gc_idle_test.py --config-dir results/new_bridge_gc_probe --n 1000 510
# Same work done in one go vs in small pieces with pauses (CPU power saving)
python3 new_bridge/cpu_idle_benchmark.py --cpu 2 --pieces 2000 --pause-ms 5
```

## 8. Figures and slides (make_figures.py)

`plot_new_bridge_results.py` (section 4) makes the full report of one scan. Every other figure
comes from one command, `make_figures.py`, with the plotting environment, from
`~/dune-dscs/archive/stress_test` (after `source new_bridge/setup_env.sh` just type `make_figures`):

```bash
P=~/DSCS/opcua-env/bin/python
$P new_bridge/make_figures.py --list            # every figure: id, output file, what it shows, default run
$P new_bridge/make_figures.py 10f 8             # one or more figures, by id
$P new_bridge/make_figures.py stagger           # all figures of a topic
$P new_bridge/make_figures.py all               # everything (about 1 min)
# figures of one run: --data picks another run (folder name in results/ or a path)
$P new_bridge/make_figures.py bunching-slide 7 --data new_bridge_bunching_10h
$P new_bridge/make_figures.py poll-profile --data new_bridge_stagger_1h --device 1 500 1000
```

Each figure prints the file it wrote and a few key numbers. Re-running overwrites the file.

| Topic | Id | Output | Shows |
|---|---|---|---|
| `overview` → `figures/overview/` | `bridge` | `bridge_scheme.png` | Scheme: how the bridge works (devices → polling → OPC UA → Ignition, write path back) |
| | `bridge-read` | `bridge_read_scheme.png` | Scheme: how devices are read (one task per device, wait for one of 32 read slots, read, write to OPC UA, sleep) |
| `scaling` → `figures/new_bridge_scaling/` | `cpu` | `cpu_normalised_vs_N.png` | CPU per device read and per variable vs N, old vs new bridge |
| | `ram` | `slides/ram_old_vs_new_metrics_off.png` | RAM vs N, old vs new (metrics on/off), RAM per device |
| | `publish-per-write` | `publish_per_write_vs_N.png` | OPC UA publish time per write vs N, old vs new |
| | `publish-total` | `publish_total_vs_N.png` | Total publish time per window vs N, with model |
| | `writes` | `writes_per_device.png` | Scheme: the 18 OPC UA writes per device and poll |
| | `lateness-vs-n` | `lateness_and_loop_lag_vs_N.png` | Lateness and loop lag vs N (`--data`, default `new_bridge_scaling`) |
| | `requests` | `request_types.png` | Device read split into the four WIB requests (`--data`, default 10 h run) |
| `lateness` → `figures/lateness_investigation/` | `0` | `0_metrics_scheme_simple.png` | Scheme: bridge snapshot vs our diagnostic, the three modes |
| | `1` | `1_metrics_evidence.png` | Loop lag in modes 1/2/3: vs N, and N = 1000 over 25 min |
| | `2` | `2a_symptoms.png`, `2_gc_timeline.png` | The ~1/min stalls, then the same with every full GC marked |
| | `3` | `3_gc_cost_and_freeze.png` | Full-GC pause vs N and lateness, without/with `gc.freeze()` |
| | `4` | `4_gc_explained.png` | Text slide: garbage collection and the fix |
| `bunching` | `5` | `lateness_investigation/5_bunching_evidence_simple.png` | Start burst at N = 1000: queue model, vs N, per cycle |
| | `bunching-long` | `bunching_over_time_N<N>.png` + `.csv` | Diagnostic of a long run: width, queue, peak load, heat map |
| | `bunching-slide` | `1_wait.png`, `2_spread.png`, `bunching_slide.png` | Slides of a long run (DUNE style): queue empties, burst widens |
| | `schematic` | `schematic_queue.png`, `schematic_clock.png` | Why a queue forms (simulation); the 5 s period as a clock |
| | `poll-profile` | `lateness_heatmap_N<N>.png`, … | Any `--log-polls` run: lateness per device and cycle, start times |
| `stagger` | `6` | `lateness_investigation/6_stagger_scheme.png` | Scheme: bunched vs staggered start |
| | `6c` | `lateness_investigation/6c_cpu_idle_benchmark.png` | CPU benchmark: same work at 4.4 GHz vs 1.06 GHz (powersave) |
| | `10` | `three_cases/10a`–`10e` | Bunched vs staggered vs staggered + fixed timetable, first hour (`--minutes`) |
| | `10f` | `three_cases/10f_cpu.png` | Why the CPU differs between the three cases (clock speed) |
| `drift` | `7` | `7a`–`7d` | Start-time drift: delay, wrap, groups leaving the crowd, missed polls (`--data`, default 10 h run) |
| | `8` | `8_wrap_and_lost.png` | Main slide: start time wraps around, 0.02 % of polls lost |

Figures with a `--data` default show one run and write to `figures/<run folder>/`; the others
always read the same fixed runs (named in `--list`) and write to the folder shown.

To change a figure, edit its function in `plotting/<topic>.py` (`overview`, `scaling`, `lateness`,
`bunching`, `stagger`, `drift`; the function name is in `make_figures.py`). Shared colours,
plot styles and data loading are in `plotting/common.py`. To add a figure, write a function
`name(data)` that returns the saved path(s), wrap it in `@style(...)`, and add one line to the
`FIGURES` table in `make_figures.py`.

## 9. Main findings so far

- **Metrics snapshot:** with `--metrics` on, each 5 s snapshot sorts the timing buffers of every
  device inside the event loop. This freezes the bridge for ~0.1 ms per device; at N = 1000 the
  loop lag grows to ~80 ms. Without the snapshot it stays at ~5 ms.
- **Garbage collection:** a full collection walks ~3 M objects at N = 1000 and blocks the bridge
  for ~650 ms, about once a minute. `gc.freeze()` after start-up cuts this to ~15 ms.
- **Start burst:** all devices start at the same moment, so they queue for the 32 read slots
  (~650 ms until all are read at N = 1000). The burst spreads by itself: the queue is gone after
  ~19 min, but the starts never become even. `--stagger` removes the queue from the first cycle.
- **Start-time drift:** each poll starts ~1 ms late and never early (asyncio rounds sleeps up to
  whole ms, plus wake-up time and other work in the loop), and the bridge counts the next 5 s from
  the actual start. The delay accumulates: start times drift through the 5 s period ("wrap") and
  ~0.02 % of the expected polls are lost. `--fixed-schedule` removes the drift.
- **CPU with a staggered start:** higher CPU % for the same work. The hosts use the `powersave`
  governor; spread-out work runs at a lower clock (`cpu_idle_benchmark.py`).
- **Device read:** ~10 ms = four ZMQ round trips of ~2 ms (~1.2 ms of each is the network) plus
  ~2 ms bridge overhead. Rare 0.2–1.4 s stalls (0.06 % of polls) come from the emulator hosts
  (jobs at the start of a minute; ~220 ms delays every 5 min), not from the bridge.

## What changed compared with the old diagnostic

The new bridge has **no polling cycle**. Each device has its own asyncio task, which polls
every `period` seconds, and at most `concurrency` devices are read at the same time.
One CSV row is therefore a fixed **time window** (default: one period). In each window
every device is normally polled once.

| Old column | New column | Note |
|---|---|---|
| `cycle`, `cycle_s` | `window`, `window_s` | `window_s` stays about the same as N grows. Overload shows in the columns below. |
| `attempts` | `polls` | One poll = complete read of one device (4 ZMQ requests) |
| `timeouts`, `send_errors`, `other_errors` | `timeouts`, `comm_errors`, `decode_errors` | Same categories the bridge uses for its OPC UA status codes |
| `mean_request_ms`, `request_*_ms` | same names | One ZMQ round trip, successful only: the same definition as before |
| `parse_total_ms` | — | Parsing happens inside the device read (`query_*_ms`) |
| `update_total_ms` | `publish_total_ms` | Also writes status nodes |
| `cpu_percent` | `cpu_percent` | Share of one core, idle time included: old over the cycle including the 1 s sleep, new over the window |
| `active_s`, `cpu_active_percent` | — | The new bridge has no global sleep, so there is no "active part" to measure. Use `queue_*`, `lateness_*`, `overruns`, `loop_lag_*` |
| `ram_mb` | `ram_mb` | MB (10^6 bytes), as before |
| — | `query_*`, `queue_*`, `lateness_*`, `overruns`, `devices_stale`, `max_value_age_s`, `loop_lag_*`, `threads`, `file_descriptors` | New overload indicators |

Each N also writes `bridge_N<N>.yaml` (the exact config), `bridge_N<N>_settings.json`
(settings, versions, git commit), `bridge_N<N>.log`, and the bridge's own
`bridge_metrics_N<N>.json` (lifetime totals from `dune_dscs.metrics`).

### Comparing with the old bridge: disclaimer

Compare with `bridge_cpu_both`, the old N series **with** the 1 s sleep. Do not use
`bridge_no_sleep`: there the old bridge polled without pause (about 540 device reads/s for
every N), which is a different test.

The two bridges carry **different workloads**, so compare trends with N, not absolute values:

| Per device | Old bridge | New bridge |
|---|---|---|
| Measurement variables | 3 (1 temperature, 2 voltages) | 14 |
| ZMQ requests per read | 1 (`GetSensors`) | 4 (sensors, femb, timing, version) |
| OPC UA writes per read | 3 | 18 (14 values + 4 status nodes) |
| OPC UA nodes | about 3 | 20 |
| Time between reads | one cycle: 1.0 s (N=10) to 3.9 s (N=1000) | 5 s for every N |
| At N=1000 | 255 requests/s, 766 OPC UA writes/s | 800 requests/s, 3600 OPC UA writes/s |

With `--compare-dir`, the plot script adds a workload table as the first page of
`bridge_results.pdf` (also `comparison_workload.png` and `.csv`), computed from both data
sets, and prints this disclaimer under every plot that shows old data.
