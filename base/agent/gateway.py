"""An off-the-shelf LoRa gateway as the ranch base radio.

Any SX1302/SX1303 gateway (RAK, Milesight, Dragino, MikroTik, ...) running the Semtech UDP packet forwarder sends what
it hears to this process and transmits what it is told, at a time it is told. Everything a base-radio board would do
(keys, replay guards, counters, event ACKs, the collar's downlink window) is the same C++ as that board would run,
op::BaseRadio, loaded from firmware/build/gateway/libopbase.so. The agent sees the same byte stream it would get over
USB from a board, so nothing else changes:

    op-base-agent --radio 'udp://0.0.0.0:1700' ...          # gateway's forwarder pointed at this host, port 1700

Settings (environment): OP_RANCH_KEY_FILE (16 raw bytes), OP_NET (hex, e.g. 4F50), OP_BASE_ID (hex), OP_FREQ_MHZ
(915.0), OP_DATR (SF9BW500, the collar's default; SF8BW500 for the other range-test setting), OP_TX_DBM (20).

Timing: the gateway stamps each packet with its own microsecond counter at the end of reception. The base logic runs on
that clock (ms = counter / 1000, unwrapped), so "answer 1020 ms after her uplink" becomes "transmit at counter + 1020 ms",
which the gateway does to the microsecond. One gateway per process: two gateways have two clocks.

Not tested against a real gateway yet: tests/test_gateway_link.py plays the forwarder's side of the protocol.
"""
from __future__ import annotations

import asyncio
import base64
import ctypes
import json
import logging
import math
import os
import secrets
import time
from pathlib import Path

log = logging.getLogger("base_agent.gateway")

LEAD_MS = 250   # hand a downlink to the gateway this long before it must go out (its just-in-time queue wants >= ~30 ms)
GUARD_MS = 20   # between frames of a burst
WRAP = 1 << 32  # the counter is 32-bit microseconds: wraps every ~71.6 min


def find_lib() -> str:
    if p := os.environ.get("OPBASE_LIB"):
        return p
    root = Path(__file__).resolve().parents[2]
    for p in [root / "firmware/build/gateway/libopbase.so", Path("/usr/local/lib/libopbase.so")]:
        if p.exists():
            return str(p)
    raise FileNotFoundError("libopbase.so not found: cmake -S firmware -B firmware/build && ninja -C firmware/build opbase")


def load_lib():
    L = ctypes.CDLL(find_lib())
    vp, u8p = ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint8)
    L.opbase_new.restype = vp
    L.opbase_new.argtypes = [ctypes.c_uint16, ctypes.c_uint32, u8p]
    L.opbase_free.argtypes = [vp]
    L.opbase_set_time.argtypes = [vp, ctypes.c_uint32]
    L.opbase_on_rx.argtypes = [vp, u8p, ctypes.c_uint32, ctypes.c_int16, ctypes.c_float, ctypes.c_uint64]
    L.opbase_poll_tx.restype = ctypes.c_uint32
    L.opbase_poll_tx.argtypes = [vp, ctypes.c_uint64, u8p]
    L.opbase_next_tx_at.restype = ctypes.c_uint64
    L.opbase_next_tx_at.argtypes = [vp]
    L.opbase_usb_feed.argtypes = [vp, u8p, ctypes.c_uint32]
    L.opbase_usb_take.restype = ctypes.c_uint32
    L.opbase_usb_take.argtypes = [vp, u8p, ctypes.c_uint32]
    L.opbase_stats.argtypes = [vp, ctypes.POINTER(ctypes.c_uint32)]
    L.opbase_seal_as_collar.restype = ctypes.c_uint32
    L.opbase_seal_as_collar.argtypes = [u8p, ctypes.c_uint16, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint8,
                                        ctypes.c_uint8, ctypes.c_uint32, u8p, ctypes.c_uint32, u8p]
    L.opbase_open_as_collar.restype = ctypes.c_int
    L.opbase_open_as_collar.argtypes = [u8p, ctypes.c_uint32, u8p, ctypes.c_uint32, ctypes.c_uint32, u8p]
    return L


def buf(b: bytes):
    return (ctypes.c_uint8 * max(1, len(b))).from_buffer_copy(b or b"\0")


def lora_airtime_ms(n: int, datr: str, cr_denom: int = 5, preamble: int = 8) -> float:
    sf, bw = int(datr[2:datr.index("BW")]), int(datr[datr.index("BW") + 2:]) * 1000
    ts = (1 << sf) / bw * 1000
    de = 1 if ts > 16 else 0
    payload = 8 + max(math.ceil((8 * n - 4 * sf + 28 + 16) / (4 * (sf - 2 * de))) * cr_denom, 0)
    return (preamble + 4.25 + payload) * ts


class BaseCore:
    """op::BaseRadio on the gateway's clock. Pure: no sockets, so tests can drive it directly."""

    def __init__(self, net: int, base_id: int, ranch_key: bytes, datr: str = "SF9BW500"):
        self.L = load_lib()
        self.h = self.L.opbase_new(net, base_id, buf(ranch_key))
        self.datr = datr
        self.last_tmst: int | None = None
        self.epoch_us = 0  # added to the 32-bit counter after each wrap

    def close(self):
        if self.h:
            self.L.opbase_free(self.h)
            self.h = None

    def clock_ms(self, tmst: int) -> int:
        """The gateway counter, unwrapped, in ms. Packets arrive in order from one gateway."""
        if self.last_tmst is not None and tmst < self.last_tmst and self.last_tmst - tmst > WRAP // 2:
            self.epoch_us += WRAP
        self.last_tmst = tmst
        return (self.epoch_us + tmst) // 1000

    def heard(self, frame: bytes, tmst: int, rssi: int, snr: float) -> int:
        now = self.clock_ms(tmst)
        self.L.opbase_on_rx(self.h, buf(frame), len(frame), rssi, snr, now)
        return now

    def due(self, now_ms: int) -> list[tuple[int, bytes]]:
        """Frames whose send time is within LEAD_MS of now_ms (gateway clock), each with the counter value (ms) to send
        it at. A burst comes out back to back, each frame after the last one's airtime."""
        out, t = [], self.L.opbase_next_tx_at(self.h)
        tx = (ctypes.c_uint8 * 64)()
        while t and t <= now_ms + LEAD_MS and len(out) < 32:
            at = max(t, out[-1][0] + lora_airtime_ms(len(out[-1][1]), self.datr) + GUARD_MS) if out else t
            n = self.L.opbase_poll_tx(self.h, int(at), tx)
            if n:
                out.append((int(math.ceil(at)), bytes(tx[:n])))
            nt = self.L.opbase_next_tx_at(self.h)
            if nt == t and not n:
                break
            t = nt
        return out

    def usb_feed(self, data: bytes):
        self.L.opbase_usb_feed(self.h, buf(data), len(data))

    def usb_take(self) -> bytes:
        out = (ctypes.c_uint8 * 16384)()
        n = self.L.opbase_usb_take(self.h, out, len(out))
        return bytes(out[:n])

    def stats(self) -> dict:
        s = (ctypes.c_uint32 * 5)()
        self.L.opbase_stats(self.h, s)
        return dict(zip(("rx_ok", "rx_bad_auth", "rx_replay", "tx", "fc"), s))


class GatewayLink(asyncio.DatagramProtocol):
    """The Semtech UDP packet forwarder protocol (v2), gateway side served here. Looks like radio.Link to the agent."""

    def __init__(self, core: BaseCore, freq_mhz: float, tx_dbm: int):
        self.core, self.freq, self.tx_dbm = core, freq_mhz, tx_dbm
        self.transport = None
        self.pull_addr = None   # where the gateway asked for downlinks (PULL_DATA)
        self.offset_ms = None   # host monotonic ms minus gateway clock ms, from the last uplink
        self.inbox = asyncio.Queue()
        self.counts = {"rx": 0, "rx_crc_bad": 0, "rx_other_datr": 0, "tx": 0, "tx_err": 0}

    # ---- the agent's side (radio.Link) ----
    async def read(self) -> bytes:
        return await self.inbox.get()

    def write(self, data: bytes):
        self.core.usb_feed(data)
        self._pump()

    def close(self):
        if self.transport:
            self.transport.close()

    def _pump(self):
        if b := self.core.usb_take():
            self.inbox.put_nowait(b)

    # ---- the gateway's side ----
    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, d: bytes, addr):
        if len(d) < 4 or d[0] not in (1, 2):
            return
        token, ident = d[1:3], d[3]
        if ident == 0x00:  # PUSH_DATA: uplinks and stats
            self.transport.sendto(bytes([d[0]]) + token + b"\x01", addr)
            try:
                body = json.loads(d[12:] or b"{}")
            except ValueError:
                return
            for pk in body.get("rxpk", []):
                self._uplink(pk)
        elif ident == 0x02:  # PULL_DATA: keepalive, tells us where to send downlinks
            self.pull_addr = addr
            self.transport.sendto(bytes([d[0]]) + token + b"\x04", addr)
        elif ident == 0x05:  # TX_ACK
            try:
                err = json.loads(d[12:] or b"{}").get("txpk_ack", {}).get("error", "NONE")
            except ValueError:
                err = "NONE"
            if err not in ("NONE", ""):
                self.counts["tx_err"] += 1
                log.warning("gateway refused a downlink: %s", err)

    def _uplink(self, pk: dict):
        if pk.get("stat", 1) != 1:
            self.counts["rx_crc_bad"] += 1
            return
        if pk.get("modu", "LORA") != "LORA" or pk.get("datr") != self.core.datr:
            self.counts["rx_other_datr"] += 1  # LoRaWAN devices nearby, or a misconfigured collar
            return
        frame = base64.b64decode(pk["data"])
        now = self.core.heard(frame, int(pk["tmst"]), int(pk.get("rssi", 0)), float(pk.get("lsnr", 0)))
        self.offset_ms = time.monotonic() * 1000 - now
        self.counts["rx"] += 1
        self._pump()  # decrypted uplinks and status go to the agent now
        self.send_due()

    def gateway_now_ms(self) -> int | None:
        return None if self.offset_ms is None else int(time.monotonic() * 1000 - self.offset_ms)

    def send_due(self):
        now = self.gateway_now_ms()
        if now is None or not self.pull_addr:
            return
        for at_ms, frame in self.core.due(now):
            txpk = {"imme": False, "tmst": (at_ms * 1000 - self.core.epoch_us) % WRAP, "freq": self.freq, "rfch": 0,
                    "powe": self.tx_dbm, "modu": "LORA", "datr": self.core.datr, "codr": "4/5", "ipol": False,
                    "size": len(frame), "data": base64.b64encode(frame).decode()}
            self.transport.sendto(b"\x02" + secrets.token_bytes(2) + b"\x03" + json.dumps({"txpk": txpk}).encode(),
                                  self.pull_addr)
            self.counts["tx"] += 1
        self._pump()

    async def tick(self):
        while True:  # downlinks become due as the engine's ACK-stored confirmations arrive and bursts continue
            self.send_due()
            await asyncio.sleep(0.02)


async def open_gateway(url: str):
    host, port = url[6:].rsplit(":", 1)
    env = os.environ.get
    key = Path(env("OP_RANCH_KEY_FILE", "ranch.key")).read_bytes()[:16]
    core = BaseCore(int(env("OP_NET", "4F50"), 16), int(env("OP_BASE_ID", "1"), 16), key, env("OP_DATR", "SF9BW500"))
    core.L.opbase_set_time(core.h, int(time.time()))
    loop = asyncio.get_running_loop()
    _, link = await loop.create_datagram_endpoint(
        lambda: GatewayLink(core, float(env("OP_FREQ_MHZ", "915.0")), int(env("OP_TX_DBM", "20"))),
        local_addr=(host, int(port)))
    ticker = asyncio.create_task(link.tick())
    close = link.close

    def close_all():
        ticker.cancel()
        close()
        core.close()

    link.close = close_all
    return link
