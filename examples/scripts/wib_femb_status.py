#!/usr/bin/env python3
"""Ask a WIB (or WIB emulator) directly for its FEMB power state, bypassing the bridge.

Use it to check that a write from Ignition really changed the device:

  python examples/scripts/wib_femb_status.py tcp://127.0.0.1:1234
  python examples/scripts/wib_femb_status.py tcp://127.0.0.1:1234 --watch 1

It only sends GetFEMBStatus (a read); it never changes the device.
"""

import argparse
import time
from datetime import datetime

import zmq

from dune_dscs.emulator.protocols._generated import wib_pb2 as wib


def femb_power(socket):
    command = wib.Command()
    command.cmd.Pack(wib.GetFEMBStatus())
    socket.send(command.SerializeToString())
    return list(wib.GetFEMBStatus.FEMBStatus.FromString(socket.recv()).femb_power)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("endpoint", help="WIB endpoint from the bridge config, e.g. tcp://127.0.0.1:1234")
    parser.add_argument("--watch", type=float, metavar="SECONDS", help="repeat every SECONDS until Ctrl-C")
    parser.add_argument("--timeout", type=float, default=2, help="reply timeout in seconds (default %(default)s)")
    args = parser.parse_args()

    with zmq.Context() as context, context.socket(zmq.REQ) as socket:
        socket.setsockopt(zmq.LINGER, 0)
        socket.setsockopt(zmq.RCVTIMEO, int(args.timeout * 1000))
        socket.connect(args.endpoint)
        try:
            while True:
                power = femb_power(socket)
                states = "  ".join(f"FEMB{i}={'ON ' if on else 'off'}" for i, on in enumerate(power))
                print(f"{datetime.now():%H:%M:%S}  {args.endpoint}  {states}", flush=True)
                if args.watch is None:
                    break
                time.sleep(args.watch)
        except zmq.Again:
            raise SystemExit(f"no reply from {args.endpoint} within {args.timeout} s")
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
