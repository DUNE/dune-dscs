"""Run the DUNE VD emulator fleet and its local OPC UA bridges."""

import argparse
import asyncio
import signal
import sys
from contextlib import suppress
from pathlib import Path

import yaml

from dune_dscs.emulator.pdu import Pdu

EXAMPLES = Path(__file__).resolve().parent
PROFILES = {
    "wib": "wib-source-estimate.json",
    "daphne": "daphne15-measured.json",
    "pdu": "pdu-measured.json",
}
COUNTS = (480, 42, 105)
PDU_OUTLETS = [30] * 80 + [36] * 24 + [10]


def fleet(counts, port_base, hosts, bind_host):
    example = yaml.safe_load((EXAMPLES / "bridge-varying.yaml").read_text())
    templates = {device["kind"]: device for device in example["devices"]}
    pdu_maps = {outlets: Pdu(outlets, full=True).monitoring.variables for outlets in (10, 30, 36)}
    groups, emulators = {}, {}
    for kind, count, period in zip(PROFILES, counts, (5, 1, 20)):
        for index in range(count):
            name = f"{kind}-{index + 1:03}"
            port = port_base + 1000 + len(emulators)
            timing = EXAMPLES / "timing" / PROFILES[kind]
            command = [kind, "--host", bind_host, "--port", str(port), "--vary", "--timing", str(timing)]
            group, scheme = kind, "tcp"
            device = dict(templates[kind], id=name, period=period, command_timeout=30)
            if kind == "pdu":
                outlets = PDU_OUTLETS[index]
                group, scheme = f"pdu-{index // 14 + 1}", "udp"
                command += ["--outlets", str(outlets), "--pdu-full"]
                device["variables"] = pdu_maps[outlets]
            device["endpoint"] = f"{scheme}://{hosts.get(group, '127.0.0.1')}:{port}"
            groups.setdefault(group, []).append(device)
            emulators[name] = (group, command)
    bridges = {
        group: {
            "endpoint": f"opc.tcp://127.0.0.1:{port_base + index}/dune/",
            "timeout": 30, "concurrency": len(devices), "command_concurrency": 64, "devices": devices,
        }
        for index, (group, devices) in enumerate(groups.items())
    }
    return emulators, bridges


async def run(emulators, bridges, output):
    output.mkdir(parents=True)
    processes = {}
    limit = asyncio.Semaphore(16)
    loop = asyncio.get_running_loop()
    loop.add_signal_handler(signal.SIGTERM, asyncio.current_task().cancel)

    async def start(name, module, *args):
        async with limit:
            log = output / f"{name}.log"
            with log.open("wb") as stderr:
                child = await asyncio.create_subprocess_exec(
                    sys.executable, "-m", module, *args, stderr=stderr, stdout=asyncio.subprocess.PIPE)
            processes[name] = child
            if not await asyncio.wait_for(child.stdout.readline(), 180):
                raise RuntimeError(f"{name} exited during startup. See {log}.")

    async def start_all(module, commands):
        tasks = [asyncio.create_task(start(name, module, *args)) for name, args in commands.items()]
        try:
            await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    try:
        await start_all("dune_dscs.emulator", {name: command for name, (_, command) in emulators.items()})
        if emulators:
            print(f"{len(emulators)} emulators ready", flush=True)
        commands = {}
        for name, config in bridges.items():
            path = output / f"{name}.yaml"
            path.write_text(yaml.safe_dump(config, sort_keys=False))
            commands[f"bridge-{name}"] = [str(path), "--metrics", str(output / f"metrics-{name}.json")]
        await start_all("dune_dscs.bridge", commands)
        for name, config in bridges.items():
            print(f"{name} {config['endpoint']}", flush=True)
        waits = {asyncio.create_task(child.wait()): name for name, child in processes.items()}
        try:
            done, _ = await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
            task = next(iter(done))
            raise RuntimeError(f"{waits[task]} exited ({task.result()}). See {output / (waits[task] + '.log')}.")
        finally:
            for task in waits:
                task.cancel()
    finally:
        loop.remove_signal_handler(signal.SIGTERM)
        for child in processes.values():
            with suppress(ProcessLookupError):
                child.terminate()
        try:
            await asyncio.wait_for(asyncio.gather(*(child.wait() for child in processes.values())), 10)
        except asyncio.TimeoutError:
            for child in processes.values():
                with suppress(ProcessLookupError):
                    child.kill()
            await asyncio.gather(*(child.wait() for child in processes.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new directory for YAML, logs and metrics")
    parser.add_argument("--port-base", type=int, default=18000)
    parser.add_argument("--counts", type=int, nargs=3, metavar=("WIB", "DAPHNE", "PDU"), default=COUNTS)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--emulators", nargs="+", metavar="GROUP", help="start only these native groups")
    mode.add_argument("--bridges-only", action="store_true", help="connect bridges to running emulators")
    parser.add_argument("--host", metavar="GROUP=HOST", action="append", default=[], help="native host for a group")
    parser.add_argument("--bind-host", default="127.0.0.1", help="local address for native emulators")
    args = parser.parse_args()
    if not any(args.counts) or any(not 0 <= count <= maximum for count, maximum in zip(args.counts, COUNTS)):
        parser.error("counts must be within the VD inventory; at least one device is required")
    if not 1024 <= args.port_base <= 65536 - 1000 - sum(args.counts):
        parser.error("port base leaves no room for all native listeners")
    if args.host and not args.bridges_only:
        parser.error("--host requires --bridges-only")
    hosts = {}
    for assignment in args.host:
        group, _, host = assignment.partition("=")
        if not host or any(character in host for character in " :/@?#"):
            parser.error("--host expects GROUP=HOST with a hostname or IPv4 address")
        hosts[group] = host
    emulators, bridges = fleet(args.counts, args.port_base, hosts, args.bind_host)
    unknown = (set(args.emulators or ()) | hosts.keys()) - bridges.keys()
    if unknown:
        parser.error(f"unknown groups: {', '.join(sorted(unknown))}; use {', '.join(bridges)}")
    if args.emulators:
        emulators = {name: entry for name, entry in emulators.items() if entry[0] in args.emulators}
        bridges = {}
    if args.bridges_only:
        emulators = {}
    try:
        asyncio.run(run(emulators, bridges, args.output))
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass


if __name__ == "__main__":
    main()
