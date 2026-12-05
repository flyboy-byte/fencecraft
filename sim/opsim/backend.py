"""A small stand-in for the backend: talks the base radio's USB protocol like the real base agent will.

It queues fences and config per collar, decodes uplinks and tracks fence acks. The real base agent + engine replace it
(sim/docs/simulator.md §8 step 4); the runner only needs `poll()` and `submit()`.
"""
from __future__ import annotations

from collections import Counter

from opcodec import (ACK_OK, DG_CONFIG, DG_FENCE, DL_STATUS_FULL, F_ACK_REQ, usb_event_stored, usb_restore, MT_CONFIG, Config, Event, FenceSpec, Status, UsbDeframer,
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
        n = len(collar_ids)
        self.last_rx = [clock()] * n  # base receive time of each collar's latest report
        self.max_gap = [0] * n
        self.reported: list[int] = [0] * n  # fence version each collar last said it is running
        self.latency: dict[str, list[int]] = {}  # event name -> seconds from the collar's clock to the base
        self.seen: set = set()
        self.duplicates = self.untimed = 0
        self.refused = 0
        # What the Pi keeps for a restarted base radio (protocol: USB_RESTORE).
        self.last_fc: dict[int, int] = {}
        self.base_fc = 0
        self.queued: dict[tuple[int, int], bytes] = {}  # (collar, group) -> latest downlink, dropped once acked
        self.on_event = None  # called with (rx_time, collar index, Event) for each new event

    def refit(self, i: int, new_id: int, now: int):
        """Cow i wears a spare collar `new_id` now (O59). The old id is forgotten: its late radio traffic is ignored.
        The stand-in owner sends the spare the latest fence and settings; with an engine, the engine does (BridgeBackend)."""
        old = next((cid for cid, k in self.index.items() if k == i), None)
        self.ids[i] = new_id
        self.index = {cid: k for k, cid in enumerate(self.ids)}
        self.reported[i] = 0
        self.status.pop(i, None)
        self.last_rx[i] = now
        for v in self.fences.values():
            v["acks"].pop(i, None)
        for key in [k for k in self.queued if k[0] == old]:
            msg = self.queued.pop(key)
            self.resend_to(new_id, key[1], msg)

    def resend_to(self, cid: int, group: int, msg: bytes):
        """The same downlink, addressed to another collar (bytes 1-4: the collar id, little-endian)."""
        msg = msg[:1] + cid.to_bytes(4, "little") + msg[5:]
        self.queued[(cid, group)] = msg
        self.sim.usb_write(usb_frame(msg))

    def send_config(self, cfg: Config):
        for cid in self.ids:
            msg = usb_downlink(cid, DG_CONFIG, cfg.version, [(MT_CONFIG, cfg.encode())])
            self.queued[(cid, DG_CONFIG)] = msg
            self.sim.usb_write(usb_frame(msg))

    map_water: list[tuple[float, float]] | None = None  # [lon, lat] of water drawn on the ranch map, if any

    def mark_water(self, water: list[tuple[float, float]], *, land=None):
        """Troughs as [lon, lat], for a ranch app's map. The stand-in has no map."""

    def base_restarted(self):
        """The base radio lost its memory: give back its counters and re-queue the latest fence and config."""
        margin = 2 * 256  # the radio reports its counter every 256 downlinks
        for msg in usb_restore(self.base_fc + margin, sorted(self.last_fc.items())):
            self.sim.usb_write(usb_frame(msg))
        for msg in self.queued.values():
            self.sim.usb_write(usb_frame(msg))

    def submit(self, rings_local, zone_w: float, active_from: int) -> int:
        self.version += 1
        v = self.version
        rings = [[self.p.to_lonlat(x, y) for x, y in ring] for ring in rings_local]
        spec = FenceSpec(v, rings[0], rings[1:], zone_w, active_from,
                         origin=(e7(self.p.origin_lat), e7(self.p.origin_lon)))
        frames = spec.downlink_frames()
        for cid in self.ids:  # one write per collar: the radio's USB output buffer is small
            msg = usb_downlink(cid, DG_FENCE, v, frames)
            self.queued[(cid, DG_FENCE)] = msg
            self.sim.usb_write(usb_frame(msg))
        self.book.add(FenceRecord(v, rings_local, active_from, self.clock()))
        self.fences[v] = {"created": self.clock(), "active_from": active_from, "acks": {}}
        return v

    def poll(self):
        for msg in self.deframer.feed(self.sim.usb_read()):
            self.radio_message(usb_parse(msg))

    def confirm(self, collar: int, seq: int):
        """Stored (here: in memory) -> the radio may ACK the event."""
        self.sim.usb_write(usb_frame(usb_event_stored(collar, seq)))

    def radio_message(self, m: dict):
        if m["kind"] == "uplink":
            self.uplinks += 1
            body = decode_payload(m["type"], bytes.fromhex(m["payload"]))
            i = self.index.get(m["collar"])
            if i is None:  # a collar replaced by a spare (O59)
                return
            self.last_fc[m["collar"]] = m["fc"]
            self.max_gap[i] = max(self.max_gap[i], m["rx_time"] - self.last_rx[i])
            self.last_rx[i] = m["rx_time"]
            if isinstance(body, Status):
                self.status[i] = body
                self.reported[i] = body.fence_version
            elif isinstance(body, Event):
                if m["flags"] & F_ACK_REQ:
                    self.confirm(m["collar"], body.seq)
                key = (i, body.seq, body.code)  # seq is unique per collar across reboots (starts from the boot fc)
                if key in self.seen:  # a resend after a lost ACK: one event
                    self.duplicates += 1
                    return
                self.seen.add(key)
                self.events[body.name] += 1
                if self.on_event:
                    self.on_event(m["rx_time"], i, body)
                if body.time_s:
                    self.latency.setdefault(body.name, []).append(m["rx_time"] - body.time_s)
                else:
                    self.untimed += 1
                if body.name == "FENCE_ACTIVE" and body.value == 0:  # off fence (#106): none
                    self.reported[i] = 0
                elif body.name == "FENCE_ACTIVE":
                    newer = [v for v in self.fences if v & 0xFF == body.value]
                    if newer:
                        self.reported[i] = max(newer)
        elif m["kind"] == "base_status":
            self.base_fc = max(self.base_fc, m["fc"])
        elif m["kind"] == "downlink_acked" and m["status"] == DL_STATUS_FULL:
            self.refused += 1
        elif m["kind"] == "downlink_acked" and m["group"] == DG_FENCE:
            f = self.fences.get(m["tag"])
            self.queued.pop((m["collar"], DG_FENCE), None)
            if f is not None:
                if m["collar"] in self.index:  # not from a collar replaced by a spare since
                    f["acks"].setdefault(self.index[m["collar"]], (self.clock(), m["status"]))

    def fence_state(self) -> dict:
        """What an operator can know about the latest fence: confirmed running, stored but not confirmed, or nothing."""
        v = self.version
        acks = self.fences[v]["acks"] if v else {}
        active = {i for i, r in enumerate(self.reported) if r == v}
        staged = {i for i, (_, s) in acks.items() if s == ACK_OK} - active
        return {"version": v, "active": len(active), "staged": len(staged),
                "unconfirmed": len(self.ids) - len(active) - len(staged)}

    def reporting(self) -> dict:
        now = self.clock()
        gaps = sorted(max(g, now - last) for g, last in zip(self.max_gap, self.last_rx))
        lat = {}
        for name, v in self.latency.items():
            v = sorted(v)
            lat[name] = {"n": len(v), "median_s": v[len(v) // 2], "p95_s": v[int(0.95 * (len(v) - 1))], "max_s": v[-1]}
        return {"longest_silence_s": {"median_collar": gaps[len(gaps) // 2], "worst_collar": gaps[-1]},
                "event_latency": lat, "duplicate_events": self.duplicates, "events_without_time": self.untimed,
                "downlinks_refused_full": self.refused}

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
