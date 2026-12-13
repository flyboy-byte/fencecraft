// Pulse sequencer for the SCR capacitor-discharge stage (stimulus-scope §8, hardware/stimulus/archive/DESIGN-2026-12-08.md §4).
// Every way out of this class that is not a clean, checked FIRE ends with ARM off and no pulse.
#pragma once
#include <cstdint>

#include "op/limits.hpp"

namespace op {

class StimHal {
 public:
  virtual ~StimHal() = default;
  virtual void set_arm(bool on) = 0;  // start/stop the ARM square wave
  virtual void fire_edge() = 0;       // one FIRE edge
  virtual uint32_t vcap_mv() = 0;     // divider B readback
  // HIT: the delivery shunt's peak hold (pulse board v1 B11: 0.1 ohm on the secondary return, BAT54 into 100 nF,
  // ~0.1 s decay). -1: this board has no delivery sense.
  virtual int32_t hit_mv() { return -1; }
};

// What the collar saw of a pulse it fired (Codex #100 B-I2). The store dropping says the SCR conducted; only HIT says
// current came back through the electrodes. Neither measures joules delivered.
enum Delivery : uint8_t { DELIVERY_NO_SENSE = 0, DELIVERY_SEEN = 1, DELIVERY_NOT_SEEN = 2 };

enum StimResult : uint8_t {
  STIM_NONE = 0, STIM_FIRED, STIM_MISFIRE, STIM_ABORTED, STIM_SKIPPED_BAND,
  STIM_FAULT_TIMEOUT, STIM_FAULT_OVERVOLT, STIM_FAULT_UNCOMMANDED, STIM_FAULT_PRECHARGED,
  STIM_FAULT_NO_RISE,  // V_CAP did not rise while charging: shorted output switch or store
  STIM_FAULT_NV_SAVE,  // the pulse history could not be saved before FIRE (Codex PR #113 F2): no FIRE, fail closed
};

class PulseSequencer {
 public:
  enum State : uint8_t { IDLE, CHARGING, HOLD, SETTLE, CHECK, FAULT };

  // ceiling_mv: the highest charge target (species energy and the board's vmax). danger_mv: a reading above it latches
  // (no pulses until reset): the species energy ceiling (#113), not vmax, because the board's own OV cut (322-345 V)
  // already holds the store below it; 0 = ceiling + band. charge_timeout_ms: per collar from bring-up (T4★); 0 = the
  // compiled default. Proportionality review 2026-12-11 P2/P3 (docs/audits/proportionality-claude-2026-12-11.md).
  void init(StimHal* hal, uint32_t ceiling_mv, uint32_t danger_mv = 0, uint32_t charge_timeout_ms = 0);
  bool arm(uint32_t target_mv, uint64_t now_ms);  // false if faulted or the cap is already charged
  void request_fire(uint64_t now_ms);
  void abort(uint64_t now_ms);
  void tick(uint64_t now_ms);  // call every <= 20-50 ms while active, and on every wake

  State state() const { return st_; }
  bool faulted() const { return st_ == FAULT; }
  // A FIRE edge went out in this sequence (set at the edge, cleared at arm). The budget is spent on the edge, not on the
  // V_CAP drop: a partial discharge reads MISFIRE and an abort after the edge reads ABORTED (Codex PR #113 F1).
  bool edge_sent() const { return edge_sent_; }
  // A fault found outside the sequencer (STIM_FAULT_NV_SAVE): ends this sequence with no FIRE, not latched.
  // Latched (no pulses until reboot) only when the board is dangerous: over voltage, charged with no ARM, or V_CAP
  // falling with no FIRE. A slow charge, no rise or a failed save alert and retry on the next event (owner 2026-12-11).
  void fail(StimResult r) { finish(r); }
  bool busy() const { return st_ != IDLE && st_ != FAULT; }
  // Takes the result of the last finished sequence (STIM_NONE if none since the last call).
  StimResult take_result();
  StimResult fault_reason() const { return fault_; }
  uint32_t expected_charge_ms() const { return charge_ms_est_; }
  uint32_t v_before_mv() const { return v_before_; }
  uint32_t v_after_mv() const { return v_after_; }
  uint32_t topups() const { return topups_; }
  Delivery delivery() const { return delivery_; }  // of the last STIM_FIRED
  int32_t hit_peak_mv() const { return hit_peak_; }
  void clear_fault_for_service() { st_ = IDLE; fault_ = STIM_NONE; }

 private:
  void finish(StimResult r);
  void latch_fault(StimResult r);

  StimHal* hal_ = nullptr;
  State st_ = IDLE;
  uint32_t ceiling_mv_ = 0, target_mv_ = 0, danger_mv_ = 0, charge_timeout_ms_ = limits::CHARGE_TIMEOUT_MS;
  uint64_t t0_ = 0, t_stop_ = 0, t_fire_req_ = 0, t_fire_ = 0;
  uint32_t v_start_ = 0;  // V_CAP when this charge began (charge-rise rule)
  bool fire_req_ = false;
  bool first_charge_ = false;
  bool edge_sent_ = false;
  uint64_t idle_high_since_ = 0;
  uint32_t last_v_ = 0, v_before_ = 0, v_after_ = 0;
  uint32_t charge_ms_est_ = 1000;
  uint32_t topups_ = 0;
  int32_t hit_base_ = -1, hit_peak_ = -1;
  Delivery delivery_ = DELIVERY_NO_SENSE;
  StimResult result_ = STIM_NONE, fault_ = STIM_NONE;
};

// ARM wave for pulse board v1's flyback (hardware/stimulus/sim/charger.py f_sched): boundary mode with 30 % margin. High
// long enough for the 0.8 A cut to end each pulse; period long enough for the core to reset into the store. ~45 kHz at
// 0 V, ~500 kHz near 300 V. A fixed 40 kHz settles near ~265 V against the board's own 1.88 Mohm of dividers and lamp
// (audit/FINDINGS-B-premortem-codex-2026-12-11.md CP1). Constants: T1 5.8 uH at 0.8 A bias, 1:10.2 (TDK datasheet).
struct ArmWave { uint32_t period_ns, high_ns; };
ArmWave arm_schedule(uint32_t store_mv, uint32_t vbat_mv);

}  // namespace op
