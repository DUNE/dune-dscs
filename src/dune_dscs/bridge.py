"""Read native devices and publish a common, read-only OPC UA view."""

import argparse
import asyncio
import logging
import math
import re
import signal
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

import yaml
import zmq.asyncio
from asyncua import Server, ua
from asyncua.common.callback import CallbackType
from google.protobuf.message import DecodeError
from pysnmp.hlapi.v3arch.asyncio import SnmpEngine

from .bridge_clients import (
    DAPHNE_READS,
    WIB_READS,
    BoardClient,
    PduClient,
    WriteTooSoon,
)
from .metrics import BridgeMetrics

LOG = logging.getLogger(__name__)
NAMESPACE = "urn:dune:dscs:bridge"
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]*\Z")
TYPES = {name: ua.VariantType[name] for name in
         ("Boolean", "Int32", "UInt32", "Int64", "UInt64", "Double", "String")}
RESERVED = {"Technology", "Endpoint", "Available", "Sequence", "LastSuccess", "LastError"}


@dataclass
class Variable:
    source: str
    type: str = "Double"
    unit: str = ""
    values: dict = field(default_factory=dict)
    scale: float = 1
    writable: bool = False

    def convert(self, value):
        if self.values:
            value = self.values[value]
        if self.type == "Boolean":
            if type(value) is not bool:
                raise ValueError("Boolean variables need a boolean or a values mapping")
        elif self.type == "String":
            if not isinstance(value, str):
                raise ValueError("String variable received a non-string value")
        elif self.type == "Double":
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError("Double variable received a non-finite number or a different type")
            value = float(value) * self.scale
            if not math.isfinite(value):
                raise ValueError("scaled value is not finite")
        else:
            bits = 32 if self.type.endswith("32") else 64
            lower = 0 if self.type.startswith("U") else -(2 ** (bits - 1))
            upper = 2 ** bits - 1 if lower == 0 else 2 ** (bits - 1) - 1
            if type(value) is not int or not lower <= value <= upper:
                raise ValueError(f"value is outside {self.type}")
        return value


@dataclass
class Device:
    id: str
    kind: str
    endpoint: str
    variables: dict[str, Variable]
    community: str = "private"
    period: float = 1.0
    write_interval: float = 1.0  # Minimum seconds between power changes of one FEMB.


@dataclass
class Config:
    devices: list[Device]
    endpoint: str = "opc.tcp://127.0.0.1:4840/dune/"
    namespace: str = NAMESPACE
    timeout: float = 2.0
    concurrency: int = 32


def load_config(path, kinds=None):
    data = yaml.load(Path(path).read_text(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
    if not isinstance(data, dict):
        raise TypeError("configuration must be a mapping")
    devices = []
    for entry in data.pop("devices", []):
        entry = dict(entry)
        entry["variables"] = {name: Variable(**settings) for name, settings in entry["variables"].items()}
        devices.append(Device(**entry))
    config = Config(devices=devices, **data)
    validate(config)
    if kinds:
        config.devices = [device for device in devices if device.kind in kinds]
        if not config.devices:
            raise ValueError("no devices match --kind")
    return config


def validate(config):
    if not config.devices or len({d.id for d in config.devices}) != len(config.devices):
        raise ValueError("devices must be non-empty and have unique IDs")
    if type(config.concurrency) is not int or config.concurrency < 1:
        raise ValueError("concurrency must be a positive integer")
    if not math.isfinite(config.timeout) or config.timeout <= 0:
        raise ValueError("timeout must be positive and finite")
    endpoint = urlsplit(config.endpoint)
    if endpoint.scheme != "opc.tcp" or not endpoint.hostname or not endpoint.port or not config.namespace:
        raise ValueError("an opc.tcp://host:port endpoint and namespace are required")
    for device in config.devices:
        if not NAME.fullmatch(device.id) or device.kind not in ("wib", "daphne", "pdu"):
            raise ValueError("device IDs need simple names; kinds are wib, daphne or pdu")
        endpoint = urlsplit(device.endpoint)
        scheme = "udp" if device.kind == "pdu" else "tcp"
        if (endpoint.scheme != scheme or not endpoint.hostname or not endpoint.port
                or endpoint.path or endpoint.query or endpoint.fragment or endpoint.username):
            raise ValueError(f"{device.id}: expected {scheme}://host:port")
        if not math.isfinite(device.period) or device.period <= 0 or not device.variables:
            raise ValueError(f"{device.id}: period must be positive; variables cannot be empty")
        if (isinstance(device.write_interval, bool) or not isinstance(device.write_interval, (int, float))
                or not math.isfinite(device.write_interval) or device.write_interval < 0):
            raise ValueError(f"{device.id}: write_interval must be a finite number of seconds >= 0")
        for name, variable in device.variables.items():
            if (isinstance(variable.scale, bool) or not isinstance(variable.scale, (int, float))
                    or not math.isfinite(variable.scale) or variable.type != "Double" and variable.scale != 1):
                raise ValueError(f"{device.id}.{name}: scale must be finite and is only supported for Double")
            if not NAME.fullmatch(name) or name in RESERVED or variable.type not in TYPES:
                raise ValueError(f"{device.id}: invalid variable name or type: {name}")
            if variable.writable is not False and (
                    variable.writable is not True or device.kind != "wib" or variable.type != "Boolean"
                    or variable.values or not re.fullmatch(r"femb\.femb_power\.[0-3]", variable.source)):
                raise ValueError(f"{device.id}.{name}: only Boolean WIB femb.femb_power.<0-3> can be writable")
            if device.kind == "pdu":
                if not re.fullmatch(r"\d+(\.\d+)+", variable.source):
                    raise ValueError(f"{device.id}.{name}: source must be a numeric OID")
            else:
                reads = WIB_READS if device.kind == "wib" else DAPHNE_READS
                group, separator, path = variable.source.partition(".")
                if group not in reads or not separator or not path:
                    raise ValueError(f"{device.id}.{name}: unknown protobuf source")


class Bridge:
    def __init__(self, config, metrics_path=None, metrics_interval=5):
        validate(config)
        self.config = config
        self.server = Server()
        self.clients, self.nodes = {}, {}
        self.writable = {}  # NodeId -> (device, name, variable) for values Ignition may write.
        self.readback = {}  # Device id -> (values, status, source time) from its latest poll.
        self.tasks = []
        self.context = None
        self.snmp = None
        self._started = False
        self.metrics = BridgeMetrics(config.devices, metrics_path, metrics_interval) if metrics_path else None

    async def start(self):
        if self._started:
            raise RuntimeError("bridge is already started")
        self._started = True
        try:
            self.context = zmq.asyncio.Context()
            if any(d.kind == "pdu" for d in self.config.devices):
                self.snmp = SnmpEngine()
            await self.server.init()
            if any(v.writable for d in self.config.devices for v in d.variables.values()):
                # The bridge's own value updates also pass here, so only hook in when needed.
                self.server.iserver.subscribe_server_callback(CallbackType.PostWrite, self._on_write)
            self.server.set_endpoint(self.config.endpoint)
            self.server.set_server_name("DUNE slow controls bridge")
            self.server.set_security_policy([ua.SecurityPolicyType.NoSecurity])
            await self.server.set_application_uri(self.config.namespace)
            index = await self.server.register_namespace(self.config.namespace)
            root = await self.server.nodes.objects.add_folder(ua.NodeId("Devices", index), "Devices")
            for device in self.config.devices:
                folder = await root.add_folder(ua.NodeId(f"Devices.{device.id}", index), device.id)
                nodes = self.nodes[device.id] = {}
                common = [("Technology", device.kind, ua.VariantType.String),
                          ("Endpoint", device.endpoint, ua.VariantType.String),
                          ("Available", False, ua.VariantType.Boolean),
                          ("Sequence", 0, ua.VariantType.UInt64),
                          ("LastSuccess", datetime(1970, 1, 1, tzinfo=timezone.utc), ua.VariantType.DateTime),
                          ("LastError", "waiting for first read", ua.VariantType.String)]
                for name, value, variant in common:
                    nodes[name] = await folder.add_variable(
                        ua.NodeId(f"Devices.{device.id}.{name}", index), name, value, variant)
                for name, variable in device.variables.items():
                    initial = False if variable.type == "Boolean" else "" if variable.type == "String" else 0
                    node = nodes[name] = await folder.add_variable(
                        ua.NodeId(f"Devices.{device.id}.{name}", index), name, initial, TYPES[variable.type])
                    await node.add_property(ua.NodeId(f"Devices.{device.id}.{name}.Unit", index),
                                            "Unit", variable.unit)
                    if variable.writable:
                        await node.set_writable()
                        self.writable[node.nodeid] = (device, name, variable)
                    await node.write_value(ua.DataValue(
                        ua.Variant(initial, TYPES[variable.type]),
                        StatusCode=ua.StatusCode(ua.StatusCodes.BadWaitingForInitialData)))
                endpoint = urlsplit(device.endpoint)
                self.clients[device.id] = PduClient(endpoint.hostname, endpoint.port, device.community,
                    self.snmp, self.config.timeout) if device.kind == "pdu" else BoardClient(
                        device.kind, device.endpoint, self.context, device.write_interval)
            await self.server.start()
            if self.metrics is not None:
                await self.metrics.start()
            limiter = asyncio.Semaphore(self.config.concurrency)
            self.tasks = [asyncio.create_task(self._poll(device, limiter), name=f"poll:{device.id}")
                          for device in self.config.devices]
        except BaseException:
            await self.close()
            raise

    async def close(self):
        if not self._started:
            return
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        self.tasks.clear()
        if self.metrics is not None:
            await self.metrics.close()
        await asyncio.gather(*(client.close() for client in self.clients.values()))
        self.clients.clear()
        if self.snmp is not None:
            self.snmp.close_dispatcher()
            self.snmp = None
        if self.context is not None:
            self.context.term()
            self.context = None
        await self.server.stop()
        self.nodes.clear()
        self.writable.clear()
        self.readback.clear()
        self._started = False

    async def _on_write(self, event, _dispatcher):
        """Forward an accepted OPC UA write to the device. A write to an unavailable device is
        refused without contacting it, a change within write_interval of the FEMB's last change is
        refused; a failed or refused write reports Bad and restores the readback."""
        if not event.is_external:
            return  # The bridge publishing its own readings.
        for index, item in enumerate(event.request_params.NodesToWrite):
            target = self.writable.get(item.NodeId)
            if target is None or item.AttributeId != ua.AttributeIds.Value or not event.response_params[index].is_good():
                continue
            device, name, variable = target
            value = item.Value.Value.Value
            try:
                if device.id not in self.readback or self.readback[device.id][1] != ua.StatusCodes.Good:
                    raise ConnectionError("device unavailable")
                changed = await asyncio.wait_for(
                    self.clients[device.id].write(variable.source, value), self.config.timeout)
                LOG.info("%s: %s %s = %s", device.id, "wrote" if changed else "already", variable.source, value)
            except Exception as exc:  # noqa: BLE001 - report the failure to the writing client.
                LOG.warning("%s: write %s = %s failed: %s: %s", device.id, variable.source, value, type(exc).__name__, exc)
                event.response_params[index] = ua.StatusCode(ua.StatusCodes.BadRequestNotAllowed
                                                              if isinstance(exc, WriteTooSoon)
                                                              else ua.StatusCodes.BadNoCommunication)
                if device.id in self.readback:
                    # The node already holds the requested value; show the device's state again.
                    values, code, last_success = self.readback[device.id]
                    await self.nodes[device.id][name].write_value(ua.DataValue(
                        ua.Variant(values[name], TYPES[variable.type]),
                        StatusCode=ua.StatusCode(code), SourceTimestamp=last_success))

    async def _poll(self, device, limiter):
        nodes = self.nodes[device.id]
        client = self.clients[device.id]
        values = {name: False if variable.type == "Boolean" else "" if variable.type == "String" else 0
                  for name, variable in device.variables.items()}
        last_success, sequence = None, 0
        was_available = False
        previous_start = None
        while True:
            started = asyncio.get_running_loop().time()
            lateness = max(0, started - previous_start - device.period) if previous_start is not None else 0
            previous_start = started
            query_started, query_ms, error_object = started, 0, None
            try:
                async with limiter:
                    query_started = asyncio.get_running_loop().time()
                    try:
                        readings = await asyncio.wait_for(
                            client.read([v.source for v in device.variables.values()]), self.config.timeout)
                    finally:
                        query_ms = (asyncio.get_running_loop().time() - query_started) * 1000
                converted = {name: variable.convert(readings[variable.source])
                             for name, variable in device.variables.items()}
                last_success = datetime.now(timezone.utc)
                values, sequence = converted, sequence + 1
                code, error = ua.StatusCodes.Good, ""
            except Exception as exc:  # noqa: BLE001 - isolate failures to this device.
                error_object = exc
                code = ua.StatusCodes.BadDecodingError if isinstance(exc, (
                    ValueError, TypeError, LookupError, AttributeError, DecodeError)) else ua.StatusCodes.BadNoCommunication
                error = f"{type(exc).__name__}: {exc}"[:300]
            available = code == ua.StatusCodes.Good
            if available != was_available:
                LOG.info("%s: %s", device.id, "available" if available else error)
            was_available = available
            publish_started = asyncio.get_running_loop().time()
            for index, (name, variable) in enumerate(device.variables.items()):
                # Keep the last successful sample time when communication fails.
                await nodes[name].write_value(ua.DataValue(
                    ua.Variant(values[name], TYPES[variable.type]),
                    StatusCode=ua.StatusCode(code), SourceTimestamp=last_success))
                if index % 100 == 99:
                    await asyncio.sleep(0)  # Large PDU maps must leave time for other devices.
            self.readback[device.id] = values, code, last_success
            await nodes["Available"].write_value(available)
            await nodes["LastError"].write_value(error)
            if available:
                await nodes["LastSuccess"].write_value(last_success)
                await nodes["Sequence"].write_value(ua.Variant(sequence, ua.VariantType.UInt64))
            finished = asyncio.get_running_loop().time()
            elapsed = finished - started
            if self.metrics is not None:
                self.metrics.record(device, {
                    "queue_ms": (query_started - started) * 1000, "query_ms": query_ms,
                    "publish_ms": (finished - publish_started) * 1000,
                    "total_ms": elapsed * 1000, "start_lateness_ms": lateness * 1000,
                }, error_object)
            # One task per device prevents overlapping polls and unbounded queues.
            await asyncio.sleep(max(0.01, device.period - elapsed))


async def run(config, metrics_path=None, metrics_interval=5):
    bridge = Bridge(config, metrics_path, metrics_interval)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    loop.add_signal_handler(signal.SIGTERM, stop.set)
    stopped = None
    try:
        await bridge.start()
        print(f"OPC UA bridge listening on {config.endpoint} ({len(config.devices)} devices)", flush=True)
        stopped = asyncio.create_task(stop.wait())
        done, _ = await asyncio.wait([stopped, *bridge.tasks], return_when=asyncio.FIRST_COMPLETED)
        for task in done - {stopped}:
            task.result()  # Surface unexpected polling-task failures instead of serving frozen values.
            raise RuntimeError(f"polling task stopped: {task.get_name()}")
    finally:
        loop.remove_signal_handler(signal.SIGTERM)
        if stopped is not None:
            stopped.cancel()
            await asyncio.gather(stopped, return_exceptions=True)
        await bridge.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config")
    parser.add_argument("--kind", action="append", choices=("wib", "daphne", "pdu"))
    parser.add_argument("--endpoint", help="override the OPC UA endpoint")
    parser.add_argument("--metrics", help="write a live JSON metrics snapshot")
    parser.add_argument("--metrics-interval", type=float, default=5, help="snapshot period in seconds")
    args = parser.parse_args()
    try:
        config = load_config(args.config, args.kind)
        if args.endpoint:
            config.endpoint = args.endpoint
        logging.basicConfig(level=logging.INFO)
        asyncio.run(run(config, args.metrics, args.metrics_interval))
    except KeyboardInterrupt:
        pass
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

