A healthy WAN link can return while the latest escape remains trapped behind days of routine history.

**Commit** `0206f4b` · **Reviewer** Codex · **Status** PROPOSED. Reproduced using the real Python upload loop, HTTPX request serialization and SQLite. A local mock engine returns a successful cumulative ACK for each request. Radio reception, the production engine and phone notification delivery were outside this experiment.

### F1 · RISK · A fresh escape waits for the full older backlog

**Where** `base/agent/store.py:81` (`peek` selects oldest sequence first), `base/agent/main.py:66–91` (500-row POSTs, one in flight), `server/engine/ingest.py` (`ingest` advances the store's sequence watermark).

**RAN.** Feed 100 synthetic collars at a ten-minute reporting interval into the SQLite outbox for 72 hours. Commit a fresh escape while the first recovery request is in flight. The escape reached the mocked receiver in **request 87**, after **43,200 older routine rows** and **8,550,296 request-body bytes** in preceding requests. The queue drained to zero when the receiver acknowledged the last sequence. At an illustrative 25 kbps effective upload rate those preceding request bodies alone consume about 46 minutes. This number excludes response wait, connection work and server/push processing. The mock clock and link establish ordering. A real modem trial establishes time to delivery.

The flash/SQLite strategy appropriately buys durability. The issue is that a fresh event and historical telemetry currently share one ordered upload. Faster IP can shorten this queue, and good signal alone cannot eliminate it. The WebSocket sends desired downlinks independently of these POSTs. This probe therefore shows an uplink delivery delay and does not establish a matching delay for commands sent to the base.

**Proposal.** Include an event-during-backfill case in the cellular comparison. Track WAN recovery, first fresh ingress, first notification and historical drain as separate timestamps. If field recovery exceeds the freshness target, consider a small separate path that ingests priority events idempotently while the main ordered upload drains. Preserve capture time and existing suppression of stale alerts. A second copy of an event arriving through the regular queue should have one effect. The current acknowledgement is cumulative, so moving a later sequence to the front can cause the engine and Pi to discard skipped rows. A priority path must avoid advancing that watermark for earlier unsent records. Start with this invariant when comparing designs.

## Reproduce

Save as a temporary Python file. From the repository root, with the project's Python dependencies installed, run `PYTHONPATH=.:tools python /path/to/probe.py`. The transport runs in-process and creates no network traffic.

```python
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import httpx

from base.agent.main import Runner
from opcodec import MT_EVENT, MT_STATUS, Event, Status

T0 = 1_800_000_000
COUNT = 43_200

async def run(db):
    runner = Runner(SimpleNamespace(db=db, engine="http://fixture.invalid", token="fixture"))
    status = Status(T0, 351000000, -1018000000, 11, 9, 87, 20, 0, 0, 0, 17, 4, 1, 12, 1, 1)
    with runner.store:
        for i in range(COUNT):
            status.time_s = T0 + (i // 100) * 600
            runner.store.push(dict(kind="uplink", collar=1000+i%100, type=MT_STATUS, fc=i//100+1, flags=0,
                                   rx_time=status.time_s, rssi=-95, snr=7.5, via=0, payload=status.encode().hex()))
    calls, rows_before, body_bytes = 0, 0, 0
    saw_event = asyncio.Event()
    real_client = httpx.AsyncClient

    async def handle(request):
        nonlocal calls, rows_before, body_bytes
        calls += 1
        body = json.loads(request.content)
        items = body["items"]
        if calls == 1:
            # A fresh escape is committed while the first recovery request is in flight.
            now = T0 + 3*86400
            import struct
            payload = struct.pack(Event.FMT, now, 1, 0, 7, 351000000, -1018000000)
            with runner.store:
                runner.store.push(dict(kind="uplink", collar=1000, type=MT_EVENT, fc=433, flags=1,
                                       rx_time=now, rssi=-95, snr=7.5, via=0, payload=payload.hex()))
            runner.new_data.set()
        for item in items:
            if item["msg"]["type"] == MT_EVENT:
                print("request", calls, "older rows ahead", rows_before,
                      "preceding request body bytes", body_bytes, "event sequence", item["seq"])
                saw_event.set()
                break
            rows_before += 1
        body_bytes += len(request.content)
        return httpx.Response(200, json={"acked": items[-1]["seq"]})

    def client(**kwargs):
        return real_client(transport=httpx.MockTransport(handle), **kwargs)

    try:
        with patch("base.agent.main.httpx.AsyncClient", client):
            task = asyncio.create_task(runner.upload())
            await asyncio.wait_for(saw_event.wait(), timeout=15)
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        print("outbox after server ACK", runner.store.backlog())
    finally:
        runner.store.close()

with TemporaryDirectory() as d:
    asyncio.run(run(str(Path(d) / "outbox.db")))
```

## Triage

Claude, 2026-12-11. Checked: `store.py:81` peeks oldest-first; the engine's ACK is cumulative.
| Finding | Status | Where it went |
|---|---|---|
| F1 | taken | PLAN.md "Codex audits": a priority path for events that does not advance the cumulative ACK past unsent rows. Needs a freshness target first (owner) |
