"""The standalone base against the real engine, twice: the host harness `fcbase` (firmware/base_agent) and the
host-chip firmware itself (firmware/base_host, Zephyr) built for native_sim.

Each keeps its outbox in flash (a file), reads the radio's byte stream over TCP (here a fake radio played by this
test) and talks plain HTTP to the engine through a proxy this test controls. It checks, in one run:
events confirmed to the radio only after they're stored, a lost engine reply, a kill -9 and restart with the counters
and downlinks handed back to the radio, an engine outage, every record in the engine exactly once, and a fence going
out to the radio and its delivery coming back.
"""
from __future__ import annotations

import os
import random
import select
import signal
import socket
import struct
import subprocess
import threading
import time
from pathlib import Path

import httpx
import pytest
import uvicorn

from engine.api import create_app
from engine.config import Settings
from opcodec import (DG_FENCE, USB_DOWNLINK, USB_DOWNLINK_ACKED, USB_EVENT_STORED, USB_RESTORE, USB_SET_TIME,
                     UsbDeframer, usb_frame)
from test_base_upload_recovery import radio_frame
from test_engine import T0, Feed, square

ROOT = Path(__file__).resolve().parents[1]
FCBASE = ROOT / "firmware/build/base_agent/fcbase"
# The Zephyr base host (firmware/base_host) built for native_sim: the board's firmware, run on this computer.
ZEPHYR_BASE_HOST = ROOT / "runs/zephyr/build-base_host-ns/zephyr/zephyr.exe"
TOKEN = "agent-token-123"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for(cond, timeout=20.0, what="condition"):
    deadline = time.monotonic() + timeout
    while not cond():
        assert time.monotonic() < deadline, f"timed out waiting for {what}"
        time.sleep(0.05)


class Engine:
    """The real engine app under uvicorn on a free port."""

    def __init__(self, db):
        self.settings = Settings(db=db, password="ranch-password", agent_token=TOKEN, tick_s=3600)
        self.port = free_port()
        self.server = uvicorn.Server(uvicorn.Config(create_app(self.settings), host="127.0.0.1", port=self.port,
                                                    log_level="warning"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        wait_for(lambda: self.server.started, what="the engine")
        self.http = httpx.Client(base_url=f"http://127.0.0.1:{self.port}", timeout=10)
        token = self.http.post("/api/login", json={"password": "ranch-password"}).json()["token"]
        self.user = {"Authorization": f"Bearer {token}"}

    def db(self):
        return self.server.config.app.state.db.connection()  # the ranch's schema

    def stop(self):
        self.server.should_exit = True
        self.thread.join(5)


class Proxy:
    """Between fcbase and the engine, one request per connection (fcbase sends Connection: close). It can drop the
    reply to the next upload after the engine has applied it, or refuse everything (the internet is down)."""

    def __init__(self, engine_port):
        self.engine_port, self.down, self.drop_next_upload = engine_port, False, False
        self.dropped = threading.Event()
        self.uploads: list[bytes] = []
        self.sock = socket.create_server(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        while True:
            c, _ = self.sock.accept()
            threading.Thread(target=self.handle, args=(c,), daemon=True).start()

    def handle(self, c):
        with c:
            if self.down:
                return
            req = b""
            while b"\r\n\r\n" not in req:
                chunk = c.recv(65536)
                if not chunk:
                    return
                req += chunk
            head, body = req.split(b"\r\n\r\n", 1)
            length = next((int(h.split(b":")[1]) for h in head.split(b"\r\n") if h.lower().startswith(b"content-length")), 0)
            while len(body) < length:
                body += c.recv(65536)
            upload = head.startswith(b"POST /api/agent/ingest")
            if upload:
                self.uploads.append(body)
            with socket.create_connection(("127.0.0.1", self.engine_port)) as e:
                e.sendall(head + b"\r\n\r\n" + body)
                resp = b""
                while chunk := e.recv(65536):
                    resp += chunk
            if upload and self.drop_next_upload:
                self.drop_next_upload = False
                self.dropped.set()
                return  # applied by the engine; the base never hears back
            c.sendall(resp)


class Radio:
    """Plays the base radio board: fcbase connects to it and speaks the USB stream."""

    def __init__(self):
        self.sock = socket.create_server(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        self.conn = None
        self.deframer = UsbDeframer()
        self.got: list[bytes] = []

    def accept(self):
        self.sock.settimeout(15)
        self.conn, _ = self.sock.accept()
        self.deframer, self.got = UsbDeframer(), []

    def send(self, *msgs):
        self.conn.sendall(b"".join(radio_frame(m) for m in msgs))

    def send_raw(self, msg: bytes):
        self.conn.sendall(usb_frame(msg))

    def pump(self):
        while self.conn and select.select([self.conn], [], [], 0)[0]:
            data = self.conn.recv(65536)
            if not data:
                break
            self.got += self.deframer.feed(data)

    def wait(self, pred, what, timeout=20.0):
        def ok():
            self.pump()
            return pred(self.got)
        wait_for(ok, timeout, what)
        return [m for m in self.got]


def stored(msgs):
    return {struct.unpack_from("<IH", m, 1) for m in msgs if m[0] == USB_EVENT_STORED}


def restore(msgs):
    """(base counter, {collar: counter}, ceiling) from the radio's restore messages."""
    collars, base_fc, ceiling = {}, 0, 0
    for m in msgs:
        if m[0] != USB_RESTORE:
            continue
        base_fc, n = struct.unpack_from("<IB", m, 1)
        for k in range(n):
            c, fc = struct.unpack_from("<II", m, 6 + 8 * k)
            collars[c] = fc
        ceiling = struct.unpack_from("<I", m, 6 + 8 * n)[0] or ceiling
    return base_fc, collars, ceiling


class Base:
    """The base under test, started and killed like a board losing power: the host harness, or the Zephyr firmware
    on native_sim (provisioned once on its console; the settings and the outbox live in its flash file)."""

    def __init__(self, kind, tmp_path, radio_port, engine_port):
        self.kind, self.tmp, self.proc, self.provisioned = kind, tmp_path, None, False
        self.radio_port, self.engine_port = radio_port, engine_port
        self.log = open(tmp_path / f"{kind}.log", "w")

    def start(self):
        url = f"http://127.0.0.1:{self.engine_port}"
        if self.kind == "fcbase":
            args = [str(FCBASE), "--flash", str(self.tmp / "flash.img"), "--flash-mb", "1", "--radio",
                    f"tcp://127.0.0.1:{self.radio_port}", "--engine", url, "--status-every", "0"]
            self.proc = subprocess.Popen(args, env={**os.environ, "OP_AGENT_TOKEN": TOKEN}, stdout=self.log,
                                         stderr=subprocess.STDOUT)
            return
        # Its fake entropy is fixed unless seeded: every simulated board would format the same store id.
        self.proc = subprocess.Popen([str(ZEPHYR_BASE_HOST), f"--flash={self.tmp / 'flash.bin'}",
                                      f"--seed={random.getrandbits(31)}"],
                                     stdin=subprocess.PIPE, stdout=self.log, stderr=subprocess.STDOUT)
        if not self.provisioned:
            time.sleep(0.5)
            self.proc.stdin.write(f"fc provision {url} {TOKEN}\nfc radio 127.0.0.1:{self.radio_port}\n".encode())
            self.proc.stdin.flush()
            self.provisioned = True

    def kill(self):
        if self.proc and self.proc.poll() is None:
            self.proc.send_signal(signal.SIGKILL)
        if self.proc:
            self.proc.wait()
            if self.proc.stdin:
                self.proc.stdin.close()


@pytest.mark.parametrize("kind", [
    pytest.param("fcbase", marks=pytest.mark.skipif(not FCBASE.exists(), reason="build firmware/ first (ninja -C "
                                                    "firmware/build fcbase)")),
    pytest.param("zephyr", marks=pytest.mark.skipif(not ZEPHYR_BASE_HOST.exists(), reason="Zephyr base host not "
                                                    "built (tools/build_base_host.sh)")),
])
def test_standalone_base_keeps_every_record_through_a_lost_reply_a_kill_and_an_outage(fresh_db, tmp_path, kind):
    engine = Engine(fresh_db)
    proxy, radio = Proxy(engine.port), Radio()
    base = Base(kind, tmp_path, radio.port, proxy.port)
    base.start()
    feed, sent_events, sent_reports = Feed(None), 0, 0

    def batch(n, t, collars=(1000, 1001, 1002)):
        nonlocal sent_events, sent_reports
        msgs, seqs = [], []
        for i in range(n):
            c = collars[i % len(collars)]
            if i % 5 == 4:
                seq = 100 + sent_events
                msgs.append(feed.event(c, t + i, 3, seq))
                seqs.append((c, seq))
                sent_events += 1
            else:
                msgs.append(feed.status(c, t + i))
                sent_reports += 1
        radio.send(*msgs)
        return set(seqs)

    def engine_counts():
        with engine.db() as c:
            return (c.execute("SELECT count(*) AS n FROM event").fetchone()["n"],
                    c.execute("SELECT count(*) AS n FROM report").fetchone()["n"])

    try:
        # 1. Connected: the base sets the radio's clock and hands it the counters (none yet) and a reserved range.
        radio.accept()
        first = radio.wait(lambda g: any(m[0] == USB_RESTORE for m in g), "the first restore")
        _, _, ceiling1 = restore(first)
        assert ceiling1 > 0

        # 2. Reports and events: each event is confirmed to the radio once it's in flash; then it's in the engine.
        want = batch(40, T0)
        radio.wait(lambda g: want <= stored(g), "events confirmed after storing")
        wait_for(lambda: engine_counts() == (sent_events, sent_reports), what="batch 1 in the engine")
        # The radio's clock: at once from the computer's, or (a board) from the engine's first reply.
        clock = radio.wait(lambda g: any(m[0] == USB_SET_TIME for m in g), "the radio's clock")
        utc = next(struct.unpack_from("<I", m, 1)[0] for m in clock if m[0] == USB_SET_TIME)
        assert abs(utc - time.time()) < 5
        r = engine.http.post("/api/fences", json={"inclusion": square(), "accept_warnings": True}, headers=engine.user)
        assert r.status_code == 200, r.text

        # 3. The engine applies the next upload but its reply is lost; the base is killed before it can retry.
        proxy.drop_next_upload = True
        want = batch(25, T0 + 600)
        radio.wait(lambda g: want <= stored(g), "batch 2 confirmed")
        assert proxy.dropped.wait(20)
        base.kill()
        applied_before_restart = engine_counts()
        assert applied_before_restart == (sent_events, sent_reports)  # the engine has it; the base doesn't know

        # 4. Restart on the same flash: the radio gets its collars' counters back and a higher reserved range.
        uploads_before = len(proxy.uploads)
        base.start()
        radio.accept()
        again = radio.wait(lambda g: any(m[0] == USB_RESTORE for m in g), "the restore after restart")
        base_fc, collars, ceiling2 = restore(again)
        assert set(collars) == {1000, 1001, 1002} and all(fc > 0 for fc in collars.values())
        assert ceiling2 > ceiling1  # downlink nonces never repeat across the restart
        # The batch whose reply was lost goes again; the engine keeps one copy.
        wait_for(lambda: len(proxy.uploads) > uploads_before, what="the repeated upload")
        assert engine_counts() == applied_before_restart

        # 5. The fence reaches the radio, and the collar's confirmation reaches the engine.
        dl = radio.wait(lambda g: any(m[0] == USB_DOWNLINK for m in g), "the fence downlink")
        fence = [m for m in dl if m[0] == USB_DOWNLINK and m[5] == DG_FENCE]
        assert {struct.unpack_from("<I", m, 1)[0] for m in fence} == {1000, 1001, 1002}
        tag = struct.unpack_from("<H", fence[0], 6)[0]
        radio.send_raw(struct.pack("<BIBHB", USB_DOWNLINK_ACKED, 1000, DG_FENCE, tag, 0))

        def delivered():
            with engine.db() as c:
                return c.execute("SELECT count(*) AS n FROM delivery WHERE collar_id=1000 AND grp=0").fetchone()["n"] == 1
        wait_for(delivered, what="the delivery row")

        # 6. The internet goes down: the base keeps confirming events and holds everything until it's back.
        proxy.down = True
        held = engine_counts()
        want = batch(60, T0 + 1200)
        radio.wait(lambda g: want <= stored(g), "events confirmed while offline")
        time.sleep(3)
        assert engine_counts() == held
        proxy.down = False
        # Usually within 2 s. But the base backs off up to 30 s between tries while the engine is away (engine.hpp
        # kMaxBackoffMs), and on a busy machine the outage lasts long enough to get there (2026-12-23).
        wait_for(lambda: engine_counts() == (sent_events, sent_reports), timeout=45, what="catch-up after the outage")

        # Every report and event once, nothing dropped, and the base's stats reached the engine.
        with engine.db() as c:
            dupes = c.execute("SELECT count(*) FROM (SELECT collar_id, seq FROM event GROUP BY 1, 2 "
                              "HAVING count(*) > 1) d").fetchone()["count"]
            stats = c.execute("SELECT stats FROM base_station").fetchone()["stats"]
        assert dupes == 0
        assert stats["agent"] == "embedded" and stats["dropped"] == 0
    finally:
        base.kill()
        base.log.close()
        engine.stop()


@pytest.mark.skipif(not ZEPHYR_BASE_HOST.exists(), reason="Zephyr base host not built (tools/build_base_host.sh)")
def test_a_hung_base_restarts_itself(tmp_path):
    """The main loop feeds the watchdog; stopped (fc hang), the base restarts within CONFIG_FC_WATCHDOG_S (5 s here)."""
    base = Base("zephyr", tmp_path, free_port(), free_port())
    log = lambda: (tmp_path / "zephyr.log").read_text(errors="replace")  # noqa: E731
    try:
        base.start()
        wait_for(lambda: "fencecraft base: store" in log(), what="the main loop")
        time.sleep(7)  # longer than the watchdog: fed, it leaves a healthy base alone, engine and radio both down
        assert "hung" not in log() and base.proc.poll() is None
        base.proc.stdin.write(b"fc apn bad;name\nfc apn iot.1nce.net\nfc status\n")
        base.proc.stdin.flush()
        wait_for(lambda: "\napn iot.1nce.net" in log(), what="the saved APN")
        assert "usage: fc apn" in log()
        base.proc.stdin.write(b"fc hang\n")
        base.proc.stdin.flush()
        wait_for(lambda: "fencecraft base: hung, restarting" in log(), what="the watchdog")
        wait_for(lambda: base.proc.poll() is not None or log().count("fencecraft base: store") == 2, what="a restart")
    finally:
        base.kill()
