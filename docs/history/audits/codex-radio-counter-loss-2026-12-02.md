# Radio counter recovery when USB observations are lost

**2026-12-02 · Codex · PROPOSALS.** Audited `7d829df11aab8234b5a2f951815c3c9dc0b17080`.
Audit only: no runtime changes, production radio traffic, deployment or real keys used.

## Verdict

The earlier counter-reservation repair prevents back-to-back restores from choosing the same starting value **when counter/collar state already exists**. Its regression passes. Two other failure windows still reproduce same-key/same-nonce transmissions after the radio's volatile counter is lost: a first start with no persisted counter observations, and continued autonomous radio transmission beyond the Pi's reserved range while USB output is not persisted.

These are native/host fault-injection proofs, not a physical board failure or a remote exploit demonstration. They extend [PR56's R1](https://github.com/flyboy-byte/fencecraft/pull/56) after its fix, rather than claiming that original fix did nothing. `firmware/docs/protocol-spec.md:40` requires counters never to repeat; the probes show that invariant is not yet satisfied for these recovery paths.

## Method and limits

- The actual Python `Agent.radio_connected()` and SQLite `Store` produced restart values. The actual, unchanged C++ `BaseRadio`, codecs and cryptographic functions then transmitted and opened frames using those values.
- Synthetic ranch key `{9,8,7,0,...}`, base 1, collar 42, network 5. Both reused frames had the same device-derived key, source/network/direction/counter nonce and different valid Config plaintexts (versions 3/4, levels 1/2).
- No physical collar, serial driver, real USB device, RF link or cellular service. Harness uplinks are authenticated synthetic STATUS frames. It withholds downlink acknowledgements and does not consume/persist the radio's USB output, then creates a fresh radio object to model loss of volatile state.
- **Baseline:** freshly built firmware suite **42 tests, 0 failed checks**; existing `tests/test_agent.py`: **5 passed**, including the earlier restart regression. Both added audit traces pass their assertions.
- **Verified limit:** a lower RESTORE sent to the **same still-running radio** does not lower its counter. These repetitions require a fresh/reset radio after the Pi missed the relevant counter observations. A mere serial reconnect without radio state loss is not the demonstrated failure.
- Whether a future board's power/USB topology permits prolonged autonomous operation with the Pi absent is untested. The engine/native core currently permits it. The first-start case needs only one transmission before both sides restart; it does not require hours of unattended operation.

## R1 — High: first-start transmission has no durable counter reservation

**Sources:** `base/agent/core.py:32–47`; `base/agent/store.py:18–37`; `firmware/common/include/op/base_radio.hpp:120`; `firmware/common/src/base_radio.cpp:238,328–331`.

The Pi reserves and sends a restore value only under `if base_fc or collars`. A new store can already contain a durable downlink, yet have neither a `base_fc` nor any observed collar counter. The agent sends that downlink without a reservation/restore. A freshly booted radio starts at counter 1.

**REPRODUCED:** with a fresh SQLite store, persist a downlink for collar 42; connect, but do not ingest USB observations. One native radio transmission uses counter 1. Close/reopen the same store, change the pending Config and reconnect a fresh radio. Both agent connections emitted **no RESTORE**; the second native transmission again uses counter **1** under the same key/nonce with different plaintext.

```text
cold-start RESTORE commands: absent, absent
old radio next counter: 2
reused counter after reset: 1
same key/nonce: true; different plaintexts: true
```

The downlink store surviving does not imply the counter allocator has been initialized. Increasing the restart margin alone cannot repair a branch that never reserves anything.

**Proposal:** establish and durably commit the radio's initial counter allocation before permitting any downlink transmission, including first provision/start. Explicitly distinguish a brand-new key epoch from an empty observation cache. Keep the radio silent for downlinks until its usable allocation is established; this need not stop a collar enforcing its already-stored fence locally.

**Check a repair:** crash before first observed uplink, before first BASE_STATUS, between durable reservation and USB send, and after one downlink. Preserve the SQLite downlink through each restart. No pair of emitted frames under the same key/source/direction may share a counter.

## R2 — High, conditional: the radio can exceed a reservation without renewal

**Sources:** `base/agent/core.py:35–44,65–67`; `firmware/common/src/base_radio.cpp:60–87,180–182,238–239,328–331`; `firmware/common/include/op/base_radio.hpp:53`.

The Pi stores a next reservation boundary, but the radio receives only the starting counter. No upper limit is communicated or enforced. It continues sending cached downlinks, reporting counters asynchronously every 256 transmissions. Those reports are not guaranteed durable: the Pi may not read them, and the radio's bounded USB output can drop messages.

**REPRODUCED:** the store's last observed counter is 768. Two agent reconnect calculations yield starts **1280** and **1792**. Between them, the old native radio emits **1024** downlinks without the Pi persisting output, using counters 1280–2303. Reset the radio and restore 1792. Its next Config reuses counter **1792**, which was already transmitted by the old instance, with the same key/nonce and different plaintext.

```text
last persisted observation: 768
first RESTORE: 1280
old radio next counter after unobserved transmissions: 2304
restart RESTORE: 1792
reused counter: 1792
```

The earlier fix does advance the durable reservation on each reconnect. It does not prove that the radio stayed inside the previous allocation. A fixed 512-frame gap only works if lost/unpersisted transmission count is bounded accordingly; no such radio-side bound is enforced here.

**Proposal:** make counter allocation a durable protocol, not an assumed maximum observation lag. Options to assess are radio-side durable reservation, or Pi-issued transmit ranges whose upper bound the radio enforces and renews only after a durable grant. Do not claim a larger constant establishes safety for arbitrarily long lost-USB operation. Address grant loss/retry and first start together, keeping recovery observable. Dropping radio downlinks when a range expires should not remove the collar's local enclosure or become a radio-commanded pulse path.

**Check a repair:** withhold USB reads and/or lose counter reports for more than one allocation; retain queued downlinks; reset Pi only, radio only, and both; reconnect repeatedly; verify every emitted frame's complete counter/nonce tuple. Test range exhaustion and renewal, and the 32-bit lifetime boundary separately. Neither counter overflow nor a physical exploit was demonstrated in this audit.

## What these results do and do not prove

They prove repeated nonce inputs under the same key with different plaintext through the real host/native implementation. They do not demonstrate key recovery, a working remote attack, an animal being cued, or an actual deployed radio failure. No hardware has been built. Preserve the earlier regression and the still-running-radio monotonic guard; add coverage for the two uncovered windows rather than reverting those protections.

## Reproduction

Save the following two files together outside the repository. From the pinned checkout, run `run.py` with `base:tools` on `PYTHONPATH`. A C++17 compiler and Python development environment are sufficient; no database server, Docker or board is used. The script compiles unchanged source modules and uses temporary SQLite stores. Assertions describe the faulty baseline.

`run.py`:

```python
from pathlib import Path
import struct,subprocess,tempfile
from base_agent.core import Agent
from base_agent.store import Store
from opcodec import USB_RESTORE,UsbDeframer, DG_CONFIG, MT_CONFIG, Config
root=Path.cwd();probe=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
 path=str(Path(tmp)/'store.db');store=Store(path)
 with store: store.set('base_fc',768)
 starts=[]
 for _ in range(2):
  wire=bytearray();agent=Agent(store,wire.extend,clock=lambda:1780000000)
  agent.radio_connected()
  frames=UsbDeframer().feed(bytes(wire))
  restore=next(f for f in frames if f[0]==USB_RESTORE)
  starts.append(struct.unpack_from('<I',restore,1)[0]);store.close();store=Store(path)
 store.close()
 print('Agent durable restore starts:',starts,flush=True)
 subprocess.run(['g++','-std=c++17','-O1','-I'+str(root/'firmware/common/include'),str(probe/'probe.cpp'),
                *map(str,sorted((root/'firmware/common/src').glob('*.cpp'))),'-o',str(probe/'probe')],check=True)
 subprocess.run([str(probe/'probe'),*map(str,starts)],check=True)

with tempfile.TemporaryDirectory() as tmp:
 path=str(Path(tmp)/'store.db');store=Store(path);starts=[]
 for version in (3,4):
  with store: store.put_downlink(42,DG_CONFIG,version,[[MT_CONFIG,Config(version,level=version-2).encode().hex()]])
  wire=bytearray();Agent(store,wire.extend,clock=lambda:1780000000).radio_connected()
  frames=UsbDeframer().feed(bytes(wire))
  restore=next((f for f in frames if f[0]==USB_RESTORE),None)
  starts.append(struct.unpack_from('<I',restore,1)[0] if restore else 0)
  store.close();store=Store(path)
 store.close()
 print('Cold-start restore commands (0 means absent):',starts,flush=True)
 subprocess.run([str(probe/'probe'),*map(str,starts),'1'],check=True)
```

`probe.cpp`:

```cpp
// Audit-only harness around unchanged BaseRadio and the actual codecs/crypto.
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include "op/base_radio.hpp"
#include "op/bytes.hpp"
using namespace op;
static const uint8_t ranch[16]={9,8,7};
static void usb(BaseRadio& b,const std::vector<uint8_t>& m) {
 std::vector<uint8_t> wire(m.size()+m.size()/254+8);
 size_t n=usb_encode(m.data(),m.size(),wire.data()); b.usb_feed(wire.data(),n);
}
static void configure(BaseRadio& b,uint32_t start,uint16_t version) {
 b.init(5,1,ranch);
 if(start) { std::vector<uint8_t> restore(6);restore[0]=USB_RESTORE;put_u32(restore.data()+1,start);usb(b,restore); }
 Config c;c.version=version;c.level=version==3?1:2;
 uint8_t payload[Config::kLen];c.encode(payload);
 std::vector<uint8_t> m(9);m[0]=USB_DOWNLINK;put_u32(m.data()+1,42);m[5]=DG_CONFIG;
 put_u16(m.data()+6,version);m[8]=1;m.push_back(MT_CONFIG);m.push_back(Config::kLen);
 m.insert(m.end(),payload,payload+Config::kLen);usb(b,m);
}
static std::vector<uint8_t> transmit(BaseRadio& b,uint32_t upfc,uint64_t now) {
 uint8_t k[16];derive_collar_key(ranch,42,k);Aes128 key;key.set_key(k);
 FrameHeader h;h.type=MT_STATUS;h.net=5;h.src=42;h.dst=1;
 uint8_t pl[28]={0},frame[kMaxFrame];
 size_t n=frame_seal(key,h,upfc,DIR_UP,pl,sizeof pl,frame);
 b.on_rx(frame,n,RxMeta(),now);
 size_t len=0;bool sent=b.poll_tx(now+1020,frame,len);assert(sent);
 return {frame,frame+len};
}
int main(int argc,char** argv) {
 assert(argc==3 || argc==4);uint32_t first=std::strtoul(argv[1],nullptr,10), restart=std::strtoul(argv[2],nullptr,10);
 uint32_t sends=argc==4?std::strtoul(argv[3],nullptr,10):1024;
 static BaseRadio old_base,new_base;configure(old_base,first,3);
 uint32_t effective_first=old_base.frame_counter(),effective_restart=restart?restart:1;
 std::vector<uint8_t> old_frame;
 for(uint32_t i=0;i<sends;++i) {
  auto frame=transmit(old_base,i+1,1000+uint64_t(i)*30000);
  if(effective_first+i==effective_restart) old_frame=frame;
  // Intentionally never drain/persist USB output; downlink ACKs are lost too.
 }
 assert(!old_frame.empty());uint32_t actual_next=old_base.frame_counter();
 configure(old_base,restart,4);assert(old_base.frame_counter()==actual_next);
 configure(new_base,restart,4);auto new_frame=transmit(new_base,2000,1000);
 FrameHeader a,b;assert(header_read(old_frame.data(),old_frame.size(),a));
 assert(header_read(new_frame.data(),new_frame.size(),b));assert(a.fc_lo==b.fc_lo);
 uint8_t na[13],nb[13];make_nonce(a.net,a.src,effective_restart,DIR_DOWN,na);make_nonce(b.net,b.src,effective_restart,DIR_DOWN,nb);
 uint8_t k[16],pa[kMaxPayload],pb[kMaxPayload];derive_collar_key(ranch,42,k);Aes128 key;key.set_key(k);
 int la=frame_open(key,old_frame.data(),old_frame.size(),effective_restart,DIR_DOWN,pa);
 int lb=frame_open(key,new_frame.data(),new_frame.size(),effective_restart,DIR_DOWN,pb);
 assert(la==Config::kLen && lb==Config::kLen && std::memcmp(pa,pb,la)!=0);
 bool same_nonce=std::memcmp(na,nb,13)==0;assert(same_nonce);
 std::printf("{\"first_restore\":%u,\"old_radio_next_counter\":%u,\"restart_restore\":%u,"
             "\"live_radio_counter_not_lowered\":true,\"same_key_nonce\":true,\"different_plaintexts\":true,\"downlinks_without_usb_persistence\":%u,\"reused_counter\":%u}\n",
             first,actual_next,restart,sends,effective_restart);
}
```
