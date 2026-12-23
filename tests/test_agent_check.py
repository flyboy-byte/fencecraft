"""op-base-agent --check names the fault and its fix (base/agent/check.py)."""
import asyncio
import os
import threading
import time
from email.utils import formatdate

import httpx
import pytest

from base_agent import check
from opcodec import USB_PING, USB_PONG, UsbDeframer, usb_frame


def ask(answer):
    """Run the radio check against a pretend USB port; answer(bytes) says what the board sends back."""
    primary, secondary = os.openpty()
    stop = threading.Event()

    def board():
        os.set_blocking(primary, False)
        while not stop.is_set():
            try:
                data = os.read(primary, 200)
            except BlockingIOError:
                time.sleep(0.01)
                continue
            except OSError:
                return
            if reply := answer(data):
                os.write(primary, reply)

    t = threading.Thread(target=board, daemon=True)
    t.start()
    try:
        return asyncio.run(check.radio(os.ttyname(secondary), wait_s=0.5))
    finally:
        stop.set()
        t.join()
        os.close(primary)
        os.close(secondary)


def test_radio_ready_unpaired_wrong_board_and_silent():
    d = UsbDeframer()
    ok, text = ask(lambda b: usb_frame(bytes([USB_PONG])) if any(m[0] == USB_PING for m in d.feed(b) if m) else None)
    assert ok and "set up as a base" in text
    say = lambda role: lambda b: f"fc1 {role} wio_tracker_l1 ready 0\r\n".encode() if b"identify" in b else None  # noqa: E731
    ok, text = ask(say("base"))
    assert not ok and "isn't set up yet" in text
    ok, text = ask(say("collar"))
    assert not ok and "collar firmware" in text
    ok, text = ask(lambda b: None)
    assert not ok and "nothing answers" in text
    ok, text = asyncio.run(check.radio("/dev/no-such-radio"))
    assert not ok and "data cable" in text


@pytest.mark.parametrize("handler, good, says", [
    (lambda r: httpx.Response(200, json={"ok": True, "items": [{"collar": 1000}, {"collar": 1000}]}), True, "1 collar with"),
    (lambda r: httpx.Response(200, json={"ok": True}) if r.url.path == "/healthz" else httpx.Response(401), False, "refused the token"),
    (lambda r: httpx.Response(301, headers={"location": "https://ranch.example.com/healthz"}), False, "https"),
    (lambda r: httpx.Response(200, text="Welcome to nginx"), False, "not like a Fencecraft engine"),
    (lambda r: httpx.Response(200, json={"ok": True, "items": []}, headers={"date": formatdate(time.time() - 7200, usegmt=True)}), False, "120 min ahead"),
])
def test_engine_faults(handler, good, says):
    out = asyncio.run(check.engine("http://ranch.example.com", "t" * 20, httpx.MockTransport(handler)))
    assert all(ok for ok, _ in out) == good and any(says in text for _, text in out), out


def test_engine_unreachable():
    def down(request):
        raise httpx.ConnectError("no route")
    assert "Can't reach" in asyncio.run(check.engine("http://ranch.example.com", "t", httpx.MockTransport(down)))[0][1]
