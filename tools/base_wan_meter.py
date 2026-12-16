#!/usr/bin/env python3
"""Count bytes forwarded in a local base-agent WAN test, including TLS records."""
from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import asdict, dataclass
from time import monotonic


@dataclass
class WanMeter:
    upstream_port: int
    connections: int = 0
    tx_bytes: int = 0
    rx_bytes: int = 0

    async def _copy(self, reader, writer, *, tx: bool) -> None:
        while data := await reader.read(64 * 1024):
            writer.write(data)
            await writer.drain()
            if tx:
                self.tx_bytes += len(data)
            else:
                self.rx_bytes += len(data)
        writer.write_eof()

    async def accept(self, client_reader, client_writer) -> None:
        self.connections += 1
        upstream_writer = None
        copies = []
        try:
            upstream_reader, upstream_writer = await asyncio.open_connection("127.0.0.1", self.upstream_port)
            copies = [
                asyncio.create_task(self._copy(client_reader, upstream_writer, tx=True)),
                asyncio.create_task(self._copy(upstream_reader, client_writer, tx=False)),
            ]
            await asyncio.gather(*copies)
        except OSError:
            pass  # The client can retry after either end disconnects.
        finally:
            for copy in copies:
                copy.cancel()
            await asyncio.gather(*copies, return_exceptions=True)
            client_writer.close()
            if upstream_writer is not None:
                upstream_writer.close()


async def run(listen_port: int, upstream_port: int, interval: float) -> None:
    meter = WanMeter(upstream_port)
    started = monotonic()
    async with await asyncio.start_server(meter.accept, "127.0.0.1", listen_port):
        while True:
            await asyncio.sleep(interval)
            print(json.dumps({"elapsed_s": round(monotonic() - started, 3), **asdict(meter)}), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream-port", type=int, required=True, help="engine TLS listener on loopback")
    parser.add_argument("--listen-port", type=int, required=True, help="agent connects to this loopback port")
    parser.add_argument("--interval", type=float, default=10)
    args = parser.parse_args()
    if not all(1 <= p <= 65535 for p in (args.listen_port, args.upstream_port)) or args.upstream_port == args.listen_port:
        parser.error("choose two distinct TCP ports between 1 and 65535")
    if not 0 < args.interval < float("inf"):
        parser.error("--interval must be finite and positive")
    try:
        asyncio.run(run(args.listen_port, args.upstream_port, args.interval))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
