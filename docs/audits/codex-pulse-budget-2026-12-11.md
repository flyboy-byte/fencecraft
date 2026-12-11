**Verdict: I would not ship the pulse-enabled collar firmware at this commit: partial discharges classified as misfires bypass pulse accounting, and failed history writes allow the daily budget to reset after reboot.**

**Commit:** `81fb1d7d7f88322a6b57eb5114a903dc6b8e271b` · **Reviewer:** Codex · **Date:** 2026-12-11.

Continuation of the owner’s pre-order failure review, in a separate PR from #111/#112. This pass follows the board/firmware boundary into the real collar’s safety accounting. It does not invalidate the corrected manufacturing checks, demonstrate a copper defect, or establish a need for another PCB. The working main checkout had active hardware changes; none were changed or included in this review.

## Coverage

| Area | Covered? | Evidence |
|---|---|---|
| Pulse result classification versus HIT | yes | Native `PulseSequencer`, synthetic partial-discharge readback with current evidence |
| Real collar pulse/event/day accounting | yes | Native `Collar`, its actual cue engine, config, history persistence and sequencer; normal-discharge control versus partial-discharge fault |
| Failure to save pulse history | yes | Existing fake HAL’s NV_PULSES write-failure hook, normal discharges, boot a fresh Collar using unchanged fake flash |
| Hardware delivery/animal response | no | No physical board, output transformer, electrodes or animal trial |
| Manufacturing files/current hardware edits | no new pass | Prior manufacturing checks remain their own evidence; this pass changes no design |

The fault injection is a software boundary test, not a simulated-ranch demonstration or a claim about normal animal behavior. Its path is a repeatable synthetic GPS input to exercise safety limits; no result is presented as representative containment performance.

## Findings

### F1. Partial discharge with HIT seen is classified MISFIRE and consumes no pulse budget

- **Severity:** BLOCKER — defeats the compile-time pulse-budget/minimum-interval protections under the reproduced fault inputs.
- **Evidence:** RAN / READ; physical interpretation explicitly conditional.
- **Where:** `firmware/common/src/stim.cpp:155–163`; `firmware/common/src/collar.cpp:374–388`; `firmware/common/src/cue.cpp:201–206,236–251`; `firmware/common/include/op/limits.hpp:8–11,85–87`.

The sequencer separately observes delivery, but chooses STIM_FIRED solely when VCAP falls by at least 50 V. A smaller drop produces STIM_MISFIRE even when its own HIT logic returns DELIVERY_SEEN. `Collar` then passes `fired=false` to `on_pulse_result`; event/home counts and rolling pulse history advance only for `fired=true`. Misfire is logged without consuming that budget or latching a stimulus fault. Its event value carries the pre-FIRE voltage encoding, not the DELIVERY_SEEN observation. The caps consult that history, so repeated partial discharges can remain eligible.

**Single-sequence native reproduction:** the fake HAL charges the store, presents a 183→150 V drop on FIRE and a HIT peak starting at 400 mV and decaying with a 100 ms time constant during the check window. The unchanged sequencer returns:

```
single partial: result=2 delivery=1 before_mV=183000 after_mV=150000
```

Here result 2 is STIM_MISFIRE and delivery 1 is DELIVERY_SEEN. For a 15 uF store, the supplied voltage drop corresponds to about **82.4 mJ removed from the store**: `0.5*15e-6*(183^2-150^2)`. This is not a measured delivered energy; the probe deliberately supplies a possible partial-discharge readback and independent HIT evidence. It does not model or claim a particular failure probability in T2/SCR/electrodes.

**Full native collar reproduction:** current Wio-relevant identity (cattle, 15 uF, 312 V, track motion mode 1), valid fixes, 90% battery, level 1 and valid six-second audio setting. Repeat a continuous synthetic 1 m/s out-and-back path with calm inside between cycles, all within about 80 minutes of one 24-hour window. The fixture reports the partial-discharge fault only through the HAL; it does not modify cue decisions or counters. Control and fault differ only in the post-FIRE voltage.

```
normal:  FIRE_edges=20 recorded_pulses=20 misfires=0  history_count=20 persisted_count=20 min_interval_ms=6100 faulted=0
partial: FIRE_edges=37 recorded_pulses=0  misfires=37 history_count=0  persisted_count=0  min_interval_ms=3750 faulted=0
```

The normal control respects the daily cap. Under partial-discharge/HIT inputs, 37 FIRE edges occur with none charged to the budget, and the shortest command interval is below the compile-time 5 s minimum. These are **command counts under fault injection**, not 37 measured animal shocks. The report’s concern is that the software permits them despite its own positive delivery observation and supplied energy loss.

**Smallest fix (proposal):** separate diagnostic success from conservative safety consumption. A commanded potentially energizing discharge must not become budget-free merely because its voltage drop misses the success threshold. Reserve/consume the applicable event, daily and interval budget at an appropriate pre-FIRE boundary; retain FIRED/MISFIRE/HIT as diagnostic observations. The owner/implementer should choose the exact semantics. Do not raise any hard limit or reduce the success threshold just to pass this test. Verify partial delivery, no delivery, ambiguous sensing and normal delivery.

**Assumptions:** abstract HAL inputs intentionally represent a partial/uncertain discharge. No claim that this exact waveform occurs on the unbuilt board. Positive HIT is evidence that the firmware itself calls seen; it is not a joule measurement.

### F2. A failed NV_PULSES save is ignored, so a reboot restores an empty daily budget

- **Severity:** BLOCKER — the persisted rolling 24-hour limit is bypassed under a reproduced storage failure/reboot.
- **Evidence:** RAN / READ.
- **Where:** `firmware/common/src/collar.cpp:62,377–379`; `firmware/common/src/stim.cpp:149–163`; `firmware/docs/firmware-spec.md:65,95`.

Pulse history is saved after the sequencer returns a result, and the Boolean result of `nv_save(NV_PULSES,...)` is ignored. When all other writes succeed but that key fails, the RAM budget correctly stops at 20. The flash budget remains absent/old. A fresh collar object boots from the same flash, treats absent history as empty, and becomes eligible again. There is no stimulus fault or SAFE transition for the failed history write in this path.

**Native reproduction:** use the same normal-discharge control with only the existing FakeCollarHal `fail_key=NV_PULSES` hook enabled. All other fake NV saves continue to work. After the first 20 FIRE commands, boot a fresh `Collar` against the same fake NV storage and supply two more synthetic out-and-back cycles. GPS time continues, so all commands remain within the same 24-hour window.

```
save succeeds:  FIRE_edges=20 history_count=20 persisted_count=20
then reboot:   additional_edges=0 total_edges=20 new_history=20 safe=0

save fails:    FIRE_edges=20 history_count=20 persisted_count=0 faulted=0
then reboot:   additional_edges=6 total_edges=26 new_history=6 safe=0
```

This reproduces lost accounting rather than assuming that every reset clears history: the save-success control preserves the cap across the identical restart.

**Smallest fix (proposal):** make safety-budget persistence a checked prerequisite to the next potentially energizing FIRE, and fail closed if durable accounting cannot be confirmed. A pre-FIRE reservation also addresses the read-visible crash window between `hal_->fire_edge()` and the later result/history save; that crash window was identified by source ordering here, not separately power-cut-tested. Recovery/clearance semantics need deliberate treatment so a reboot or service operation cannot silently erase a consumed budget. Preserve existing hard caps.

**Assumptions:** the HAL may return false for a write, as its interface and existing fixture permit. No failed-flash rate or physical power-loss behavior was measured. The native restart constructs a fresh Collar; it is not a Wio reset test.

## Reproduce both findings

The following is a self-contained probe using the unchanged native common sources. The base fake HAL is copied from `firmware/common/tests/test_collar.cpp`; added behavior supplies charge/discharge readings, observes FIRE commands and uses its existing write-failure hook. No repository source files are edited.

Save as `/tmp/accounting_probe.cpp`:

```cpp
#include <cstring>
#include <map>
#include <vector>
#include <cmath>
#include <cstdio>
#include <algorithm>
#include "op/bytes.hpp"
#include "op/collar.hpp"
using namespace op;
constexpr int32_t LAT0 = 340000000, LON0 = -1060000000;

struct FakeCollarHal : CollarHal, RadioHal, StimHal {
  uint64_t now = 1000, rx_end = 0, tx_end = 0;
  bool gnss = false, dropout = false, moving = true;
  uint64_t on_at = 0, last_fix = 0;
  float x_m = 0, y_m = 0;
  float speed = 0, course = 0;  // what the fix says she is doing (Doppler)
  std::map<uint8_t, std::vector<uint8_t>> nv;

  uint64_t now_ms() override { return now; }
  void gnss_power(bool on) override {
    if (on && !gnss) on_at = now;
    gnss = on;
  }
  bool gnss_poll(GnssFix& f) override {
    if (!gnss || dropout || now - on_at < 3000 || now - last_fix < 1000) return false;
    last_fix = now;
    f = GnssFix();
    f.valid = true;
    f.time_s = 1000000 + uint32_t(now / 1000);
    f.lat_e7 = LAT0 + int32_t(y_m / 0.0111195f);
    f.lon_e7 = LON0 + int32_t(x_m / (0.0111195f * 0.8290f));
    f.hdop = 0.9f;
    f.sats = 10;
    f.speed_mps = speed;
    f.course_deg = course;
    f.at_ms = now;
    return true;
  }
  RadioHal& radio() override { return *this; }
  StimHal& stim() override { return *this; }
  void buzzer(uint16_t) override {}
  uint8_t batt = 90;
  uint8_t battery_pct() override { return batt; }
  uint16_t solar_mv() override { return 0; }
  int8_t temp_c() override { return 20; }
  bool charging() override { return false; }
  bool imu_moved() override { return moving; }
  bool nv_load(uint8_t k, uint8_t* b, size_t n) override {
    auto it = nv.find(k);
    if (it == nv.end() || it->second.size() < n) return false;
    std::memcpy(b, it->second.data(), n);
    return true;
  }
  int fail_key = -1;  // a flash write to this key fails (#102)
  bool nv_save(uint8_t k, const uint8_t* b, size_t n) override {
    if (int(k) == fail_key) return false;
    nv[k].assign(b, b + n);
    return true;
  }
  uint32_t rand32() override { return 12345; }
  std::vector<uint64_t> sent;  // when each frame went out
  bool send(const uint8_t*, size_t) override {
    sent.push_back(now);
    tx_end = now + 100;
    return true;
  }
  bool busy() override { return now < tx_end; }
  void listen_after_tx(uint32_t d, uint32_t w) override { rx_end = tx_end + d + w; }
  void extend_rx(uint32_t) override {}
  bool rx_open() override { return now < rx_end; }
  std::vector<std::vector<uint8_t>> rxq;
  int recv(uint8_t* b, size_t max, RxMeta&) override {
    if (rxq.empty()) return 0;
    auto f = rxq.front();
    rxq.erase(rxq.begin());
    size_t n = f.size() < max ? f.size() : max;
    std::memcpy(b, f.data(), n);
    return int(n);
  }
  void set_arm(bool) override {}
  void fire_edge() override {}
  uint32_t vcap_mv() override { return 0; }

  // A square fence of the given half size, active now, stored as a collar would have saved it.
  void store_fence(uint8_t key, float half_m, uint16_t version, uint32_t active_from) {
    static Fence f;
    f = Fence();
    f.origin_lat = LAT0;
    f.origin_lon = LON0;
    f.zone_width_dm = 150;
    f.active_from = active_from;
    f.n_polys = 1;
    const int32_t h = int32_t(half_m * 10);
    const int32_t xs[] = {-h, h, h, -h}, ys[] = {-h, -h, h, h};
    f.poly[0].n = 4;
    for (int i = 0; i < 4; ++i) { f.poly[0].x_dm[i] = xs[i]; f.poly[0].y_dm[i] = ys[i]; }
    f.frame.init(LAT0, LON0);
    f.valid = true;
    std::vector<uint8_t> b(8 + kMaxFenceBlob);
    size_t n = fence_encode(f, b.data() + 8, kMaxFenceBlob);
    put_u16(b.data(), version);
    put_u16(b.data() + 2, uint16_t(n));
    put_u32(b.data() + 4, crc32(b.data() + 8, n));
    b.resize(8 + n);
    nv[key] = b;
  }
};


struct PartialHal : FakeCollarHal {
 bool arm_on=false, partial=true;
 float v=0;
 uint64_t at=now, off_at=0, fired_at=0;
 std::vector<uint64_t> edges;
 void update(){
  uint64_t dt=now-at;at=now;
  if(arm_on)v=std::min(183000.f,v+400.f*float(dt));
  else if(now>off_at+200)v*=std::exp(-float(dt)/300.f);
 }
 void set_arm(bool on) override {update();if(arm_on&&!on)off_at=now;arm_on=on;}
 void fire_edge() override {update();fired_at=now;edges.push_back(now);v=partial?150000.f:0.f;}
 uint32_t vcap_mv() override {update();return uint32_t(v);}
 int32_t hit_mv() override {return fired_at&&now-fired_at<=80?int32_t(400.f*std::exp(-float(now-fired_at)/100.f)):0;}
};
void run_case(bool partial,bool fail_save=false){
 PartialHal h;h.partial=partial;if(fail_save)h.fail_key=NV_PULSES;Collar c;
 h.store_fence(NV_FENCE,100,1,0);
 Config cfg;cfg.level=1;cfg.audio_scale_s=6;uint8_t cb[Config::kLen];cfg.encode(cb);
 h.nv[NV_CONFIG]=std::vector<uint8_t>(cb,cb+Config::kLen);
 CollarIdentity id;id.id=7;id.cap_nf=15000;id.vmax_mv=312000;id.motion_mode=1;id.gnss_mode=0;
 c.boot(&h,id);uint64_t next=h.now;const uint64_t start=h.now;
 for(;h.now<start+4810000;h.now+=10){
  uint64_t walked=h.now>start+10000?h.now-start-10000:0;
  uint64_t phase=walked%400000;
  if(phase<150000){h.x_m=float(phase)/1000.f;h.speed=walked?1.f:0.f;h.course=90;}
  else if(phase<300000){h.x_m=300.f-float(phase)/1000.f;h.speed=1.f;h.course=270;}
  else {h.x_m=0;h.speed=0;}
  if(h.now>=next)next=c.wake();
 }
 uint64_t gap=UINT64_MAX;for(size_t i=1;i<h.edges.size();++i)gap=std::min(gap,h.edges[i]-h.edges[i-1]);
 PulseHistory saved{};bool have=h.nv_load(NV_PULSES,reinterpret_cast<uint8_t*>(&saved),sizeof saved);
 std::printf("fail_save=%d partial=%d FIRE_edges=%zu recorded_pulses=%u misfires=%u history_count=%u persisted_count=%u min_interval_ms=%llu faulted=%d\n",fail_save,partial,h.edges.size(),c.pulses_total(),c.misfires(),c.pulse_history().n,have?saved.n:0,(unsigned long long)gap,c.stim_faulted());
 if(!partial){
  size_t before=h.edges.size();Collar restarted;restarted.boot(&h,id);uint64_t next2=h.now;uint64_t restart=h.now;
  for(;h.now<restart+800000;h.now+=10){
   uint64_t phase=(h.now-restart)%400000;
   if(phase<150000){h.x_m=float(phase)/1000.f;h.speed=phase?1.f:0.f;h.course=90;}
   else if(phase<300000){h.x_m=300.f-float(phase)/1000.f;h.speed=1;h.course=270;}
   else {h.x_m=0;h.speed=0;}
   if(h.now>=next2)next2=restarted.wake();
  }
  std::printf("fail_save=%d reboot: additional_edges=%zu total_edges=%zu new_history=%u safe=%u\n",fail_save,h.edges.size()-before,h.edges.size(),restarted.pulse_history().n,restarted.safe_reason());
 }
}
void single_sequence(){
 PartialHal h;h.now=1;h.at=1;PulseSequencer seq;seq.init(&h,312000);seq.arm(183000,h.now);bool asked=false;
 for(;h.now<2000;h.now+=20){seq.tick(h.now);if(!asked&&seq.state()==PulseSequencer::HOLD){seq.request_fire(h.now);asked=true;}if(asked&&!seq.busy())break;}
 std::printf("single partial: result=%u delivery=%u before_mV=%u after_mV=%u\n",unsigned(seq.take_result()),unsigned(seq.delivery()),seq.v_before_mv(),seq.v_after_mv());
}
int main(){single_sequence();run_case(false);run_case(true);run_case(false,true);}
```

Compile and run from the repo root:

```sh
c++ -std=c++17 -Ifirmware/common/include /tmp/accounting_probe.cpp \
  firmware/common/src/base_radio.cpp firmware/common/src/bytes.cpp \
  firmware/common/src/collar.cpp firmware/common/src/crypto.cpp \
  firmware/common/src/cue.cpp firmware/common/src/geofence.cpp \
  firmware/common/src/proto.cpp firmware/common/src/stim.cpp \
  -o /tmp/accounting_probe
/tmp/accounting_probe
```

Outputs contain `fail_save`/`partial` flags before the values summarized above. No full suite, trial batch, release, deploy or physical test was run. Intermediate source instrumentation used to inspect result flow was scratch-only; the reported numbers and code above use the unchanged production sources.

## Triage

| Finding | Status | Where it went / why |
|---|---|---|
| F1 | open | Conservative accounting for partial/uncertain discharge; owner/implementer decision |
| F2 | open | Checked durable pulse budget before FIRE; owner/implementer decision |

## Triage (Claude, 2026-12-11): both confirmed in the code and fixed (1a2b1bc); owner not yet asked about the semantics
- **F1 fixed:** the budget now follows the FIRE edge, not the V_CAP drop. `PulseSequencer::edge_sent()` is set at the edge and
  cleared at `arm()`; `Collar` passes it to `on_pulse_result`, so MISFIRE, and ABORTED after the edge (a third path found
  while fixing: `abort()` during CHECK), spend the budget too. FIRED/MISFIRE/HIT stay diagnostics. Codex's probe on the fix:
  partial-discharge case 37 → **20** FIRE edges, history 20, shortest interval 6.1 s (≥ 5 s).
- **F2 fixed:** on `CMD_FIRE` the collar saves the history with this pulse's entry **before** asking the sequencer to fire; a
  failed save latches `STIM_FAULT_NV_SAVE` (no FIRE; the collar goes SAFE). The result then adds the same entry in RAM; with
  no edge, the next save drops it (a failure there leaves one pulse too many on flash: the safe side). This also closes the
  reset-after-edge window. Codex's probe: failed save → **0** FIRE edges, faulted; after a reboot still 0, SAFE.
- Owner 2026-12-11: keep SAFE on a failed save (CHOSEN). Claude's other choice (PROPOSED): a reserved pulse that never fires is only dropped by the next save; a
  failed history save latches a stimulus fault, so the collar is SAFE (no sound, no pulse) until a reboot; the next pulse after that tries the save again. A flash that stays bad keeps it SAFE.
- New host test `sequencer_edge_sent_spends_the_budget`, 67/67. Wio build with `FC_PULSE_BOARD=y` OK. Not run on a board.
- `firmware/docs/firmware-spec.md` budget line updated.
