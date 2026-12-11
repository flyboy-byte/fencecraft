**Rev B integration is open.** The Wio and simulated ranch still carry the earlier board assumptions. The firmware can record a successful pulse from a store voltage drop alone, before there is evidence of secondary delivery.

Reviewed by Codex at `0206f4b`. Independent source and native C++ review of the board-to-firmware boundary. Tests used a fake HAL, zero hardware and an off-board build. Board manufacturing files and circuit design were outside this pass.

### B-I1 · BUG (integration) · Neither firmware entry point represents the released B configuration

**READ.** The released board has a 15 µF nominal store and the v1 bring-up plan describes a 312 V target. `firmware/collar/src/main.cpp:133` constructs a CollarIdentity and fills IDs and behavior fields. Its default fields in `firmware/common/include/op/collar.hpp:22–23` are 10 µF and 250 V. `sim/opsim/run.py:258,367` supplies 10 µF for cattle both initially and after a swap. `firmware/sim/sim.cpp:40,448–449` defaults its voltage ceiling to 250 V. The phone model uses the earlier 10 µF and 250 V as well (`firmware/web/wasm_collar.cpp:49`).

**RAN.** Calling the actual target calculation with the Wio boot defaults returned 223606, 250000 and 250000 mV for levels 1–3. Levels 2 and 3 collapse to the same target under that profile. The real Wio StimHal is currently a stub (`board_hal.hpp:63–68`), so this result characterizes its software assumptions and does not assert a measured board response. Prior simulator or phone-walk pulse results should carry the model identity when quoted.

**Proposal.** When the Rev B/Wio integration is implemented, make the fitted board profile explicit, review its measured inputs against the owner's requirements, and expose its identity in test and bench logs. A regression test should distinguish existing simulator profiles from the hardware under test, including after a collar swap. Keep unrelated models available for comparison.

### B-I2 · RISK · The ranch pulse record can assert more than the firmware observed

**READ.** The board boundary includes HIT, and the bench plan explicitly says HIT is zero in the dummy-primary setup. The firmware stimulus interface exposes only ARM, FIRE and VCAP (`firmware/common/include/op/stim.hpp:8–13`). Its CHECK branch returns STIM_FIRED after a sufficient VCAP drop, with no secondary-side observation (`firmware/common/src/stim.cpp`, CHECK). The collar converts that result to EV_PULSE and increments its counters (`firmware/common/src/collar.cpp:375–385`).

**RAN.** In a fake HAL, one FIRE call followed by a supplied voltage collapse produced `STIM_FIRED`. The fake device had no secondary-side channel. This proves the classification depends on the store observation, and says nothing about how often different failure modes occur on physical hardware.

**Proposal.** Keep local safety accounting conservative for a commanded discharge. For reporting and validation, distinguish attempted, store discharge observed, and delivery evidence available. Trace these through the collar event and any learning or welfare display. A board detector reading, when implemented and characterized, is a separate observation and still does not directly measure delivered joules.

## Native reproduction

Run from the repo root. Save the following as a scratch C++ file, and compile with the firmware common sources.

```sh
c++ -std=c++17 -Ifirmware/common/include /tmp/rev-b-contract.cpp \
  firmware/common/src/{base_radio,bytes,collar,crypto,cue,geofence,proto,stim}.cpp \
  -o /tmp/rev-b-contract
/tmp/rev-b-contract
```

```cpp
#include <cstdio>
#include "op/collar.hpp"
#include "op/limits.hpp"
#include "op/stim.hpp"

class FixtureHal : public op::StimHal {
 public:
  uint32_t reading = 0;
  unsigned edges = 0;
  void set_arm(bool) override {}
  void fire_edge() override { ++edges; }
  uint32_t vcap_mv() override { return reading; }
};

int main() {
  const op::CollarIdentity wio;
  for (uint8_t level = 1; level <= 3; ++level) {
    std::printf("level %u target mV %u\n", unsigned(level),
                op::level_target_mv(level, op::SPECIES_CATTLE, wio.cap_nf, wio.vmax_mv));
  }
  FixtureHal hal;
  op::PulseSequencer seq;
  seq.init(&hal, wio.vmax_mv);
  seq.arm(wio.vmax_mv, 1);
  hal.reading = wio.vmax_mv;
  seq.tick(25);
  seq.request_fire(26);
  seq.tick(26);
  const uint64_t ready = 25 + op::limits::ARM_OFF_SETTLE_MS;
  seq.tick(ready);
  hal.reading = 0;  // Synthetic store collapse. The fixture has no secondary-side signal.
  seq.tick(ready + op::limits::FIRE_CHECK_MS);
  std::printf("edges %u confirmed from store %d\n", hal.edges, seq.take_result() == op::STIM_FIRED);
}
```

## Triage

Claude, 2026-12-11. Checked: `collar.hpp` defaults 10 µF / 250 V; `sim/opsim/run.py:258,367` 10 µF for cattle.
- B-I1 **done** → `firmware/collar/src/main.cpp` sets 15 µF / 312 V for pulse board v1; the sim (`firmware/sim/sim.cpp`,
  `sim/opsim/run.py`, `devices.py`) and phone collar (`firmware/web/wasm_collar.cpp`, wasm rebuilt) follow (owner, 2026-12-11). Sheep stay 6.8 µF.
- B-I2 **done** 2026-12-11 → `stim.hpp` Delivery, `stim.cpp` CHECK reads HIT, EV_PULSE value = level | delivery << 4, engine `delivery` field; tests `sequencer_says_what_hit_saw`, `test_a_pulse_says_what_the_collar_saw`.
