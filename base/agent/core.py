"""The base agent's logic, without any sockets: radio bytes in, durable records out, downlinks to the radio."""
from __future__ import annotations

import logging
import time

from opcodec import (ACK_OK, DL_STATUS_FULL, F_ACK_REQ, MT_EVENT, USB_CLEAR, UsbDeframer, usb_downlink,
                     usb_event_stored, usb_frame, usb_parse, usb_restore, usb_set_time)

log = logging.getLogger("base_agent")

# The radio reports its downlink counter every 256 frames, so the newest one we hold can be that far behind.
FC_MARGIN = 512
# Counters reserved at a time. The radio stops sending at the end of its range (F22); more is given well before.
FC_RANGE = 4096
FC_LOW = 1024


TIME_RESYNC_S = 3600  # re-send the time to the radio this often


class Agent:
    def __init__(self, store, radio_write, clock=time.time):
        """radio_write(bytes) sends to the base radio. It may drop data while the radio is away: everything that
        matters is sent again by radio_connected()."""
        self.store, self.write, self.clock = store, radio_write, clock
        self.deframer = UsbDeframer()
        self.on_stored = None  # called after new uplinks are committed
        self.base_status: dict = {}
        self.time_sent = 0.0  # clock() when the radio was last given the time

    def _send(self, msg: bytes):
        self.write(usb_frame(msg))

    def _send_time(self):
        self.time_sent = self.clock()
        self._send(usb_set_time(int(self.time_sent)))

    def _resync_time(self):
        """Hourly: the radio counts on its own crystal between syncs (Codex #92 F1); this bounds the drift."""
        if self.time_sent and self.clock() - self.time_sent >= TIME_RESYNC_S:
            self._send_time()

    def _send_downlink(self, collar: int, grp: int, d: dict):
        self._send(usb_downlink(collar, grp, d["tag"], [(t, bytes.fromhex(p)) for t, p in d["frames"]]))

    def radio_connected(self):
        """A radio appeared (first start, replug, or it restarted): give back counters and unfinished downlinks."""
        self.deframer = UsbDeframer()
        self._send_time()
        base_fc, collars = self.store.get("base_fc", 0), self.store.collar_counters()
        # Codex audit R1 (2026-12-02): restarting twice before the radio reported a newer counter gave the same
        # restore value twice, so two downlinks could share a nonce. Reserve a fresh range on disk first: each restore
        # starts past the last one, whatever the radio managed to report. Always, even on a brand-new store (Codex #63
        # R1): a stored downlink can go out before any counter was ever seen.
        start = max(base_fc + FC_MARGIN, self.store.get("base_fc_reserved", 0))
        with self.store:
            self.store.set("base_fc_reserved", start + FC_RANGE)
        for msg in usb_restore(start, collars, start + FC_RANGE):
            self._send(msg)
        for (collar, grp), d in self.store.downlinks().items():
            if not d["acked"]:
                self._send_downlink(collar, grp, d)

    def radio_bytes(self, data: bytes):
        msgs = self.deframer.feed(data)
        self._resync_time()
        if not msgs:
            return
        confirm = []
        stored = False
        more = 0  # a new counter ceiling to give the radio
        with self.store:  # one commit (one disk sync) per read
            for raw in msgs:
                try:
                    m = usb_parse(raw)
                except Exception:  # a bad message must not stop the link
                    log.exception("unreadable message from the radio: %s", raw.hex())
                    continue
                if m["kind"] == "uplink":
                    self.store.saw_collar(m["collar"], m["fc"])
                    if m["type"] == MT_EVENT and m["flags"] & F_ACK_REQ and len(m["payload"]) >= 16:
                        seq = int.from_bytes(bytes.fromhex(m["payload"])[6:8], "little")
                        confirm.append((m["collar"], seq))
                elif m["kind"] == "base_status":
                    self.base_status = m
                    self.store.set("base_fc", max(m["fc"], self.store.get("base_fc", 0)))  # a late one never lowers it
                    reserved = self.store.get("base_fc_reserved", 0)
                    if reserved and m["fc"] + FC_LOW >= reserved:
                        more = max(reserved, m["fc"]) + FC_RANGE
                        self.store.set("base_fc_reserved", more)
                elif m["kind"] == "downlink_acked":
                    self.store.mark_downlink(m["collar"], m["group"], m["tag"],
                                             acked=m["status"] == ACK_OK, full=m["status"] == DL_STATUS_FULL)
                else:
                    continue
                self.store.push(m)
                stored = True
        if more:  # on disk first, as at a restart
            for msg in usb_restore(0, [], more):
                self._send(msg)
        # Only now is it safe to let the radio ACK the collar.
        for collar, seq in confirm:
            self._send(usb_event_stored(collar, seq))
        if stored and self.on_stored:
            self.on_stored()

    def set_downlinks(self, state: dict):
        """The engine's full list of what each collar should have:
        {"blobs": {key: [[type, hex], ...]}, "items": [{"collar", "group", "tag", "blob"}]}."""
        have = self.store.downlinks()
        send, clear = [], []
        with self.store:
            wanted = set()
            for it in state["items"]:
                key = (int(it["collar"]), int(it["group"]))
                frames = [[int(t), str(p)] for t, p in state["blobs"][it["blob"]]]
                wanted.add(key)
                old = have.get(key)
                attempt = int(it.get("attempt", 0))  # F4: the engine asks for a re-send of the same fence
                if old and old["tag"] == it["tag"] and old["frames"] == frames and old["attempt"] == attempt:
                    continue
                self.store.put_downlink(*key, int(it["tag"]), frames, attempt)
                send.append((key, {"tag": int(it["tag"]), "frames": frames}))
            for key in set(have) - wanted:
                self.store.drop_downlink(*key)
                clear.append(key)
        for collar, grp in clear:
            self._send(bytes([USB_CLEAR]) + collar.to_bytes(4, "little") + bytes([grp]))
        for (collar, grp), d in send:
            self._send_downlink(collar, grp, d)

    def retry_full(self):
        """The radio said it had no room for these: offer them again."""
        for (collar, grp), d in self.store.downlinks().items():
            if d["full"] and not d["acked"]:
                self._send_downlink(collar, grp, d)

    def stats(self) -> dict:
        d = self.store.downlinks().values()
        return {"backlog": self.store.backlog(), "dropped": self.store.dropped(), "bad_usb_frames": self.deframer.bad,
                "downlinks_waiting": sum(not x["acked"] for x in d), "base_status": self.base_status}
