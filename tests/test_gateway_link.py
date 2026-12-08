"""An off-the-shelf LoRa gateway as the base (base/agent/gateway.py): this test plays the gateway's packet forwarder
(Semtech UDP v2) against the real base-radio logic in libopbase.so. A collar's event goes in on the gateway's clock; the
agent sees it decrypted, says it is stored, and the ACK goes back to the gateway timed for the collar's window."""
import asyncio
import base64
import json
import socket
import struct

import pytest

from opcodec import F_ACK_REQ, UsbDeframer, usb_event_stored, usb_parse

gw = pytest.importorskip("base_agent.gateway")
try:
    gw.find_lib()
except FileNotFoundError:
    pytest.skip("libopbase.so not built", allow_module_level=True)

KEY, NET, BASE, COW = bytes(range(16)), 0x4F50, 1, 1000
MT_EVENT, MT_ACK = 0x03, 0x04


def sealed_event(core, fc, seq):
    payload = struct.pack("<IBBHii", 1765000000, 1, 0, seq, 351000000, -1018000000)  # ESCAPE, seq
    out = (gw.ctypes.c_uint8 * 64)()
    n = core.L.opbase_seal_as_collar(gw.buf(KEY), NET, COW, BASE, MT_EVENT, F_ACK_REQ, fc, gw.buf(payload),
                                     len(payload), out)
    return bytes(out[:n])


def test_the_gateway_clock_unwraps():
    core = gw.BaseCore(NET, BASE, KEY)
    try:
        assert core.clock_ms(4_294_000_000) == 4_294_000
        assert core.clock_ms(1_000_000) == (gw.WRAP + 1_000_000) // 1000  # wrapped past 2^32 us
    finally:
        core.close()


def test_an_event_through_a_gateway_is_acked_in_the_collars_window(tmp_path, monkeypatch):
    (tmp_path / "ranch.key").write_bytes(KEY)
    monkeypatch.setenv("OP_RANCH_KEY_FILE", str(tmp_path / "ranch.key"))
    monkeypatch.setenv("OP_NET", "4F50")
    monkeypatch.setenv("OP_BASE_ID", "1")

    async def run():
        link = await gw.open_gateway("udp://127.0.0.1:0")
        port = link.transport.get_extra_info("sockname")[1]
        fwd = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        fwd.settimeout(3)
        eui = bytes(8)
        try:
            fwd.sendto(b"\x02\x00\x01\x02" + eui, ("127.0.0.1", port))  # PULL_DATA
            await asyncio.sleep(0.05)
            assert fwd.recv(64) == b"\x02\x00\x01\x04"  # PULL_ACK
            tmst = 5_000_000
            frame = sealed_event(link.core, fc=7, seq=42)
            rx = {"rxpk": [{"tmst": tmst, "freq": 915.0, "stat": 1, "modu": "LORA", "datr": "SF9BW500", "rssi": -97,
                            "lsnr": 6.5, "size": len(frame), "data": base64.b64encode(frame).decode()}]}
            fwd.sendto(b"\x02\x00\x02\x00" + eui + json.dumps(rx).encode(), ("127.0.0.1", port))
            await asyncio.sleep(0.05)
            assert fwd.recv(64) == b"\x02\x00\x02\x01"  # PUSH_ACK

            msgs = UsbDeframer().feed(await asyncio.wait_for(link.read(), 1))
            up = [usb_parse(m) for m in msgs]
            up = [m for m in up if m["kind"] == "uplink"]
            assert up and up[0]["collar"] == COW and up[0]["type"] == MT_EVENT and up[0]["fc"] == 7

            link.write(__import__("opcodec").usb_frame(usb_event_stored(COW, 42)))  # the agent: it's on disk
            loop = asyncio.get_running_loop()
            d = await loop.run_in_executor(None, fwd.recv, 2048)  # PULL_RESP, ~0.77 s later
            assert d[3] == 0x03
            tx = json.loads(d[4:])["txpk"]
            assert tx["tmst"] == tmst + 1_020_000 and not tx["imme"] and tx["datr"] == "SF9BW500"
            down = base64.b64decode(tx["data"])
            payload = (gw.ctypes.c_uint8 * 64)()
            n = link.core.L.opbase_open_as_collar(gw.buf(KEY), COW, gw.buf(down), len(down), 1, payload)
            assert n > 0, "the collar could not open the base's reply"
            assert down[1] == MT_ACK  # header byte 1 is the type (proto.cpp header_write)
        finally:
            fwd.close()
            link.close()

    asyncio.run(run())
