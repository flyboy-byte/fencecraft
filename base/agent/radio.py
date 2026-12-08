"""Open the base radio: a serial port (/dev/ttyACM0), the simulator's TCP port (tcp://host:port), or an off-the-shelf
LoRa gateway's packet forwarder (udp://0.0.0.0:1700, see gateway.py)."""
from __future__ import annotations

import asyncio
import os
import termios
import tty


class Link:
    def __init__(self, reader: asyncio.StreamReader, write, close):
        self.reader, self.write, self.close = reader, write, close

    async def read(self) -> bytes:
        return await self.reader.read(65536)  # b"" when the radio is gone


async def open_link(url: str) -> Link:
    if url.startswith("udp://"):
        from .gateway import open_gateway
        return await open_gateway(url)
    if url.startswith("tcp://"):
        host, port = url[6:].rsplit(":", 1)
        reader, writer = await asyncio.open_connection(host, int(port))

        def write(data: bytes):
            if not writer.is_closing():
                writer.write(data)

        return Link(reader, write, writer.close)
    loop = asyncio.get_running_loop()
    fd = os.open(url, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        if os.isatty(fd):
            tty.setraw(fd, termios.TCSANOW)
            attrs = termios.tcgetattr(fd)
            attrs[4] = attrs[5] = termios.B115200  # ignored by a USB CDC port, needed by a UART bridge
            termios.tcsetattr(fd, termios.TCSANOW, attrs)
        reader = asyncio.StreamReader()
        rfile = os.fdopen(fd, "rb", buffering=0)
        wfile = os.fdopen(os.dup(fd), "wb", buffering=0)
        rt, _ = await loop.connect_read_pipe(lambda: asyncio.StreamReaderProtocol(reader), rfile)
        wt, _ = await loop.connect_write_pipe(asyncio.Protocol, wfile)
    except BaseException:
        os.close(fd)
        raise

    def write(data: bytes):
        if not wt.is_closing():
            wt.write(data)

    def close():
        rt.close()
        wt.close()

    return Link(reader, write, close)
