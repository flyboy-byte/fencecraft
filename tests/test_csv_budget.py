import asyncio
from threading import BoundedSemaphore

import pytest
from starlette.requests import ClientDisconnect

from engine.exports import RanchCSV


@pytest.mark.parametrize("asgi_version", ["2.3", "2.4"])
def test_busy_download_and_disconnect_leave_export_slots_reusable(asgi_version):
    async def exercise():
        slots = BoundedSemaphore(1)
        streaming = asyncio.Event()
        disconnect = asyncio.Event()
        closed = []

        def rows():
            try:
                yield "col\nexample\n"
            finally:
                closed.append(True)

        async def receive_nothing():
            await asyncio.Future()

        async def receive():
            if asgi_version == "2.3":
                await disconnect.wait()
                return {"type": "http.disconnect"}
            await receive_nothing()

        async def slow_send(message):
            if message["type"] == "http.response.body":
                streaming.set()
                if asgi_version == "2.3":
                    await receive_nothing()
                else:
                    await disconnect.wait()
                    raise OSError("client disconnected")

        scope = {"type": "http", "asgi": {"spec_version": asgi_version}}
        task = asyncio.create_task(RanchCSV("slow.csv", rows(), slots)(scope, receive, slow_send))
        await asyncio.wait_for(streaming.wait(), timeout=2)
        sent = []

        async def send(message):
            sent.append(message)

        await RanchCSV("busy.csv", rows(), slots)(scope, receive, send)
        assert sent[0]["status"] == 503
        assert (b"retry-after", b"5") in sent[0]["headers"]
        disconnect.set()
        if asgi_version == "2.3":
            await asyncio.wait_for(task, timeout=2)
        else:
            with pytest.raises((ClientDisconnect, OSError)):
                await asyncio.wait_for(task, timeout=2)
        assert closed == [True]

        sent.clear()
        await RanchCSV("retry.csv", rows(), slots)(scope, receive_nothing, send)
        assert sent[0]["status"] == 200
        assert closed == [True, True]

    asyncio.run(exercise())
