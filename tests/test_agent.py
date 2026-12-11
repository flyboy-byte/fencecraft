"""The base agent: nothing is confirmed to the radio before it is on disk, and a radio that restarts gets back what it
lost."""
from __future__ import annotations

import asyncio
import os
import struct

from base_agent.core import FC_LOW, FC_MARGIN, FC_RANGE, Agent
from base_agent.radio import open_link
from base_agent.store import Store
from opcodec import (DL_STATUS_FULL, F_ACK_REQ, MT_EVENT, USB_BASE_STATUS, USB_CLEAR, USB_DOWNLINK,
                     USB_DOWNLINK_ACKED, USB_EVENT_STORED, USB_RESTORE, USB_SET_TIME, USB_UPLINK, UsbDeframer,
                     usb_frame)


def uplink(collar, seq, fc, mtype=MT_EVENT, flags=F_ACK_REQ):
    payload = struct.pack("<IBBHii", 1_780_000_000, 3, 1, seq, 340000000, -1069000000)
    return usb_frame(struct.pack("<BIIBBIhbBB", USB_UPLINK, 1_780_000_001, collar, mtype, flags, fc, -90, 20, 0,
                                 len(payload)) + payload)


def make(path):
    sent = []
    deframe = UsbDeframer()
    store = Store(str(path))
    agent = Agent(store, lambda b: sent.extend(deframe.feed(b)), clock=lambda: 1_780_000_000)
    return store, agent, sent


def test_event_is_on_disk_before_it_is_confirmed(tmp_path):
    store, agent, sent = make(tmp_path / "a.db")
    other = Store(str(tmp_path / "a.db"))  # a second connection sees only committed data
    seen_at_confirm = []
    agent.write = lambda b: seen_at_confirm.append(other.backlog())
    agent.radio_bytes(uplink(1000, 7, 50))
    assert seen_at_confirm == [1]


def test_confirm_and_survive_restart(tmp_path):
    store, agent, sent = make(tmp_path / "a.db")
    agent.radio_bytes(uplink(1000, 7, 50) + uplink(1001, 9, 60, flags=0))
    assert [m[0] for m in sent] == [USB_EVENT_STORED]
    assert struct.unpack("<IH", sent[0][1:7]) == (1000, 7)
    agent.radio_bytes(usb_frame(struct.pack("<BIIIIIII", USB_BASE_STATUS, 1, 2, 0, 0, 3, 0, 768)))
    seqs = [s for s, _ in store.peek()]
    first_id = store.get("store_id")
    store.close()

    store, agent, sent = make(tmp_path / "a.db")  # the agent restarts
    assert [s for s, _ in store.peek()] == seqs and store.get("store_id") == first_id
    agent.radio_connected()
    assert [m[0] for m in sent] == [USB_SET_TIME, USB_RESTORE]
    _, base_fc, n = struct.unpack("<BIB", sent[1][:6])
    assert base_fc == 768 + FC_MARGIN and n == 2
    assert struct.unpack("<IIII", sent[1][6:-4]) == (1000, 50, 1001, 60)
    store.delete_through(seqs[-1])
    store.push({"x": 1})
    assert store.peek()[0][0] > seqs[-1]  # numbers are never reused


def test_the_radio_gets_more_counters_before_it_runs_out(tmp_path):
    """F22: the restore gives a ceiling; near it the Pi reserves the next range on disk, then tells the radio."""
    store, agent, sent = make(tmp_path / "a.db")
    agent.radio_connected()
    ceiling = struct.unpack("<I", sent[-1][-4:])[0]
    assert ceiling == FC_MARGIN + FC_RANGE and store.get("base_fc_reserved") == ceiling
    sent.clear()
    status = lambda fc: usb_frame(struct.pack("<BIIIIIII", USB_BASE_STATUS, 1, 2, 0, 0, 3, 0, fc))  # noqa: E731
    agent.radio_bytes(status(ceiling - FC_LOW - 10))  # plenty left: nothing
    assert not [m for m in sent if m[0] == USB_RESTORE]
    agent.radio_bytes(status(ceiling - FC_LOW + 1))
    more = [m for m in sent if m[0] == USB_RESTORE]
    assert len(more) == 1 and struct.unpack("<I", more[0][-4:])[0] == ceiling + FC_RANGE
    assert struct.unpack("<B", more[0][5:6])[0] == 0  # no collar counters: it only raises the ceiling
    assert store.get("base_fc_reserved") == ceiling + FC_RANGE


def test_downlinks_follow_the_engine(tmp_path):
    store, agent, sent = make(tmp_path / "a.db")
    state = {"blobs": {"f1": [[0x10, "aabb"], [0x11, "cc"]]},
             "items": [{"collar": 1000, "group": 0, "tag": 1, "blob": "f1"},
                       {"collar": 1001, "group": 0, "tag": 1, "blob": "f1"}]}
    agent.set_downlinks(state)
    assert [m[0] for m in sent] == [USB_DOWNLINK] * 2
    sent.clear()
    agent.set_downlinks(state)  # nothing new
    assert not sent
    agent.radio_bytes(usb_frame(struct.pack("<BIBHB", USB_DOWNLINK_ACKED, 1000, 0, 1, 0)))
    agent.radio_bytes(usb_frame(struct.pack("<BIBHB", USB_DOWNLINK_ACKED, 1001, 0, 1, DL_STATUS_FULL)))
    agent.retry_full()
    assert [struct.unpack("<I", m[1:5])[0] for m in sent] == [1001]
    sent.clear()
    agent.radio_connected()  # only what the collar hasn't answered goes again
    assert [struct.unpack("<I", m[1:5])[0] for m in sent if m[0] == USB_DOWNLINK] == [1001]
    sent.clear()
    agent.set_downlinks({"blobs": state["blobs"], "items": state["items"][:1]})
    assert [m[0] for m in sent] == [USB_CLEAR]


def test_serial_port(tmp_path):
    async def go():
        primary, secondary = os.openpty()
        link = await open_link(os.ttyname(secondary))
        os.write(primary, b"\x01\x00\xff\r\n")
        assert await asyncio.wait_for(link.read(), 5) == b"\x01\x00\xff\r\n"  # raw: nothing translated
        link.write(b"\x02\x00\n")
        await asyncio.sleep(0.1)
        assert os.read(primary, 100) == b"\x02\x00\n"
        link.close()
        os.close(primary)
        os.close(secondary)

    asyncio.run(go())


def test_back_to_back_restarts_never_restore_the_same_counter(tmp_path):
    """Codex audit R1 (2026-12-02): two restarts with no newer BASE_STATUS between them gave the radio the same
    starting counter, so two downlinks could share a nonce."""
    store, agent, sent = make(tmp_path / "a.db")
    agent.radio_bytes(usb_frame(struct.pack("<BIIIIIII", USB_BASE_STATUS, 1, 2, 0, 0, 3, 0, 768)))
    starts = []
    for _ in range(3):
        store.close()
        store, agent, sent = make(tmp_path / "a.db")
        agent.radio_connected()
        restore = next(m for m in sent if m[0] == USB_RESTORE)
        starts.append(struct.unpack("<I", restore[1:5])[0])
    assert starts[0] == 768 + FC_MARGIN and starts == sorted(set(starts))
    assert all(b - a >= FC_MARGIN for a, b in zip(starts, starts[1:]))
    agent.radio_bytes(usb_frame(struct.pack("<BIIIIIII", USB_BASE_STATUS, 1, 2, 0, 0, 3, 0, 256)))  # a late, lower one
    assert store.get("base_fc") == 768


def test_a_brand_new_base_reserves_a_counter_range_too(tmp_path):
    """Codex #63 R1: with no base counter and no collar counters yet, a stored downlink went out with no reservation,
    so two fresh starts could both begin the radio's counter at the same place."""
    store, agent, sent = make(tmp_path / "a.db")
    store.put_downlink(42, 1, 3, [[0x12, "00"]])
    starts = []
    for _ in range(2):
        agent.radio_connected()
        restore = next(m for m in sent if m[0] == USB_RESTORE)
        starts.append(struct.unpack("<I", restore[1:5])[0])
        sent.clear()
        store.close()
        store, agent, sent = make(tmp_path / "a.db")
    assert starts[1] - starts[0] >= FC_MARGIN


def test_a_full_outbox_drops_the_oldest_reports_and_keeps_events_and_acks(tmp_path):
    """O9: an engine down for weeks can't fill the Pi's card; the welfare record and fence acks stay."""
    store = Store(str(tmp_path / "a.db"))
    store.cap = 100
    with store:
        for i in range(150):
            kind = "event" if i % 5 == 0 else "ack" if i % 7 == 0 else "status"
            msg = ({"kind": "uplink", "type": MT_EVENT, "i": i} if kind == "event" else
                   {"kind": "downlink_acked", "i": i} if kind == "ack" else {"kind": "uplink", "type": 1, "i": i})
            store.push(msg)
        gone = store.trim()
    left = [m for _, m in store.peek(1000)]
    assert len(left) == 90 and gone == 60 and store.dropped() == 60
    kept = {m["i"] for m in left}
    assert all(i in kept for i in range(150) if i % 5 == 0 or i % 7 == 0)  # every event and ack
    assert min(m["i"] for m in left if m["kind"] == "uplink" and m["type"] == 1) > 60  # the oldest reports went first
    store.close()
    assert Store(str(tmp_path / "a.db")).dropped() == 60  # the count survives a restart


def test_time_is_resent_hourly(tmp_path):
    """Codex #92 F1: the radio counts on its own clock between syncs; the agent re-sends the time each hour."""
    store, agent, sent = make(tmp_path / "a.db")
    now = [1_780_000_000]
    agent.clock = lambda: now[0]
    agent.radio_connected()
    times = lambda: [m for m in sent if m[0] == USB_SET_TIME]
    assert len(times()) == 1
    now[0] += 1800
    agent.radio_bytes(uplink(1000, 7, 50))
    assert len(times()) == 1
    now[0] += 1800
    agent.radio_bytes(uplink(1000, 8, 51))
    assert [struct.unpack_from("<I", m, 1)[0] for m in times()] == [1_780_000_000, 1_780_003_600]


def test_fresh_events_behind_a_backlog_can_go_early(tmp_path):
    """Codex #95: an escape queued behind days of reports is offered ahead, newest first, and stays queued in order."""
    store = Store(str(tmp_path / "a.db"))
    with store:
        for i in range(20):
            store.push({"kind": "uplink", "type": MT_EVENT if i in (3, 15, 18) else 1, "i": i})
    first = store.peek(10)
    early = store.events_after(first[-1][0])
    assert [m["i"] for _, m in early] == [18, 15]  # only what's behind the batch, newest first
    assert store.backlog() == 20  # nothing taken out of order
    store.close()
