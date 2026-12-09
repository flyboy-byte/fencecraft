// Pulse sequencer for the SCR capacitor-discharge stage (stimulus-scope §8, hardware/stimulus/DESIGN.md §4).
// Every way out of this class that is not a clean, checked FIRE ends with ARM off and no pulse.
#pragma once
#include <cstdint>

namespace op {

class StimHal {
 public:
  virtual ~StimHal() = default;
  virtual void set_arm(bool on) = 0;  // start/stop the ARM square wave
  virtual void fire_edge() = 0;       // one FIRE edge
  virtual uint32_t vcap_mv() = 0;     // divider B readback
};

enum StimResult : uint8_t {
  STIM_NONE = 0, STIM_FIRED, STIM_MISFIRE, STIM_ABORTED, STIM_SKIPPED_BAND,
  STIM_FAULT_TIMEOUT, STIM_FAULT_OVERVOLT, STIM_FAULT_UNCOMMANDED, STIM_FAULT_PRECHARGED,
  STIM_FAULT_NO_RISE,  // V_CAP did not rise while charging: shorted output switch or store
};

class PulseSequencer {
 public:
  enum State : uint8_t { IDLE, CHARGING, HOLD, SETTLE, CHECK, FAULT };

  void init(StimHal* hal, uint32_t ceiling_mv);
  bool arm(uint32_t target_mv, uint64_t now_ms);  // false if faulted or the cap is already charged
  void request_fire(uint64_t now_ms);
  void abort(uint64_t now_ms);
  void tick(uint64_t now_ms);  // call every <= 20-50 ms while active, and on every wake

  State state() const { return st_; }
  bool faulted() const { return st_ == FAULT; }
  bool busy() const { return st_ != IDLE && st_ != FAULT; }
  // Takes the result of the last finished sequence (STIM_NONE if none since the last call).
  StimResult take_result();
  StimResult fault_reason() const { return fault_; }
  uint32_t expected_charge_ms() const { return charge_ms_est_; }
  uint32_t v_before_mv() const { return v_before_; }
  uint32_t v_after_mv() const { return v_after_; }
  uint32_t topups() const { return topups_; }
  void clear_fault_for_service() { st_ = IDLE; fault_ = STIM_NONE; }

 private:
  void finish(StimResult r);
  void latch_fault(StimResult r);

  StimHal* hal_ = nullptr;
  State st_ = IDLE;
  uint32_t ceiling_mv_ = 0, target_mv_ = 0;
  uint64_t t0_ = 0, t_stop_ = 0, t_fire_req_ = 0, t_fire_ = 0;
  uint32_t v_start_ = 0;  // V_CAP when this charge began (charge-rise rule)
  bool fire_req_ = false;
  bool first_charge_ = false;
  uint64_t idle_high_since_ = 0;
  uint32_t last_v_ = 0, v_before_ = 0, v_after_ = 0;
  uint32_t charge_ms_est_ = 1000;
  uint32_t topups_ = 0;
  StimResult result_ = STIM_NONE, fault_ = STIM_NONE;
};

}  // namespace op
