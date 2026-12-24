"""Exercise the actual durable base outbox and upload retry against the engine database."""
import asyncio
import json
import struct
from types import SimpleNamespace

import httpx

from base_agent.main import Runner
from opcodec import USB_EVENT_STORED, USB_UPLINK, UsbDeframer, usb_frame
from test_engine import T0, Feed, app, login, open_alerts  # noqa: F401


def radio_frame(message):
    payload = bytes.fromhex(message['payload'])
    return usb_frame(struct.pack('<BIIBBIhbBB', USB_UPLINK, message['rx_time'], message['collar'],
                                message['type'], message['flags'], message['fc'], message['rssi'],
                                round(message['snr'] * 4), message['via'], len(payload)) + payload)


def test_base_restart_and_lost_engine_reply_do_not_lose_or_duplicate_records(app, tmp_path, monkeypatch):
    feed = Feed(None)
    messages = [feed.status(1000, T0), feed.status(1000, T0 + 60, audio=3),
                feed.event(1000, T0 + 70, 3, 1)]

    def check():
        with app.app.state.db.connection() as conn:
            report = conn.execute('SELECT count(*) AS n, sum(warnings) AS warnings FROM report').fetchone()
            assert report['n'] == 2 and report['warnings'] == 3
            assert conn.execute("SELECT count(*) AS n FROM event WHERE name='PULSE'").fetchone()['n'] == 1

    asyncio.run(replay(app, tmp_path, monkeypatch, messages, 1, lambda: None, check))


def test_escape_and_return_replayed_after_fresh_status(app, tmp_path, monkeypatch):
    headers = login(app)
    feed = Feed(app)
    messages = [feed.event(1000, T0 + 100, 1, 11), feed.event(1000, T0 + 200, 2, 12)]
    latest = feed.status(1000, T0 + 300, state=0)
    latest.update(rssi=-74, snr=8)

    def before_replay():
        # A separate uploader got through while this base was down.
        feed.send(latest)
        assert app.get('/api/events', headers=headers).json() == []

    def check():
        events = app.get('/api/events', headers=headers).json()
        assert [(e['name'], e['t']) for e in events] == [('RETURN', T0 + 200), ('ESCAPE', T0 + 100)]
        assert ('escape', 1000) not in open_alerts(app, headers)
        collar, = app.get('/api/state', headers=headers).json()['collars']
        assert (collar['id'], collar['state'], collar['last_rx']) == (1000, 0, latest['rx_time'])
        assert (collar['rssi'], collar['snr']) == (-74, 8)

    asyncio.run(replay(app, tmp_path, monkeypatch, messages, 2, before_replay, check))


async def replay(app, tmp_path, monkeypatch, messages, event_count, before_replay, check_committed):
    """Check both the unacknowledged engine commit and the successful retry."""
    args = SimpleNamespace(db=str(tmp_path / 'base.db'), token='agent-token-123', engine='http://ranch')
    first = Runner(args)
    on_wire = []
    first.link = SimpleNamespace(write=on_wire.append)
    first.agent.radio_bytes(b''.join(radio_frame(m) for m in messages))
    # The real core confirmed the event after committing it, before any internet connection exists.
    decoded = UsbDeframer().feed(b''.join(on_wire))
    assert [m[0] for m in decoded] == [USB_EVENT_STORED] * event_count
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
        before_replay()
        online = True
        upload = asyncio.create_task(restarted.upload())
        await asyncio.wait_for(lost_reply_seen.wait(), 5)
        assert restarted.store.peek() == original  # engine commit alone cannot delete durable queued data
        check_committed()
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
            base = conn.execute('SELECT store_id, last_seq FROM base_station').fetchone()
            assert base['store_id'] == store_id and base['last_seq'] == original[-1][0]
        check_committed()
    finally:
        upload.cancel()
        await asyncio.gather(upload, return_exceptions=True)
        if restarted is not None:
            restarted.store.close()
        else:
            first.store.close()
        await engine.aclose()
