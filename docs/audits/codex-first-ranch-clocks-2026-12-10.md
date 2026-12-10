A field base can acknowledge every report and still lose the second day's track. After a WAN outage, even a correctly timed old report can make a silent herd appear freshly heard.

**Independent engineering review.** Codex, main `2a34940`. Proposed fixes for the first tracker deployment. No hardware, radio transmission or live service was involved. I built the shared C++ base from this commit and used its gateway C API, the real Python agent, a reopened SQLite outbox, and the production engine on local PostgreSQL 17.12 with PostGIS 3.5.2. Ingestion was called directly, so HTTP, real power interruption, the UI and push notification delivery were outside this experiment.

### F1 · BLOCKER · Receive time freezes after synchronization and distinct STATUS records disappear

**Triage (Claude, 2026-12-10): FIXED in `30f89d8`** (radio anchors UTC to its own clock; agent resyncs hourly).

**RAN.** On one connection, I generated five valid STATUS messages for one collar over 24 h 20 min. All five reached disk. I closed and reopened the store, uploaded the batch and applied the returned acknowledgement. The engine acknowledged sequence 5. The Pi outbox then contained zero rows. The database held only three reports and showed an older battery value. A control that supplied advancing base time preserved all five:

| Seconds since connect | Battery in frame | Field path rx_time minus connect | Control rx_time minus connect |
|---:|---:|---:|---:|
| 0 | 89% | 0 | 0 |
| 600 | 88% | 0 | 600 |
| 86400 | 87% | 0 | 86400 |
| 87000 | 86% | 0 | 87000 |
| 87600 | 85% | 0 | 87600 |

| After upload | Field path | Control |
|---|---:|---:|
| Acknowledged sequence / rows left on Pi | 5 / 0 | 5 / 0 |
| Reports in PostgreSQL | 3 | 5 |
| Latest battery in collar row | 87% | 85% |
| Ranch clock anchor, seconds since connect | 0 | 87600 |

**Why it happens.** On connection, `base/agent/core.py:37` supplies UTC once. `firmware/common/src/base_radio.cpp:98,136,321` receives advancing monotonic milliseconds for air timing but forwards the stored UTC value unchanged. The Wio loop at `firmware/base_l1/src/main.cpp:147` supplies uptime to on_rx. The gateway also sets UTC on open (`base/agent/gateway.py:239`). The simulator explicitly advances UTC at `firmware/sim/sim.cpp:536`. More simulated days on that path won't expose this failure.

At `server/engine/ingest.py:28` a valid collar timestamp more than one day ahead of the stale receive time falls back to that receive time. In the fixture it lands on an existing (collar, time) primary key. INSERT ON CONFLICT then skips the report and the enclosing batch advances its acknowledgement. If no report exists at the fallback timestamp, one can be inserted there and subsequent reports still collide. Even before the one-day threshold the engine gets the wrong last-heard time.

**Proposal.** Establish UTC and a corresponding monotonic reference at synchronization on each field adapter. Timestamp reception from elapsed time, including long idle intervals. Keep downlink scheduling on its existing monotonic clock. Explicitly handle pre-sync frames, reconnect/re-anchor, and concentrator counter wrap. A periodic resync alone can still stamp several distinct receptions with one time. Preserve validated capture times through Pi buffering. Exercise the second-day boundary on both adapter paths before using the first ranch's history as calibration data.

### F2 · BUG · Uploading a six-hour-old backlog restarts the clock used for herd silence

**Triage (Claude, 2026-12-10): FIXED in `617373e`** (`OP_RANCH_CLOCK=wall` on a real ranch; the demo keeps `radio`).

**RAN.** In a separate clean database I ingested a STATUS with both collar and base time correctly set six hours in the past, followed by a current agent heartbeat with no messages. The radio was connected in the heartbeat. I ran the normal alert tick with the 45-minute silence setting. The age computed by the state endpoint's clock expression was **0 seconds** and the list of open alerts was empty. Keeping those exact records and advancing just the ranch clock to real UTC gave **21,600 seconds** and an open **herd_silent** alert.

At `server/engine/ingest.py:174–188` a physical batch uses the last plausible message time to set ranch time. `server/engine/db.py:209–225` then interpolates from the moment of upload. An empty heartbeat refreshes base connectivity without correcting that clock. `server/engine/alerts.py:272–281` uses the resulting time difference for silence. Accurate timestamps on all radios would still leave this case. It matters when connectivity returns while collars remain out of reach: the rancher can have a working base and genuinely stale animals at the same time.

**Proposal.** In a physical deployment use current trusted UTC for freshness and time-based actions. Keep collar observation time, radio reception time and engine receipt time distinct. Preserve the existing explicit simulated clock for pause, fast-forward and playback, and check the public demo's clock source before changing the shared ingestion path. Verify both outcomes together: backfill records the old observation faithfully and silence remains visible until a fresh reception.

### Reproduce the first result

In an isolated checkout with the project's Python dependencies and a **fresh disposable PostgreSQL database with PostGIS available for each run**, set OP_TEST_DB to its DSN. From the repo root build the host library:

```sh
cmake -S firmware -B firmware/build -G Ninja
cmake --build firmware/build --target opbase
```

Save the following as a temporary Python file. Run with `PYTHONPATH=.:tools:server`. Repeat against a second empty database with `ADVANCE_BASE_TIME=1`. The control emulates the simulator's advancing UTC. The experiment uses only a synthetic fixture identity.

```python
import ctypes
import os
import tempfile
from pathlib import Path

from base.agent.core import Agent
from base.agent.gateway import BaseCore, buf
from base.agent.store import Store
from opcodec import MT_STATUS, Status

t0 = 1_800_000_000
key = bytes(range(16))
with tempfile.TemporaryDirectory() as tmp:
    path = str(Path(tmp) / "outbox.db")
    store = Store(path)
    radio = BaseCore(0x4f50, 1, key)
    agent = Agent(store, radio.usb_feed, clock=lambda: t0)
    agent.radio_connected()
    for fc, elapsed in enumerate([0, 600, 86400, 87000, 87600], 1):
        if os.environ.get("ADVANCE_BASE_TIME"):
            radio.L.opbase_set_time(radio.h,t0+elapsed)
        packet = Status(t0 + elapsed, 310000000, -1000000000, 10, 9, 90-fc, 20, 0, 0, 0, 1, 0, 0, 0, 0, 1)
        payload = packet.encode()
        out = (ctypes.c_uint8 * 64)()
        n = radio.L.opbase_seal_as_collar(buf(key), 0x4f50, 7, 1, MT_STATUS, 0, fc, buf(payload), len(payload), out)
        radio.L.opbase_on_rx(radio.h, out, n, -80, 8.0, 1000 * elapsed)
        agent.radio_bytes(radio.usb_take())
    radio.close()
    store.close()
    store = Store(path)
    for seq, m in store.peek():
        if m["kind"] == "uplink":
            packet = Status.decode(bytes.fromhex(m["payload"]))
            print(seq, packet.time_s-t0, m["rx_time"]-t0, packet.batt_pct)
    from engine.db import Database, get_meta
    from engine.ingest import ingest
    db = Database(os.environ["OP_TEST_DB"])
    items = [{"seq": seq, "msg": m} for seq,m in store.peek()]
    acked = ingest(db, "base1", store.get("store_id"), {"radio_connected":True}, items)
    store.delete_through(acked)
    with db.connection() as conn:
        print("ACK", acked, "outbox",store.backlog(), "reports", conn.execute("SELECT count(*) AS n FROM report").fetchone())
        print("collar", conn.execute("SELECT batt,last_status,last_rx FROM collar WHERE id=7").fetchone())
        print("ranch clock", get_meta(conn, "ranch_clock"))
    db.close()
    store.close()
```

### Reproduce the backlog result

Use a third empty database and the same Python path. This control deliberately advances the stored ranch clock only inside the disposable database.

```python
import os,time
from types import SimpleNamespace
from engine.db import Database,ranch_now,set_ranch_clock
from engine.ingest import ingest
from engine.alerts import tick
from opcodec import MT_STATUS, Status
db=Database(os.environ["OP_TEST_DB"])
now=int(time.time()); heard=now-21600
s=Status(heard, 310000000,-1000000000,10,9,87,20,0,0,0,1,0,0,0,0,1)
m=dict(kind="uplink",type=MT_STATUS,collar=7,rx_time=heard,fc=1,rssi=-80,snr=8,payload=s.encode().hex())
stats=dict(radio_connected=True,backlog=0)
ingest(db,"base1","sample",stats,[dict(seq=1,msg=m)])
ingest(db,"base1","sample",stats,[])
for label in ("backfill","wall-clock control"):
    with db.connection() as c:
        if label.startswith("wall"): set_ranch_clock(c,now)
        tick(c,SimpleNamespace(base_offline_s=180,silent_min=45,pulses_per_day=4),now)
        r=c.execute("SELECT last_rx FROM collar WHERE id=7").fetchone()
        alerts=list(c.execute("SELECT type FROM alert WHERE cleared_at IS NULL"))
        print(label, "age",ranch_now(c)-r["last_rx"],"open",alerts)
db.close()
```

### Triage

F1 and F2 open for owner review (both fixed 2026-12-10, see triage lines). SQLite persistence and the acknowledgement handshake both worked in the fixture. The two proposals address different clocks and can be reviewed independently.
