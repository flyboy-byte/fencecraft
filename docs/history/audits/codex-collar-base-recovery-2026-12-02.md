# Collar/base recovery and delivery audit

Reviewed **2026-12-02**, Codex, against `main` at **`14e3cbe`** (runtime changes through `6934f08`).
Live read-only check: `6934f08`, engine/sim/agent/sandbox all active; no open PRs at the initial check.
Findings and remedies are **PROPOSED (Codex)**. This PR changes only this report and the audit index.

The intent of these features is sound: collars keep fencing locally, the base survives unplugging/power loss, and the
engine learns promptly which fence is active. The findings below are failures of those contracts. They should become
repeatable fault/recovery scenes in the ranch engine, while retaining those features and the collar safety rules.
No live ranch was edited, restarted or deployed during this audit.

## Findings

### R1 — [P1] Repeated base restarts can reuse an authenticated downlink's counter/nonce

**Where:** `base/agent/core.py:31–38`, `base/agent/core.py:61–63`,
`firmware/common/src/base_radio.cpp:234–235`, `firmware/common/src/proto.cpp:31–46`.
**Confidence: reproduced through the actual Python agent, persistent SQLite store and C++ base radio.**

On reconnect the agent sends the last *reported* base counter plus 512. It does not durably reserve or advance that
counter before sending the restore. The base only emits its counter status when transmission crosses a multiple of
256 (other caller-driven status updates can narrow this window, but do not remove it). If another restart happens
before a newer counter reaches the store, the same restore value is issued again.

Reproduction: seed the durable store with `base_fc=768` and collar 42's uplink counter 16. Boot a fresh base through
`Agent.radio_connected()`, send one authenticated config downlink, commit the base's actual forwarded uplink into the
agent store, close the store, and repeat with a fresh base/agent and a different config. Observed:

| Boot | Downlink full counter | Durable base counter | Durable collar uplink counter |
|---|---:|---:|---:|
| 1 | 1280 | 768 | 17 |
| 2 | 1280 | 768 | 18 |

Both different downlinks decrypt/authenticate successfully in `frame_open`. They use the same per-collar key,
network, source, direction and full frame counter: `make_nonce` therefore builds the same nonce. This contradicts
the protocol's explicit non-repeating-counter requirement. A collar that already accepted the first counter can
also reject the repeated one as replay; this reproduction proves the base/agent counter reuse, not a full collar
receive-window run or an attack against a real radio.

**Proposed repair/check:** durably reserve a monotonically increasing transmit-counter range before enabling its use,
including across both radio and Pi restarts. A delayed/lower BASE_STATUS must not lower that reservation. Test several
back-to-back boots with fewer transmissions than a counter-status interval, lost status messages, and different
payloads. Verify unique full counters/nonces and successful subsequent collar reception. Keep store-and-forward and
reconnect recovery; a larger fixed jump alone does not fix repeated use of an unchanged saved value.

### R2 — [P1 before physical radio integration] Invalid frames permanently consume collar slots

**Where:** `firmware/common/src/base_radio.cpp:97–125`, `firmware/common/src/base_radio.cpp:43–57`;
capacity: `firmware/common/include/op/base_radio.hpp` (`kMaxCollars=512`).
**Confidence: reproduced directly against the C++ core, including a valid-frame control.**

`on_rx` calls `find(source, true)` after header/network/destination checks but **before authentication**. `find`
marks a slot used and derives its key. Authentication failure returns without releasing that slot. Distinct source IDs
with bad authentication tags can fill the table even though no collar was authenticated.

The probe submits 512 well-formed frames with distinct IDs and deliberately wrong keys, then the same properly signed
collar-42 frame accepted by an empty control base. Output:

```text
control accepted=1 invalid auth=512 legitimate accepted after invalid sources=0
```

**Consequence:** a new/unrestored legitimate collar cannot be admitted until the radio's table is reset. Collars
already allocated slots can still be found; this is not evidence that their existing on-collar fences stop working.
There is no hardware yet, and this is not a public-web API attack. It is a concrete failure mode for the radio part
that the engine should be able to exercise before a real board is attached.

**Proposed repair/check:** authenticate an unknown source before allocating persistent slot state, or create slots
only from authenticated/provisioned identities. Keep legitimate hot-plug/admission. Verify that more than the table
capacity of invalid sources leaves room for a valid new collar, and that existing collars still work. Do not simulate
this only as generic packet loss: the failure persists after the invalid traffic stops.

### R3 — [P2] A fence-active event can claim the wrong full fence, including when fencing is off

**Where:** `server/engine/ingest.py:86–89`; producer:
`firmware/common/src/collar.cpp:226`, `firmware/common/src/collar.cpp:502`.
**Confidence: exact production UPDATE executed on isolated native PostgreSQL; producer checked in source.**

The event carries only the fence version's low byte. The engine chooses the *globally newest* fence with that byte,
without checking this collar's assignment or whether the event means no fence. Versions separated by 256 are
indistinguishable; `FENCE_OFF` also queues `FENCE_ACTIVE` value 0.

The production statement, extracted from the Python AST and executed without rewriting against minimal PostgreSQL
tables, produces:

| Input/context | Stored `fence_running` | Expected meaning |
|---|---:|---|
| Collar activates fence 1; another retained fence is version 257 and newer | 257 | fence 1 |
| Off event value 0, no version divisible by 256 retained | stays 1 | no fence / 0 |
| Off event value 0, version 256 retained | 256 | no fence / 0 |

An older group/private fence can legitimately remain assigned while the herd creates newer versions. A later STATUS
contains the full version and can correct the row, but until then the app's delivery/running state can be false. The
normal timestamp guard was satisfied in these cases. No incorrect physical fence activation is proved here; this is
an engine-observation error, and it is distinct from the earlier guided-move geometry findings.

**Proposed repair/check:** carry/correlate an unambiguous full active version and distinguish no-fence activation.
Do not turn a low-byte guess into confirmed delivery when several candidates are possible. Cover private/group
fences across a 256-version boundary and Off fence with and without a version-256 fence. Exercise the eventual full
STATUS separately so it cannot hide the incorrect intermediate state.

## Reproduction code

Run from the repository root with the existing dev environment and host firmware build. All traffic, keys, collars
and databases below are synthetic. No Docker, live database, serial device or radio transmitter is used.

```sh
cmake --build firmware/build
mkdir -p /tmp/fencecraft-recovery-audit
# Save the next three blocks into that directory with their indicated filenames.
c++ -std=c++17 -I firmware/common/include /tmp/fencecraft-recovery-audit/base_probe.cpp \
  firmware/build/libop_core.a -o /tmp/fencecraft-recovery-audit/base_probe
/tmp/fencecraft-recovery-audit/base_probe
.venv/bin/python /tmp/fencecraft-recovery-audit/restart_probe.py
.venv/bin/python /tmp/fencecraft-recovery-audit/fence_event_probe.py
```

`base_probe.cpp` (slot exhaustion and the radio half of the restart check):

```cpp
#include <cassert>
#include <fstream>
#include <iostream>
#include <iterator>
#include <memory>
#include <vector>
#include "op/base_radio.hpp"
#include "op/bytes.hpp"
using namespace op;
const uint8_t ranch[16]={9,8,7};
void uplink(BaseRadio& b,uint32_t id,uint32_t fc,bool valid) {
  uint8_t bytes[16],payload[28]={0},frame[kMaxFrame];
  derive_collar_key(ranch,id,bytes);
  if(!valid) bytes[0]^=1;
  Aes128 key;key.set_key(bytes);
  FrameHeader h;h.type=MT_STATUS;h.net=5;h.src=id;h.dst=1;
  auto n=frame_seal(key,h,fc,DIR_UP,payload,sizeof payload,frame);
  b.on_rx(frame,n,RxMeta(),1000);
}
int main(int argc,char** argv) {
  auto base=std::make_unique<BaseRadio>();base->init(5,1,ranch);
  if(argc==1) {
    auto control=std::make_unique<BaseRadio>();control->init(5,1,ranch);
    uplink(*control,42,17,true);
    for(uint32_t i=0;i<BaseRadio::kMaxCollars;i++) uplink(*base,50000+i,1,false);
    const auto before=base->rx_ok();uplink(*base,42,17,true);
    std::cout<<"control accepted="<<control->rx_ok()<<" invalid auth="<<base->rx_bad_auth()
             <<" legitimate accepted after invalid sources="<<(base->rx_ok()-before)<<"\n";
    assert(control->rx_ok()==1 && base->rx_bad_auth()==512 && base->rx_ok()==before);
    return 0;
  }
  assert(argc==5);
  std::ifstream input(argv[1],std::ios::binary);
  std::vector<uint8_t> wire((std::istreambuf_iterator<char>(input)),{});
  base->usb_feed(wire.data(),wire.size());
  uplink(*base,42,std::stoul(argv[4]),true);
  uint8_t frame[kMaxFrame],plain[kMaxPayload],keybytes[16];size_t n=0;
  assert(base->poll_tx(2020,frame,n));
  uint32_t counter=base->frame_counter()-1;
  derive_collar_key(ranch,42,keybytes);Aes128 key;key.set_key(keybytes);
  assert(frame_open(key,frame,n,counter,DIR_DOWN,plain)>0);
  std::ofstream(argv[3],std::ios::binary).write(reinterpret_cast<char*>(frame),n);
  std::vector<uint8_t> usb(32768);auto u=base->usb_take(usb.data(),usb.size());
  std::ofstream(argv[2],std::ios::binary).write(reinterpret_cast<char*>(usb.data()),u);
  std::cout<<counter<<"\n";
}
```

`restart_probe.py` (actual agent/SQLite reconnects and authenticated base transmissions):

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
from base_agent.core import Agent
from base_agent.store import Store
from opcodec import Config, DG_CONFIG, MT_CONFIG

probe=Path(__file__).with_name('base_probe').resolve()
with TemporaryDirectory(prefix='fencecraft-counter-audit-') as tmp:
    root=Path(tmp); db=root/'agent.db'
    with Store(str(db)) as store:
        store.set('base_fc',768)
        store.saw_collar(42,16)
    frames=[];counters=[]
    for boot,up_fc in [(1,17),(2,18)]:
        sent=[];store=Store(str(db))
        agent=Agent(store,sent.append,clock=lambda:1780000000)
        agent.radio_connected()
        # Different valid settings after the second restart, under the same collar key.
        cfg=Config(boot+1,audio_scale_s=5+boot)
        agent.set_downlinks({'blobs':{'cfg':[[MT_CONFIG,cfg.encode().hex()]]},
                            'items':[{'collar':42,'group':DG_CONFIG,'tag':cfg.version,'blob':'cfg'}]})
        wire,usb,frame=[root/f'{name}{boot}.bin' for name in ('wire','usb','frame')]
        wire.write_bytes(b''.join(sent))
        counters.append(int(subprocess.check_output([str(probe),str(wire),str(usb),str(frame),str(up_fc)],text=True)))
        frames.append(frame.read_bytes())
        agent.radio_bytes(usb.read_bytes())  # real forwarded uplink is committed before the next restart
        print({'boot':boot,'downlink_counter':counters[-1], 'durable_base_fc':store.get('base_fc'),
               'durable_collar_fc':dict(store.collar_counters())[42]})
        store.close()
    assert counters==[1280,1280] and frames[0]!=frames[1]
    print('same key/source/network/direction and full counter reused for different authenticated downlinks')
```

`fence_event_probe.py` (requires local PostgreSQL binaries `initdb`/`pg_ctl`; no PostGIS needed):

```python
import ast
from pathlib import Path
import socket, subprocess, tempfile
import psycopg

# Execute the exact production UPDATE, not a reimplementation of its version selection.
tree=ast.parse(Path('server/engine/ingest.py').read_text())
query=next(n.args[0].value for n in ast.walk(tree) if isinstance(n,ast.Call) and n.args and
           isinstance(n.args[0],ast.Constant) and isinstance(n.args[0].value,str) and
           n.args[0].value.startswith('UPDATE collar SET fence_running = f.version'))
with tempfile.TemporaryDirectory(prefix='fencecraft-event-audit-') as tmp:
    data=Path(tmp)/'data'
    subprocess.run(['initdb','-D',str(data),'-A','trust','--no-locale','-E','UTF8'],check=True,stdout=subprocess.DEVNULL)
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    subprocess.run(['pg_ctl','-D',str(data),'-l',str(Path(tmp)/'postgres.log'),'-o',
                    f'-p {port} -h 127.0.0.1 -k {tmp} -c shared_buffers=16MB','-w','start'],check=True,stdout=subprocess.DEVNULL)
    try:
        with psycopg.connect(host='127.0.0.1',port=port,dbname='postgres') as c:
            c.execute('CREATE TABLE fence(version integer,seq integer); CREATE TABLE collar(id integer,last_status bigint,fence_running integer)')
            c.execute('INSERT INTO fence VALUES(1,1),(257,2); INSERT INTO collar VALUES(42,1780000000,1)')
            c.execute(query,(1,42,1780000060))
            print('active event for fence 1 ->',c.execute('SELECT fence_running FROM collar').fetchone()[0])
            c.execute('UPDATE collar SET fence_running=1')
            c.execute(query,(0,42,1780000120))
            print('off event without low-byte-zero fence ->',c.execute('SELECT fence_running FROM collar').fetchone()[0])
            c.execute('INSERT INTO fence VALUES(256,3)')
            c.execute(query,(0,42,1780000180))
            print('off event with fence 256 retained ->',c.execute('SELECT fence_running FROM collar').fetchone()[0])
    finally:
        subprocess.run(['pg_ctl','-D',str(data),'-m','fast','-w','stop'],check=True,stdout=subprocess.DEVNULL)
```

The last probe executes the real version-update SQL, not the whole API/event ingest path; minimal tables deliberately
isolate version selection. It creates a temporary UTF-8 PostgreSQL cluster, stops it in `finally`, and removes the
scratch. Source/line references above explain the event producer and consumer context.

## Verification and limits

- Built/checked the host core with CMake; **41 firmware tests passed**.
- Existing agent tests: **4 passed in 0.14 s**. They cover one restore but not repeated restarts before a durable
  counter update. All three probes above reproduced their stated outcomes.
- Runtime source reviewed: base agent persistence/reconnect, base radio frame handling, protocol nonce construction,
  firmware fence-active events and engine ingest. No runtime files changed.
- No full Python suite, animal-model fitting, browser run, hardware test or new deployment was needed for this
  report-only PR. The live service check is a point-in-time observation, not a soak test.
- Suggested order: reserve counters correctly, prevent unauthenticated allocation, then make active-fence
  observation unambiguous. These are proposals for strengthening the existing engine, not replacements for its roadmap.
