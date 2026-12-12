"""Exercise the actual durable base outbox and upload retry against the engine database."""
import asyncio
import json
import struct
from types import SimpleNamespace

import httpx

from base_agent.main import Runner
from opcodec import USB_EVENT_STORED, USB_UPLINK, UsbDeframer, usb_frame
from test_engine import T0, Feed, app  # noqa: F401


def radio_frame(message):
    payload = bytes.fromhex(message['payload'])
    return usb_frame(struct.pack('<BIIBBIhbBB', USB_UPLINK, message['rx_time'], message['collar'],
                                message['type'], message['flags'], message['fc'], message['rssi'],
                                round(message['snr'] * 4), message['via'], len(payload)) + payload)


def test_base_restart_and_lost_engine_reply_do_not_lose_or_duplicate_records(app, tmp_path, monkeypatch):
    async def exercise():
        args = SimpleNamespace(db=str(tmp_path / 'base.db'), token='agent-token-123', engine='http://ranch')
        first = Runner(args)
        on_wire = []
        first.link = SimpleNamespace(write=on_wire.append)
        feed = Feed(None)
        messages = [feed.status(1000, T0), feed.status(1000, T0 + 60, audio=3),
                    feed.event(1000, T0 + 70, 3, 1)]
        first.agent.radio_bytes(b''.join(radio_frame(m) for m in messages))
        # The real core confirmed the event after committing it, before any internet connection exists.
        decoded = UsbDeframer().feed(b''.join(on_wire))
        assert [m[0] for m in decoded] == [USB_EVENT_STORED]
        original = first.store.peek()
        assert len(original) == len(messages)
        store_id = first.store.get('store_id')
        offline_seen = asyncio.Event()
        offline_hold = asyncio.Event()
        lost_reply_seen = asyncio.Event()
        retry_allowed = asyncio.Event()
        attempts = []
        online = False
        client_class = httpx.AsyncClient
        engine = httpx.ASGITransport(app=app.app)

        class InterruptedNetwork(httpx.AsyncBaseTransport):
            async def handle_async_request(self, request):
                attempts.append(json.loads(request.content))
                if not online:
                    offline_seen.set()
                    # Stop the process while the request cannot reach the engine.
                    await offline_hold.wait()
                    raise AssertionError('offline gate must be cancelled by the simulated restart')
                response = await engine.handle_async_request(request)
                if not lost_reply_seen.is_set():
                    await response.aread()
                    await response.aclose()
                    lost_reply_seen.set()
                    await retry_allowed.wait()
                    # The transaction committed, but the acknowledgement never reached the base.
                    raise httpx.ReadError('connection lost after commit', request=request)
                return response

        def connect(**kwargs):
            return client_class(**kwargs, transport=InterruptedNetwork())

        monkeypatch.setattr('base_agent.main.httpx.AsyncClient', connect)
        upload = asyncio.create_task(first.upload())
        restarted = None
        try:
            await asyncio.wait_for(offline_seen.wait(), 5)
            assert first.store.peek() == original
            with app.app.state.db.connection() as conn:
                assert conn.execute('SELECT count(*) AS n FROM report').fetchone()['n'] == 0
            upload.cancel()
            await asyncio.gather(upload, return_exceptions=True)
            first.store.close()
            restarted = Runner(args)
            assert restarted.store.get('store_id') == store_id
            assert restarted.store.peek() == original
            online = True
            upload = asyncio.create_task(restarted.upload())
            await asyncio.wait_for(lost_reply_seen.wait(), 5)
            assert restarted.store.peek() == original  # engine commit alone cannot delete durable queued data
            with app.app.state.db.connection() as conn:
                assert conn.execute('SELECT count(*) AS n FROM report').fetchone()['n'] == 2
                assert conn.execute("SELECT count(*) AS n FROM event WHERE name='PULSE'").fetchone()['n'] == 1
            retry_allowed.set()

            async def drained():
                while restarted.store.backlog():
                    if upload.done():
                        upload.result()
                        raise AssertionError('upload task stopped before draining')
                    await asyncio.sleep(0.01)
            await asyncio.wait_for(drained(), 5)
            assert len(attempts) == 3
            assert all(a['store_id'] == store_id and a['items'] == attempts[0]['items'] for a in attempts)
            with app.app.state.db.connection() as conn:
                report = conn.execute('SELECT count(*) AS n, sum(warnings) AS warnings FROM report').fetchone()
                assert report['n'] == 2 and report['warnings'] == 3
                assert conn.execute("SELECT count(*) AS n FROM event WHERE name='PULSE'").fetchone()['n'] == 1
                base = conn.execute('SELECT store_id, last_seq FROM base_station').fetchone()
                assert base['store_id'] == store_id and base['last_seq'] == original[-1][0]
        finally:
            upload.cancel()
            await asyncio.gather(upload, return_exceptions=True)
            if restarted is not None:
                restarted.store.close()
            else:
                first.store.close()
            await engine.aclose()

    asyncio.run(exercise())
