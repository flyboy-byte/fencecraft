"""The simulator as a ranch: the base radio's USB stream on a TCP port, for the real base agent.

Nothing here talks to the collars or the engine behind the radio's back: bytes go from the simulated base radio to
whoever is connected and back. The sim only listens in, so its own metrics know which fences went over the air. The
fake owner moves fences through the engine's API, the same one the app uses.
"""
from __future__ import annotations

import socket
import time

import httpx

from opcodec import (DG_FENCE, MT_FENCE_CHUNK, MT_FENCE_COMMIT, USB_DOWNLINK, UsbDeframer, decode_fence_blob,
                     usb_parse)

from .backend import SimBackend
from .scenario import FenceRecord

SEND_LIMIT = 1 << 20  # bytes waiting for a reader that has stalled


class RadioPort:
    """One client at a time, like one USB cable. With nobody connected the radio's output is lost."""

    def __init__(self, host: str, port: int):
        self.srv = socket.create_server((host, port), reuse_port=False)
        self.srv.setblocking(False)
        self.port = self.srv.getsockname()[1]
        self.conn: socket.socket | None = None
        self.out = bytearray()
        self.connections = 0

    def accept(self):
        try:
            conn, _ = self.srv.accept()
        except BlockingIOError:
            return
        self.drop()
        conn.setblocking(False)
        self.conn = conn
        self.connections += 1

    def drop(self):
        if self.conn:
            self.conn.close()
            self.conn = None
        self.out.clear()

    def pump(self, data: bytes) -> bytes:
        """Send `data` towards the Pi and return what the Pi sent."""
        self.accept()
        if not self.conn:
            return b""
        self.out += data
        got = bytearray()
        try:
            while self.out:
                n = self.conn.send(self.out)
                del self.out[:n]
        except BlockingIOError:
            if len(self.out) > SEND_LIMIT:
                self.drop()
                return b""
        except OSError:
            self.drop()
            return b""
        try:
            while len(got) < SEND_LIMIT:
                chunk = self.conn.recv(65536)
                if not chunk:
                    self.drop()
                    break
                got += chunk
        except BlockingIOError:
            pass
        except OSError:
            self.drop()
        return bytes(got)

    def close(self):
        self.drop()
        self.srv.close()


class EngineClient:
    """The few calls the fake owner makes, with the owner's password."""

    def __init__(self, url: str, password: str, client: httpx.Client | None = None):
        self.http = client or httpx.Client(base_url=url, timeout=20)
        self.password = password
        self.token = None

    def post(self, path: str, body: dict) -> dict:
        return self._call("POST", path, body)

    def get(self, path: str):
        return self._call("GET", path, None)

    def _call(self, method: str, path: str, body):
        for attempt in (1, 2):
            if not self.token:
                r = self.http.post("/api/login", json={"password": self.password})
                r.raise_for_status()
                self.token = r.json()["token"]
            r = self.http.request(method, path, json=body, headers={"Authorization": f"Bearer {self.token}"})
            if r.status_code != 401 or attempt == 2:
                break
            self.token = None
        if r.status_code >= 400:
            raise httpx.HTTPStatusError(f"{r.status_code} {r.text[:300]}", request=r.request, response=r)
        return r.json()


class BridgeBackend(SimBackend):
    """Same bookkeeping as the stand-in, but the real base agent and engine do the work."""

    def __init__(self, sim, pasture, collar_ids, book, clock, port: RadioPort, engine: EngineClient | None):
        super().__init__(sim, pasture, collar_ids, book, clock)
        self.port, self.engine = port, engine
        self.to_radio = UsbDeframer()
        self.chunks: dict[int, dict[int, bytes]] = {}
        self.pending_fence = None  # (rings, zone_w, active_from) the engine hasn't taken yet
        self.pending_config = None
        self.pending_water = None
        self.retry_at = 0.0
        self.errors: list[str] = []
        self.marks_at = 0.0

    def confirm(self, collar: int, seq: int):
        pass  # the base agent confirms, once it has really stored the event

    def poll(self):
        from_radio = self.sim.usb_read()
        for msg in self.deframer.feed(from_radio):
            self.radio_message_safe(msg)
        data = self.port.pump(from_radio)
        if data:
            self.sim.usb_write(data)
            for msg in self.to_radio.feed(data):
                if msg and msg[0] == USB_DOWNLINK:
                    self.heard_downlink(msg)
        if (self.pending_water or self.pending_fence or self.pending_config) and time.monotonic() >= self.retry_at:
            self.flush()
        if self.engine and not self.pending_water and time.monotonic() >= self.marks_at:
            self.read_map_water()

    def read_map_water(self):
        """Water drawn on the ranch map is a real trough to the cows (#98 Q1). Checked every few seconds."""
        self.marks_at = time.monotonic() + 5
        try:
            rows = self.engine.get("/api/marks")
        except (httpx.HTTPError, OSError) as e:
            self.errors.append(f"marks: {e}"[:300])
            return
        self.map_water = [(float(m["lon"]), float(m["lat"])) for m in rows if m["kind"] == "water"]

    def radio_message_safe(self, raw: bytes):
        m = usb_parse(raw)
        if m["kind"] == "uplink" and m["collar"] not in self.index:
            return
        self.radio_message(m)

    def heard_downlink(self, msg: bytes):
        """Learn a fence from what the Pi sent to the radio, for containment metrics."""
        if len(msg) < 9 or msg[5] != DG_FENCE:
            return
        version = int.from_bytes(msg[6:8], "little")
        if version in self.fences:
            return
        chunks, o = {}, 9
        for _ in range(msg[8]):
            mtype, n = msg[o], msg[o + 1]
            p = msg[o + 2:o + 2 + n]
            o += 2 + n
            if mtype == MT_FENCE_CHUNK:
                chunks[p[2]] = p[4:]
            elif mtype == MT_FENCE_COMMIT:
                spec = decode_fence_blob(version, b"".join(chunks[k] for k in sorted(chunks)))
                rings = [[self.p.to_local(lat, lon) for lon, lat in ring]
                         for ring in [spec.inclusion] + spec.exclusions]
                self.book.add(FenceRecord(version, rings, spec.active_from, self.clock()))
                self.fences[version] = {"created": self.clock(), "active_from": spec.active_from, "acks": {}}
                self.version = max(self.version, version)

    # ---- the fake owner, through the engine ----
    def submit(self, rings_local, zone_w: float, active_from: int):
        rings = [[list(self.p.to_lonlat(x, y)) for x, y in ring] for ring in rings_local]
        self.pending_fence = {"inclusion": rings[0], "exclusions": rings[1:], "zone_width_m": zone_w,
                              "active_from": int(active_from), "name": "sim owner", "accept_warnings": True}
        self.retry_at = 0.0
        self.flush()
        return self.version

    def send_config(self, cfg):
        self.pending_config = {"audio_scale_s": cfg.audio_scale_s, "level": cfg.level, "training": bool(cfg.training),
                               "report_interval_min": cfg.report_interval_min,
                               "fix_interval_min": cfg.fix_interval_min}
        self.retry_at = 0.0
        self.flush()

    def mark_water(self, water, *, land=None):
        self.pending_water = {"water": [[float(lon), float(lat)] for lon, lat in water]}
        if land is not None:
            self.pending_water["land"] = land
        self.retry_at = 0.0
        self.flush()

    def flush(self):
        if not self.engine:
            self.pending_fence = self.pending_config = self.pending_water = None
            return
        # Water first, so the engine's fence warnings know where it is.
        for attr, path in (("pending_water", "/api/marks/seed"), ("pending_config", "/api/config"),
                           ("pending_fence", "/api/fences")):
            body = getattr(self, attr)
            if body is None:
                continue
            try:
                self.engine.post(path, body)
                setattr(self, attr, None)
            except httpx.HTTPStatusError as e:
                if e.response.status_code in (400, 404, 409, 422):  # refused or unknown: asking again won't help
                    setattr(self, attr, None)
                else:
                    self.retry_at = time.monotonic() + 5
                self.error(f"{path}: {e}")
            except httpx.HTTPError as e:
                self.error(f"{path}: {e}")
                self.retry_at = time.monotonic() + 5

    def error(self, text: str):
        self.errors = (self.errors + [text])[-20:]
        print("engine:", text, flush=True)

    def base_restarted(self):
        self.port.drop()  # like the USB port disappearing; the agent reconnects and restores the radio
