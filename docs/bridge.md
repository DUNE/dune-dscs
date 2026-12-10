# OPC UA bridge

One asyncio process reads WIB, DAPHNE and Raritan PDU endpoints and publishes
their values through `asyncua`. Use one technology or a mixed fleet.

Start the [three emulators](emulator.md) in separate terminals, then run:

```bash
uv run python -m dune_dscs.bridge examples/bridge.yaml
```

Select one technology with `--kind wib`. Repeat `--kind` to select several.
Use `--endpoint opc.tcp://127.0.0.1:4842/dune/` when running another instance.
Each instance owns its configured device connections and polling tasks.

Use the [measurement tools](measurements.md) for native query latency, timeouts,
process resources and OPC UA read measurements.

## Configuration

The [example](../examples/bridge.yaml) selects device addresses and measurements.
Each device needs an `id`, `kind`, `endpoint` and `variables` mapping.
Its optional `period` is the polling interval in seconds (default 1).
`timeout` limits each device read; `concurrency` bounds simultaneous reads.
One task per device prevents overlapping polls or a growing request queue.
With the top-level `stagger: true` (default), device i of N waits i/N of its period before
its first poll, so the devices do not all start together and queue for the
read slots in one burst; `stagger: false` starts all polls at once.
After start-up the bridge calls `gc.freeze()`: the address space and clients
then stay out of Python's full garbage collections, which otherwise pause all
polling (about 650 ms at 1000 devices, about 25 ms with the freeze).
The freeze is part of `python -m dune_dscs.bridge` (`run()`); a script that
creates `Bridge` and calls `start()` itself must call `gc.collect()` and
`gc.freeze()` after `start()` to get the same.

Each variable has a `source`, OPC UA `type`, optional `unit` and optional
`values` mapping. The mapping translates native codes, such as PDU on/off
values 7 and 8, into the common value type. Types are Boolean, Int32, UInt32,
Int64, UInt64, Double and String. Sources are scalar fields; use numeric
indices to select array entries.

| Device | Sources |
|---|---|
| WIB | `sensors.<field>`, `femb.<field>`, `timing.<field>`, `version.<field>` |
| DAPHNE | `info.<field>`, `counters.<field>`, `test_register.<field>` |
| PDU | Numeric SNMP OID |

WIB and DAPHNE field names follow the bundled protobuf definitions. A read
fetches each requested message group once. DAPHNE `info` readings from the
current emulator are placeholders; the example uses threshold readback instead.
For changing synthetic sensors and channel-0 counters, start the emulators
with `--vary` and use `examples/bridge-varying.yaml`. See the
[telemetry scope and hardware limits](emulator.md).

## Common OPC UA view

Default namespace: `urn:dune:dscs:bridge`. Every device appears under `Devices`.
Node IDs use `Devices.<device-id>.<variable-name>`; for example,
`nsu=urn:dune:dscs:bridge;s=Devices.wib-001.TemperatureC`.
Each measurement has a string `Unit` property.

Every device also exposes:

| Field | Meaning |
|---|---|
| Technology, Endpoint | Native device interface |
| Available | The last complete read succeeded |
| Sequence | Number of successful acquisitions |
| LastSuccess | UTC time when the last complete read finished |
| LastError | Most recent read or conversion error |

Measurements start with `BadWaitingForInitialData`; with `stagger` the last
device's first read comes up to one period after start-up. Successful reads publish
Good values with a UTC source timestamp. Communication failures publish
`BadNoCommunication`; invalid replies or conversions publish `BadDecodingError`.
A failed read keeps the last successful source timestamp. All measurements
for that device share the outcome of its complete read. Healthy devices
continue independently; failed devices retry on later polls.

## Ignition

Add an OPC UA connection to the configured endpoint, then browse `Devices`
and create subscribed OPC tags. Use Sequence or LastSuccess to check freshness:
an unchanged measurement can retain its previous Ignition tag timestamp.
Ignition may display `BadNoCommunication` as `Bad_NotConnected`.

Monitoring variables are read-only. Set `command_timeout: 30` on a device to
expose configuration methods under its OPC UA object. Each takes one JSON
string and returns the acknowledgement. Use protobuf JSON for WIB
`ConfigureWIB`, `ConfigurePower`, `PowerWIB` and DAPHNE `ConfigureDAPHNE`.
PDU `SetOutlets` accepts a map such as `{"1": true, "2": false}`.
The next poll publishes readback. `command_concurrency` sets simultaneous
commands per bridge (default 64). Set client request and watchdog timeouts
to cover long commands and any queue time.
IPMI/uTCA and PTC need their own adapters.

The default endpoint is loopback, with anonymous OPC UA and no message
encryption. Use an SSH tunnel for the remote test. OPC UA certificates,
authentication, hardware behavior and production capacity are not qualified.

Run all checks locally:

```bash
uv run python -m unittest discover -s tests -v
uv run ruff check src tests --extend-exclude '*_pb2.py'
```

Run one test by part of its name, for example the stagger test:

```bash
uv run python -m pytest tests/test_bridge.py -k stagger -v
```
