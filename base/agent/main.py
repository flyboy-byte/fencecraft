"""Run the base agent.

    op-base-agent --radio /dev/ttyACM0 --engine https://ranch.example.com
    op-base-agent --radio tcp://127.0.0.1:7700 --engine http://127.0.0.1:8000     # the simulator

    op-base-agent --check       # is this base ready? Says what to fix (stop the running agent first)

The token comes from OP_AGENT_TOKEN. Every connection goes outward, so it works behind Starlink or LTE. It keeps
running with the radio unplugged or the internet down and catches up afterwards.
"""
from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import logging
import os
import signal

import httpx
import websockets

from .core import Agent
from .radio import open_link
from .store import Store

log = logging.getLogger("base_agent")
HEARTBEAT_S = 15
# Keep the upload connection eligible for reuse between 15-second heartbeats.
UPLOAD_KEEPALIVE_S = 60
BATCH = 500


class Runner:
    def __init__(self, a):
        self.a = a
        self.store = Store(a.db)
        self.link = None
        self.agent = Agent(self.store, self._write)
        self.new_data = asyncio.Event()
        self.agent.on_stored = self.new_data.set
        self.headers = {"Authorization": f"Bearer {a.token}"}

    def _write(self, data: bytes):
        if self.link:
            self.link.write(data)

    async def radio(self):
        delay = 0.5
        while True:
            try:
                self.link = await open_link(self.a.radio)
                log.info("radio connected: %s", self.a.radio)
                self.agent.radio_connected()
                delay = 0.5
                self.new_data.set()  # tell the engine
                while data := await self.link.read():
                    self.agent.radio_bytes(data)
                log.warning("radio disconnected")
            except OSError as e:
                log.warning("radio: %s", e)
            if self.link:
                self.link.close()
                self.link = None
                self.new_data.set()
            await asyncio.sleep(delay)
            delay = min(delay * 2, 5.0)

    async def upload(self):
        delay = 1.0
        limits = httpx.Limits(keepalive_expiry=UPLOAD_KEEPALIVE_S)
        async with httpx.AsyncClient(base_url=self.a.engine, headers=self.headers, timeout=30, limits=limits) as client:
            while True:
                self.new_data.clear()
                rows = self.store.peek(BATCH)
                body = {"store_id": self.store.get("store_id"),
                        "stats": {**self.agent.stats(), "radio_connected": self.link is not None},
                        "items": [{"seq": s, "msg": m} for s, m in rows]}
                if len(rows) == BATCH:  # a backlog: fresh events go along now, not after it drains (Codex #95)
                    body["early"] = [{"seq": s, "msg": m} for s, m in self.store.events_after(rows[-1][0])]
                try:
                    r = await client.post("/api/agent/ingest", json=body)
                    r.raise_for_status()
                    if rows:
                        self.store.delete_through(min(int(r.json()["acked"]), rows[-1][0]))
                    delay = 1.0
                except (httpx.HTTPError, ValueError, KeyError) as e:
                    log.warning("engine upload failed: %s", e)
                    await asyncio.sleep(delay)
                    delay = min(delay * 2, 30.0)
                    continue
                if len(rows) == BATCH:
                    continue
                with contextlib.suppress(asyncio.TimeoutError):
                    await asyncio.wait_for(self.new_data.wait(), HEARTBEAT_S)
                    await asyncio.sleep(0.2)  # let a burst arrive as one batch

    async def downlinks(self):
        url = self.a.engine.rstrip("/").replace("http", "ws", 1) + "/api/agent/ws"
        delay = 1.0
        while True:
            try:
                async with websockets.connect(url, additional_headers=self.headers, max_size=16 << 20) as ws:
                    log.info("downlink channel open")
                    delay = 1.0
                    async for text in ws:
                        msg = json.loads(text)
                        if msg.get("type") == "downlinks":
                            self.agent.set_downlinks(msg)
            except (OSError, ValueError, KeyError, websockets.WebSocketException) as e:
                log.warning("downlink channel: %s", e)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 30.0)

    async def retries(self):
        while True:
            await asyncio.sleep(30)
            self.agent.retry_full()

    async def heartbeat(self, fd):
        # A missing engine or unplugged radio is normal. Only the local loop has to run.
        while True:
            os.write(fd, b".")
            await asyncio.sleep(10)

    async def run(self, heartbeat_fd=None):
        stop = asyncio.Event()
        for s in (signal.SIGINT, signal.SIGTERM):
            asyncio.get_running_loop().add_signal_handler(s, stop.set)
        tasks = [asyncio.create_task(f()) for f in (self.radio, self.upload, self.downlinks, self.retries)]
        if heartbeat_fd is not None:
            tasks.append(asyncio.create_task(self.heartbeat(heartbeat_fd)))
        stopper = asyncio.create_task(stop.wait())
        done, _ = await asyncio.wait(tasks + [stopper], return_when=asyncio.FIRST_COMPLETED)
        for t in tasks + [stopper]:
            t.cancel()
        await asyncio.gather(*tasks, stopper, return_exceptions=True)
        if self.link:
            self.link.close()
        self.store.close()
        for t in done:  # a task that ended on its own is a bug: fail loudly so it gets restarted
            if t is not stopper:
                t.result()
                raise RuntimeError("a base agent task ended")


def main(argv=None, *, heartbeat_fd=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    env = os.environ.get
    ap.add_argument("--radio", default=env("OP_RADIO", "/dev/ttyACM0"), help="serial port, tcp://host:port (simulator) or udp://0.0.0.0:1700 (a LoRa gateway)")
    ap.add_argument("--engine", default=env("OP_ENGINE_URL", "http://127.0.0.1:8000"))
    ap.add_argument("--db", default=env("OP_AGENT_DB", "base-agent.db"))
    ap.add_argument("--token", default=env("OP_AGENT_TOKEN"), help="prefer the OP_AGENT_TOKEN variable")
    ap.add_argument("--check", action="store_true", help="test the radio and the way to the engine, say what to fix, and stop")
    a = ap.parse_args(argv)
    if a.check:
        from .check import run
        raise SystemExit(asyncio.run(run(a.radio, a.engine, a.token)))
    if not a.token:
        ap.error("set OP_AGENT_TOKEN")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    asyncio.run(Runner(a).run(heartbeat_fd))


if __name__ == "__main__":
    main()
