"""op-base-agent --check: is this base ready? Tests the radio and the way to the engine, and says what to do about each
fault. It changes nothing: the radio gets a ping (or, if it was never set up, "identify"), the engine two reads."""
from __future__ import annotations

import asyncio
import grp
import os
import re
import time
from email.utils import mktime_tz, parsedate_tz

import httpx

from opcodec import USB_PING, USB_PONG, UsbDeframer, usb_frame

from .radio import open_link

CLOCK_SKEW_S = 120


async def _listen(link, seconds, seen):
    """Everything the radio says for a while; stops early when seen() has what it needs."""
    end = time.monotonic() + seconds
    while (left := end - time.monotonic()) > 0:
        try:
            data = await asyncio.wait_for(link.read(), left)
        except asyncio.TimeoutError:
            return False
        if not data:
            return False
        if seen(data):
            return True
    return False


async def radio(url: str, wait_s: float = 3.0) -> tuple[bool, str]:
    if "://" not in url and not os.path.exists(url):
        return False, (f"No radio at {url}. Plug it in with a data cable (some only charge), then look in /dev/serial/by-id/ "
                       "for its name and set OP_RADIO, or OP_RADIO_DEVICE with Docker.")
    try:
        link = await open_link(url)
    except PermissionError:
        try:
            gid = os.stat(url).st_gid  # dialout on Debian and a Pi, uucp on Arch
            group = grp.getgrgid(gid).gr_name
        except (OSError, KeyError):
            gid, group = 20, "dialout"
        return False, (f"Not allowed to open {url}. Add this user to the port's group (sudo usermod -aG {group} $USER, then log in "
                       f"again), or set OP_SERIAL_GID={gid} with Docker.")
    except Exception as e:  # termios.error is not an OSError
        return False, f"Can't open the radio at {url}: {e}"
    if url.startswith("udp://"):
        link.close()
        return True, f"Listening for a LoRa gateway on {url}. Point its packet forwarder here."
    try:
        deframer, text = UsbDeframer(), bytearray()

        def framed(data):
            text.extend(data)
            return any(m[0] == USB_PONG for m in deframer.feed(data) if m)

        link.write(usb_frame(bytes([USB_PING])))
        if await _listen(link, wait_s, framed):
            return True, "Radio answered. It is set up as a base."

        def named(data):
            text.extend(data)
            return re.search(rb"fc1 (collar|base) (\S+) (ready|busy)", bytes(text)) is not None

        link.write(b"\ridentify\r")
        if await _listen(link, wait_s, named):
            role, board, state = (x.decode() for x in re.search(rb"fc1 (collar|base) (\S+) (ready|busy)", bytes(text)).groups())
            if role == "collar":
                return False, f"That board ({board}) has collar firmware. Plug in the base radio instead."
            return False, f"The base radio ({board}) isn't set up yet. Pair it once: tools/bench-pair.md."
        return False, ("The port opens but nothing answers. Is it the base radio, with base firmware? Is another program using it "
                       "(a running base agent, a serial terminal)? Stop that first, then unplug the radio and plug it back in.")
    finally:
        link.close()


async def engine(url: str, token: str, transport=None) -> list[tuple[bool, str]]:
    async with httpx.AsyncClient(base_url=url, timeout=15, transport=transport) as client:
        try:
            r = await client.get("/healthz")
        except httpx.InvalidURL as e:
            return [(False, f"OP_ENGINE_URL isn't a web address: {e}")]
        except httpx.HTTPError as e:
            return [(False, f"Can't reach {url}: {e or type(e).__name__}. Check the internet here, then the address (OP_ENGINE_URL).")]
        if r.is_redirect:
            return [(False, f"{url} sends you to {r.headers.get('location')}. Use that address (usually https) in OP_ENGINE_URL.")]
        if r.status_code != 200 or "ok" not in r.text:
            return [(False, f"{url} answered {r.status_code}, but not like a Fencecraft engine. Check the address.")]
        out = [(True, f"Engine reached at {url}.")]
        try:
            skew = time.time() - mktime_tz(parsedate_tz(r.headers["date"]))
            if abs(skew) > CLOCK_SKEW_S:
                out.append((False, f"This computer's clock is {abs(skew) / 60:.0f} min {'ahead' if skew > 0 else 'behind'}. Turn on network "
                                   "time (sudo timedatectl set-ntp true): the collars get their time from here."))
        except (KeyError, ValueError, TypeError):
            pass
        try:
            r = await client.get("/api/agent/downlinks", headers={"Authorization": f"Bearer {token}"})
        except httpx.HTTPError as e:
            return out + [(False, f"The engine stopped answering: {e or type(e).__name__}")]
        if r.status_code == 200:
            n = len({i["collar"] for i in r.json().get("items", [])})
            return out + [(True, f"Token accepted. {n} collar{'' if n == 1 else 's'} with something waiting to be sent.")]
        if r.status_code == 503:
            return out + [(True, "Token accepted. The ranch was restored from a backup and is waiting for its owner to send the herd a fence.")]
        why = {401: "The engine refused the token. Copy OP_AGENT_TOKEN from the engine's .env, with no spaces or quotes.",
               403: "The token is for another base station. Check OP_EXTRA_BASES on the engine."}
        return out + [(False, why.get(r.status_code, f"The engine answered {r.status_code} to the token."))]


async def run(radio_url: str, engine_url: str, token: str | None) -> int:
    results = [await radio(radio_url)]
    results += await engine(engine_url, token) if token else [(False, "OP_AGENT_TOKEN isn't set. Copy it from the engine's .env.")]
    for ok, text in results:
        print(("OK    " if ok else "FIX   ") + text)
    good = all(ok for ok, _ in results)
    print("Ready. Start the base agent." if good else "Not ready: fix the lines marked FIX, then run this again.")
    return 0 if good else 1
