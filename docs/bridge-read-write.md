# dune-dscs: emulators, OPC UA bridge and Ignition

This guide covers how to:

1. run device **emulators** (WIB, DAPHNE, PDU),
2. run the **bridge**, which reads the devices and publishes their values over OPC UA,
3. make WIB FEMB power **writable** from Ignition, and check that writes really reach the device,
4. **connect to Ignition**.

```
emulators (WIB / DAPHNE / PDU)  <--ZMQ / SNMP-->  bridge  <--OPC UA-->  Ignition
```

---

## Contents

- [Setup](#setup)
- [Emulators](#emulators)
  - [Starting an emulator](#starting-an-emulator)
  - [Emulator options](#emulator-options)
  - [Device characteristics](#device-characteristics)
  - [Fault injection](#fault-injection)
  - [Many emulators at once](#many-emulators-at-once)
- [Bridge](#bridge)
  - [Config file](#config-file)
  - [Starting the bridge](#starting-the-bridge)
  - [Ready-made config files](#ready-made-config-files)
  - [Quick start: emulators + bridge](#quick-start-emulators--bridge)
- [Writing to devices (FEMB power)](#writing-to-devices-femb-power)
  - [Generating a writable config](#generating-a-writable-config)
  - [Quick start: writable bridge](#quick-start-writable-bridge)
  - [Checking that writes reach the emulator](#checking-that-writes-reach-the-emulator)
  - [Implementation details](#implementation-details)
- [Ignition](#ignition)
  - [Connecting to Ignition](#connecting-to-ignition)

---

## Setup

Install [uv](https://docs.astral.sh/uv/) and create the project environment:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh   # installs to ~/.local/bin
source ~/.bashrc                                   # or open a new terminal
uv --version                                       # check that it works

cd ~/dune-dscs
uv sync                                            # creates ~/dune-dscs/.venv from uv.lock
```

---

## Emulators

Source: `src/dune_dscs/emulator/` (`wib.py`, `daphne.py`, `pdu.py`)

| Kind     | Pretends to be                             | Protocol                               | Default port |
|----------|--------------------------------------------|----------------------------------------|--------------|
| `wib`    | WIB board (DUNE front-end electronics)     | ZMQ REQ/REP plus protobuf              | tcp 1234     |
| `daphne` | DAPHNE board (photon detector)             | ZMQ ROUTER plus protobuf envelope v2   | tcp 40001    |
| `pdu`    | Raritan PX4 power distribution unit        | SNMP v2c, community `private`          | udp 1161     |

### Starting an emulator

```bash
uv run python -m dune_dscs.emulator wib
```

Replace `wib` with `daphne` or `pdu` for the other device types.

### Emulator options

| Option                       | What it does |
|------------------------------|--------------|
| `--port N`                   | Use a different port. You need this to run several of the same kind. |
| `--host 0.0.0.0`             | Accept connections from other machines. The default `127.0.0.1` accepts only from the same machine. |
| `--vary`                     | Make the values change slowly over time. Without it the values never change, so in Ignition you can't tell whether data is arriving. |
| `--vary-period S`            | How long one drift cycle takes (default 60 s). |
| `--seed N`                   | Fixes the drift pattern, so a rerun gives the same values. The default is the port number, so each device looks different. |
| `--timing file.json`         | Adds realistic response delays, taken from `examples/timing/`. Leave it off at first. |
| `--outlets N`, `--pdu-full`  | PDU only: number of outlets, and the full set of 608 monitoring variables. |

### Device characteristics

**WIB**

- The bridge sends 4 requests per read:
  - `GetSensors`: board temperature and voltage rails
  - `GetFEMBStatus`: FEMB power on/off
  - `GetTimingStatus`: timing endpoint status (locked or not)
  - `GetVersion`: software version
- With `--vary`, temperatures drift by up to ±0.5 °C and voltages by up to ±0.5 %.

**DAPHNE**

- General info readings, threshold readback, a test register, and counters for 40 channels.
- With `--vary`, the counters go up over time.

**PDU**

- Outlet on/off: the state is `7` for on and `8` for off. All outlets start off.
- Outlet current and voltage. These are 0 while an outlet is off.
- You can switch outlets with SNMP SET, and the state changes immediately.

### Fault injection

The WIB emulator can simulate faults on the 0.9 V rail. Each option takes `S`, the number of **seconds after the start when the fault begins**.

```bash
uv run python -m dune_dscs.emulator wib --vary --dead_0V9 60
```

| Option              | What happens |
|---------------------|--------------|
| `--spike_0V9 S`     | The 0.9 V rail reads 1.8 V for 4 s. |
| `--dead_0V9 S`      | The 0.9 V rail reads 0 V for 20 s. |
| `--nan_0V9 S`       | The 0.9 V rail reads NaN for 20 s. |
| `--missing_0V9 S`   | The 0.9 V rail and the channels after it are missing from the reply for 20 s. |
| `--garbage_0V9 S`   | The 0.9 V rail is random bytes for 20 s. The rest of the reply is valid. |
| `--garbage_reply S` | The whole reply is invalid bytes for 20 s. |

### Many emulators at once

```bash
EXTRA="--vary" examples/scripts/start_emulator.sh 1234 1243        # 10 WIBs on ports 1234-1243
KIND=daphne    examples/scripts/start_emulator.sh 40001 40005      # 5 DAPHNEs
```

- Each emulator writes a log to `logs/<kind>_<port>.log`.
- `Ctrl-C` stops all of them.
- Setting `MAKE_BRIDGE_CONFIG=...` also writes a bridge config that matches those ports.

---

## Bridge

### Config file

The bridge knows which devices to connect to from a YAML config file. For each device it lists:

- **`endpoint`**: where the device is
- **`kind`**: what kind of device it is (`wib`, `daphne`, `pdu`)
- **`period`**: how often to read it, in seconds
- **`variables`**: which values to publish to OPC UA

Top-level settings:

| Setting       | Meaning |
|---------------|---------|
| `endpoint`    | Where the bridge **serves** OPC UA (what Ignition connects to). |
| `timeout`     | Seconds before a device read counts as failed (default 2). |
| `concurrency` | Maximum device reads in progress at the same time (default 32). |

Each variable has these fields:

| Field    | Meaning |
|----------|---------|
| `source` | Where the value comes from in the device's reply. Numbers pick an entry from a list, so `.3` means the 4th entry. |
| `type`   | The OPC UA type: `Double` (default), `Boolean`, `Int32`, `UInt32`, `Int64`, `UInt64` or `String`. |
| `unit`   | A text label, shown as the `Unit` property. |
| `values` | Optional. Translates codes, for example `{7: true, 8: false}`. |
| `scale`  | Optional. Multiplies the value. Only works for `Double`. Example: `0.001` turns mA into A. |

What the `source` looks like for each device kind:

| Kind     | `source` starts with                          | Request it triggers on the device |
|----------|-----------------------------------------------|-----------------------------------|
| `wib`    | `sensors.`, `femb.`, `timing.`, `version.`    | `GetSensors`, `GetFEMBStatus`, `GetTimingStatus`, `GetVersion` |
| `daphne` | `info.`, `counters.`, `test_register.`        | The matching DAPHNE request |
| `pdu`    | a numeric OID                                 | SNMP GET |

On top of these variables, the bridge always adds these status fields for each device: **`Technology`, `Endpoint`, `Available`, `Sequence`, `LastSuccess`** and **`LastError`**.

<details>
<summary>Example config (1 WIB, 1 DAPHNE, 1 PDU)</summary>

```yaml
# Synthetic telemetry demo: start each emulator with --vary.
endpoint: opc.tcp://127.0.0.1:4840/dune/   # where the bridge SERVES OPC UA (what Ignition connects to)
timeout: 10                                # seconds before a device read counts as failed (default 2)
concurrency: 32                            # max device reads in progress at the same time (default 32)

devices:
  - id: wib-001                            # name you assign the device
    kind: wib
    endpoint: tcp://127.0.0.1:1234
    period: 5
    variables:
      TemperatureC:          {source: sensors.ad7414_4d_temp, type: Double, unit: degC}
      Femb0On:               {source: femb.femb_power.0, type: Boolean}
      Femb1On:               {source: femb.femb_power.1, type: Boolean}
      Femb2On:               {source: femb.femb_power.2, type: Boolean}
      Femb3On:               {source: femb.femb_power.3, type: Boolean}
      Board0V85:             {source: sensors.ltc2991_48_voltages.1, type: Double, unit: V}
      Board0V9:              {source: sensors.ltc2991_48_voltages.3, type: Double, unit: V}
      Board2V5:              {source: sensors.ltc2991_48_voltages.5, type: Double, unit: V}
      Board1V8:              {source: sensors.ltc2991_48_voltages.7, type: Double, unit: V}
      Board5V:               {source: sensors.ltc2990_4e_voltages.1, type: Double, unit: V}
      Board1V2:              {source: sensors.ltc2990_4c_voltages.1, type: Double, unit: V}
      Board3V3:              {source: sensors.ltc2990_4c_voltages.3, type: Double, unit: V}
      TimingEndpointStatus:  {source: timing.ept_status, type: UInt32}
      ServerSoftwareVersion: {source: version.version, type: String}

  - id: daphne-001
    kind: daphne
    endpoint: tcp://127.0.0.1:40001
    variables:
      Threshold:    {source: counters.snapshots.0.threshold, type: UInt32}
      TestRegister: {source: test_register.value, type: UInt32}
      Bias0V:       {source: info.v_bias_0, type: Double, unit: V}
      Bias1V:       {source: info.v_bias_1, type: Double, unit: V}
      Bias2V:       {source: info.v_bias_2, type: Double, unit: V}
      Bias3V:       {source: info.v_bias_3, type: Double, unit: V}
      Bias4V:       {source: info.v_bias_4, type: Double, unit: V}
      PowerMinus5V: {source: info.power_minus5v, type: Double, unit: V}
      # Protocol field power_plus2p5v is populated from 3V3PDS by the current server.
      Power3V3PdsV: {source: info.power_plus2p5v, type: Double, unit: V}
      PowerCeV:     {source: info.power_ce, type: Double, unit: V}
      TemperatureC: {source: info.temperature, type: Double, unit: degC}
      RecordCount:  {source: counters.snapshots.0.record_count, type: UInt64}
      BusyCount:    {source: counters.snapshots.0.busy_count, type: UInt64}
      FullCount:    {source: counters.snapshots.0.full_count, type: UInt64}

  - id: pdu-001
    kind: pdu
    endpoint: udp://127.0.0.1:1161
    community: private
    variables:
      Outlet1On:
        source: 1.3.6.1.4.1.13742.6.4.1.2.1.3.1.1
        type: Boolean
        values: {7: true, 8: false}        # translate native codes: 7 = on, 8 = off
      OutletCount:      {source: 1.3.6.1.4.1.13742.6.3.2.2.1.4.1, type: UInt32}
      Outlet1CurrentmA: {source: 1.3.6.1.4.1.13742.6.5.4.3.1.4.1.1.1, type: UInt32, unit: mA}
      Outlet1VoltagemV: {source: 1.3.6.1.4.1.13742.6.5.4.3.1.4.1.1.4, type: UInt32, unit: mV}
```

</details>

### Starting the bridge

```bash
uv run python -m dune_dscs.bridge CONFIG.yaml [options]
```

| Option                               | What it does |
|--------------------------------------|--------------|
| `CONFIG.yaml`                        | Required. The device list described above. |
| `--kind wib`                         | Use only the devices of that kind. Repeat it to keep several kinds, for example `--kind wib --kind pdu`. |
| `--endpoint opc.tcp://HOST:PORT/dune/` | Overrides the `endpoint:` in the file. Use it for another port, or `0.0.0.0` to let other machines connect. |
| `--metrics FILE.json`                | Writes live statistics (read times, failures) to a JSON file. |
| `--metrics-interval S`               | How often to write that file (default 5 s). |

### Ready-made config files

| File                            | Contents |
|---------------------------------|----------|
| `examples/bridge.yaml`          | Minimal: 1 WIB, 1 DAPHNE and 1 PDU, 2 variables each, read every 1 s. |
| `examples/bridge-varying.yaml`  | 1 WIB, 1 DAPHNE and 1 PDU, about 14 variables each, read every 5 s. Use it with `--vary`. |
| Your own, generated             | See below. |

Generate a config for your own set of emulators:

```bash
uv run python examples/scripts/make_bridge_config.py --kind wib --ports 1234-1243 -o runs/my-wibs.yaml
```

This gives 10 WIBs (`wib-001` to `wib-010`) on those ports, with the same variables as in `bridge-varying.yaml`.

> [!IMPORTANT]
> **The emulator ports and the config have to match.** If you start emulators on 1234–1243, the config must list devices on 1234–1243.

### Quick start: emulators + bridge

```bash
# 1. Terminal 1: start 3 WIB emulators
EXTRA="--vary" examples/scripts/start_emulator.sh 1234 1236

# 2. Create a matching config
uv run python examples/scripts/make_bridge_config.py --kind wib --ports 1234-1236 -o runs/three-wibs.yaml

# 3. Terminal 2: start the bridge (local connections only)
uv run python -m dune_dscs.bridge runs/three-wibs.yaml --endpoint opc.tcp://127.0.0.1:4802/dune/

#    ...or let other machines (e.g. Ignition) connect
uv run python -m dune_dscs.bridge runs/three-wibs.yaml --endpoint opc.tcp://0.0.0.0:4802/dune/
```

---

## Writing to devices (FEMB power)

Ignition can switch the four FEMBs of each WIB on and off through the bridge. All other variables stay read-only.

### Generating a writable config

`make_bridge_config.py` has a `--writable` flag:

```bash
# Ignition can switch the FEMBs
uv run python examples/scripts/make_bridge_config.py --kind wib --ports 1234-1263 --writable -o bridge-wibs.yaml

# read-only (the default)
uv run python examples/scripts/make_bridge_config.py --kind wib --ports 1234-1263 -o bridge-wibs.yaml
```

- **With `--writable`:** the four FEMB power variables (`Femb0On`–`Femb3On`) of every WIB get `writable: true`. All other variables stay read-only. The comment at the top of the file says "FEMB power writable".
- **Without it:** every variable is read-only, even though the template file now contains `writable: true`. Stress-test configs therefore come out exactly as before.
- **With `--kind daphne` or `--kind pdu`:** `--writable` stops with an error, because only WIB FEMB power can be switched.

Resulting device entry:

```yaml
- id: wib-001
  kind: wib
  endpoint: tcp://127.0.0.1:1234
  period: 5
  variables:
    TemperatureC:          {source: sensors.ad7414_4d_temp, type: Double, unit: degC}
    Femb0On:               {source: femb.femb_power.0, type: Boolean, writable: true}
    Femb1On:               {source: femb.femb_power.1, type: Boolean, writable: true}
    Femb2On:               {source: femb.femb_power.2, type: Boolean, writable: true}
    Femb3On:               {source: femb.femb_power.3, type: Boolean, writable: true}
    Board0V85:             {source: sensors.ltc2991_48_voltages.1, type: Double, unit: V}
    Board0V9:              {source: sensors.ltc2991_48_voltages.3, type: Double, unit: V}
    Board2V5:              {source: sensors.ltc2991_48_voltages.5, type: Double, unit: V}
    Board1V8:              {source: sensors.ltc2991_48_voltages.7, type: Double, unit: V}
    Board5V:               {source: sensors.ltc2990_4e_voltages.1, type: Double, unit: V}
    Board1V2:              {source: sensors.ltc2990_4c_voltages.1, type: Double, unit: V}
    Board3V3:              {source: sensors.ltc2990_4c_voltages.3, type: Double, unit: V}
    TimingEndpointStatus:  {source: timing.ept_status, type: UInt32}
    ServerSoftwareVersion: {source: version.version, type: String}
```

### Quick start: writable bridge

```bash
# 1. Terminal 1: start 3 WIB emulators
EXTRA="--vary" examples/scripts/start_emulator.sh 1234 1236

# 2. Create a config with writable FEMB power
uv run python examples/scripts/make_bridge_config.py --kind wib --ports 1234-1236 --writable -o runs/bridge-wibs_writable.yaml

# 3. Terminal 2: start the bridge
uv run python -m dune_dscs.bridge runs/bridge-wibs_writable.yaml --endpoint opc.tcp://0.0.0.0:4802/dune/
```

### Checking that writes reach the emulator

To make sure a change made in Ignition really reaches the emulator, and isn't just a value displayed in Ignition:

**Easiest test**

1. Change a FEMB value in Ignition.
2. Wait for the next read cycle. If the value stays as you set it, the bridge is reading the new state back from the emulator.

**Independent test** (doesn't involve Ignition or the bridge)

1. Change a FEMB value in Ignition.
2. Ask the emulator directly for its state with a second client, `examples/scripts/wib_femb_status.py`:

```bash
uv run python examples/scripts/wib_femb_status.py tcp://127.0.0.1:1234             # ask once
uv run python examples/scripts/wib_femb_status.py tcp://127.0.0.1:1234 --watch 1   # ask every second
```

`--watch 1` makes the script ask the emulator again every 1 second, printing one line each time, until you press `Ctrl-C`.

### Repeated and fast clicks

- **Same value again** (a second click before Ignition shows the new state): the FEMB is already in that state, so the bridge sends no `PowerWIB` and logs `wib-001: already femb.femb_power.1 = True`. Ignition sees a normal successful write.
- **A real change too soon** (switching a FEMB back less than `write_interval` after its last change, default 1 s): the bridge refuses it with `Bad_RequestNotAllowed`, the tag goes back, and the log shows for example:

```
wib-001: write femb.femb_power.1 = False failed: WriteTooSoon: FEMB 1 changed 0.4 s ago, minimum 1 s between changes
```

The interval counts per FEMB, so switching FEMB 0 and then FEMB 1 is not limited. Set it per device in the config, e.g. `write_interval: 10`, or `0` to turn it off. It is kept in the bridge's memory, so it starts again from zero when the bridge restarts.

### When a write fails

- **The WIB is known to be down** (its last read failed, `Available` is false): the bridge refuses the write without contacting the WIB. Ignition gets the failure straight away.
- **The WIB stops answering during the write**: the write fails after `timeout` (default 2 s).

In both cases Ignition shows that the write failed, the tag goes back to the last state read from the WIB, and the bridge log shows the reason, for example:

```
wib-001: write femb.femb_power.1 = True failed: ConnectionError: device unavailable
```

The tag briefly shows the clicked value before it goes back, because the OPC UA library stores a write before the bridge forwards it. While the WIB is down the tag has Bad quality, and OPC UA sends no value with a Bad quality, so Ignition keeps its last value with a Bad-quality marker until the WIB answers again.

If the WIB stops answering after `PowerWIB` was sent, it may have switched anyway even though the write is reported as failed; the next read shows the real state.

In Ignition, bind the switch's **Enabled** property to the device's `Available` tag, so the switch can't be clicked while the WIB is down.

### Implementation details

#### `src/dune_dscs/bridge.py`: the OPC UA side

1. **New config option** (`bridge.py:45`)
   Each variable has a new setting, `writable`, which is `False` by default. This is what `writable: true` in the YAML sets. Each device also has `write_interval` (`bridge.py:79`, default 1 s).

2. **Config check** (`bridge.py:138-141`)
   At start-up, the bridge refuses `writable` on anything other than a Boolean `femb.femb_power.0`–`3` of a WIB, so a typo can't make a voltage writable.

3. **Making the node writable** (`bridge.py:203-204`)
   While building the OPC UA tree, each writable variable's node gets `set_writable()`. That is the OPC UA permission Ignition checks before it lets you write. The bridge also remembers which node belongs to which device and variable (`self.writable`).

4. **Listening for writes** (`bridge.py:176-178`)
   The OPC UA library (`asyncua`) can call a function after every write. The bridge registers `_on_write` there, but only if at least one variable is writable. This hook is also called for every value the bridge publishes itself, so read-only configs such as the stress tests skip it entirely and run exactly as before.

5. **`_on_write`** (`bridge.py:245`): what happens when Ignition writes
   - It ignores the bridge's own updates (`is_external`, line 249), so only writes from outside clients like Ignition count.
   - It ignores writes to nodes that aren't writable, and writes the library already rejected.
   - If the device's last read failed, it refuses the write without contacting the WIB (line 259).
   - Otherwise it calls the WIB client's `write()`, with the normal timeout.
   - If that fails, it changes the write's answer to `BadNoCommunication` (`BadRequestNotAllowed` for a change that came too soon, line 265), so Ignition shows that the write failed, and puts the last values read from the WIB back into the tag (`self.readback`, saved after every read at line 318).

#### `src/dune_dscs/bridge_clients.py`: the WIB side

6. **New `write()` method** (`bridge_clients.py:75`)
   It sends two ZMQ messages to the WIB:
   1. `GetFEMBStatus`, to read the current on/off state of all 4 FEMBs;
   2. `PowerWIB`, with the same 4 states except the one you changed (line 101).

   Between the two it stops if the FEMB is already in the requested state (line 91), or if that FEMB changed less than `write_interval` ago (line 93, `WriteTooSoon`). The time of each `PowerWIB` is kept per FEMB in `self.changed` (line 99).

   `PowerWIB` always sets all four FEMBs at once, which is why the bridge reads first. Otherwise, switching FEMB 0 could turn off FEMBs 1–3.

7. **A lock per device** (`bridge_clients.py:54`, used at lines 72 and 81)
   Polls and writes use the same ZMQ socket. That socket type (REQ) must strictly alternate send and receive, so a write arriving in the middle of a poll would break it. With the lock, the poll and the write take turns. The old read code is unchanged; it was renamed to `_read` and is now called under the lock.

---

## Ignition

### Connecting to Ignition

Forward the Ignition gateway's web port through `weber02`:

```bash
ssh -N -o ExitOnForwardFailure=yes \
    -L 127.0.0.1:8088:134.93.128.243:8089 \
    weber02
```

General form:

```bash
ssh -N -o ExitOnForwardFailure=yes \
    -L 127.0.0.1:<your port>:<ignition ip>:<ignition port> \
    weber02
```

Then open <http://127.0.0.1:8088/app/home> in your browser.
