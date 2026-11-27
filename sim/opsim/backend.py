"""A small stand-in for the backend: talks the base radio's USB protocol like the real base agent will.

It queues fences and config per collar, decodes uplinks and tracks fence acks. The real base agent + engine replace it
(docs/simulator.md §8 step 4); the runner only needs `poll()` and `submit()`.
"""
from __future__ import annotations

from collections import Counter

from opcodec import (ACK_OK, DG_CONFIG, DG_FENCE, MT_CONFIG, Config, Event, FenceSpec, Status, UsbDeframer,
                     decode_payload, e7, usb_downlink, usb_frame, usb_parse)

from .scenario import FenceRecord


class SimBackend:
    def __init__(self, sim, pasture, collar_ids: list[int], book, clock):
        self.sim, self.p, self.ids, self.book, self.clock = sim, pasture, collar_ids, book, clock
        self.index = {cid: i for i, cid in enumerate(collar_ids)}
        self.deframer = UsbDeframer()
        self.version = 0
        self.status: dict[int, Status] = {}
        self.events: Counter = Counter()
        self.uplinks = 0
        self.fences: dict[int, dict] = {}  # version -> {created, active_from, acks: {idx: (t, status)}}

    def send_config(self, cfg: Config):
        for cid in self.ids:
            self.sim.usb_write(usb_frame(usb_downlink(cid, DG_CONFIG, cfg.version, [(MT_CONFIG, cfg.encode())])))

    def submit(self, rings_local, zone_w: float, active_from: int) -> int:
        self.version += 1
        v = self.version
        rings = [[self.p.to_lonlat(x, y) for x, y in ring] for ring in rings_local]
        spec = FenceSpec(v, rings[0], rings[1:], zone_w, active_from,
                         origin=(e7(self.p.origin_lat), e7(self.p.origin_lon)))
        frames = spec.downlink_frames()
        for cid in self.ids:  # one write per collar: the radio's USB output buffer is small
            self.sim.usb_write(usb_frame(usb_downlink(cid, DG_FENCE, v, frames)))
        self.book.add(FenceRecord(v, rings_local, active_from, self.clock()))
        self.fences[v] = {"created": self.clock(), "active_from": active_from, "acks": {}}
        return v

    def poll(self):
        for msg in self.deframer.feed(self.sim.usb_read()):
            m = usb_parse(msg)
            if m["kind"] == "uplink":
                self.uplinks += 1
                body = decode_payload(m["type"], bytes.fromhex(m["payload"]))
                if isinstance(body, Status):
                    self.status[self.index[m["collar"]]] = body
                elif isinstance(body, Event):
                    self.events[body.name] += 1
            elif m["kind"] == "downlink_acked" and m["group"] == DG_FENCE:
                f = self.fences.get(m["tag"])
                if f is not None:
                    f["acks"].setdefault(self.index[m["collar"]], (self.clock(), m["status"]))

    def delivery(self) -> list[dict]:
        """Per fence: how many collars acked it, how long it took, and how many missed active_from."""
        now = self.clock()
        out = []
        for v, f in self.fences.items():
            ok = [t for t, s in f["acks"].values() if s == ACK_OK]
            lat = sorted(t - f["created"] for t in ok)
            # A newer fence replaces this one in the base radio, so only collars still waiting on the latest count.
            late = 0
            if f["active_from"] > f["created"]:  # "active now" fences have no deadline to miss
                late = sum(1 for t in ok if t > f["active_from"])
                if now > f["active_from"]:
                    late += len(self.ids) - len(ok)
            out.append({"version": v, "acked": len(ok), "of": len(self.ids), "missed_active_from": late,
                        "ack_median_s": lat[len(lat) // 2] if lat else None,
                        "ack_max_s": lat[-1] if lat else None})
        return out
