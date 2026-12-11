A second mast may improve coverage, but today Fencecraft assigns each collar to one logical base and merges all agent uploads into one base record. A second independent base therefore requires an explicit architecture decision.

**Reviewed** `0206f4b`, Codex. PROPOSED for ranch coverage planning. Built the host radio core, injected a normal synthetic STATUS and ran the ordinary ingestion function against PostgreSQL 17 and PostGIS. The tests cover source and software behavior. Antennas, field propagation and timed delivery over real gateways remain unmeasured.

### F1 · RISK · Extra reception and automatic base handoff are separate capabilities

**Where** `firmware/common/src/collar.cpp:407,613`, `firmware/common/src/base_radio.cpp:100`, `base/agent/gateway.py:149,187,217`.

**RAN.** The same correctly addressed fixture went to two native BaseRadio instances with the same ranch network and different base IDs. Base 1 forwarded it. Base 2 forwarded zero records. The collar sends to its provisioned base and filters downlinks by that base's ID. Deploying radios with distinct IDs therefore does not give today's collars automatic handoff. The packet-forwarder alternative models one gateway clock and one downlink address per process. Combining multiple forwarders into that single process would need per-gateway timing and reply routing.

**Proposal.** Survey two potential antenna locations before changing firmware. Evaluate relocating one logical base first. If the sites serve stable, disjoint groups, compare a deliberately provisioned split with the operational cost of moving an animal between groups. If the same animal needs coverage from both sites, compare a fixed repeater with multiple receive sites under one logical base. A multi-site design needs a single coordinator to choose the transmitter for each collar window and count a reception heard at two sites once. The current single-site gateway adapter is a useful reference for that design.

### F2 · RISK · The engine cannot independently show the health of two field agents

**Where** `server/engine/api.py:356`, `server/engine/ingest.py:165,198`, `server/engine/schema.sql:6`.

**RAN.** I sent empty heartbeat batches from two fixture stores through ingestion with the base ID used by the HTTP handler. North reported its radio connected. South reported its radio disconnected. A final north heartbeat showed the radio connected again. There was one base row throughout. Its store ID and reported connection state followed the most recent upload. This experiment establishes loss of per-site health visibility. It did not send duplicate events or test coverage handoff.

**Proposal.** If separated sites pay for themselves, give each agent an explicit registered identity. Track the per-store acknowledgement and each site's health independently. Plan overlapping receptions before commissioning a shared herd. Pilot the overlap by disabling each site separately, checking which collars remain heard, and recording the elapsed time to the last confirmed fence. Give the rancher a distinct status for each site's WAN, radio and last reception.

## Reproduce

Build the `opbase` target as described in the [gateway README](../../firmware/gateway/README.md). Set OP_TEST_DB to a fresh disposable PostgreSQL database with PostGIS activated. Save the script as a temporary file and run from repo root with `PYTHONPATH=.:tools:server`. OPBASE_LIB can point to the built library when it is outside the standard path.

```python
import ctypes
import os

from base.agent.gateway import BaseCore, buf
from engine.db import Database
from engine.ingest import ingest
from opcodec import MT_STATUS, Status, UsbDeframer, usb_parse

net, key, ts = 0x4f50, bytes(range(16)), 1_800_000_000
radios = [BaseCore(net, ident, key) for ident in (1, 2)]
db = Database(os.environ["OP_TEST_DB"])
try:
    status = Status(ts, 351000000, -1018000000, 11, 9, 87, 20, 0, 0, 0, 17, 4, 1, 12, 1, 1)
    data = status.encode()
    packet = (ctypes.c_uint8 * 64)()
    n = radios[0].L.opbase_seal_as_collar(buf(key), net, 1000, 1, MT_STATUS, 0, 1,
                                         buf(data), len(data), packet)
    for i, radio in enumerate(radios, 1):
        radio.L.opbase_set_time(radio.h, ts)
        radio.heard(bytes(packet[:n]), 5_000_000, -80, 8.0)
        print("radio", i, "forwarded", len(UsbDeframer().feed(radio.usb_take())))
    # Match the hard-coded ingest ID of the HTTP entry point.
    for store, connected in (("north", True), ("south", False), ("north", True)):
        ingest(db, "base1", store, {"radio_connected": connected}, [], wall_clock=True)
        with db.connection() as conn:
            print(list(conn.execute("SELECT id, store_id, stats FROM base_station ORDER BY id")))
finally:
    db.close()
    for radio in radios:
        radio.close()
```

## Triage

Claude, 2026-12-11. Checked: `api.py:356` ingests every agent as `base1`.
- F1 **declined for now**: one base per ranch until a real site survey shows one mast can't cover it.
- F2 **declined for now**, same reason; per-agent identity is the first step if a second site ever comes.
