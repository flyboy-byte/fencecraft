#include "op/stim.hpp"

#include "op/limits.hpp"

namespace op {

void PulseSequencer::init(StimHal* hal, uint32_t ceiling_mv, uint32_t danger_mv, uint32_t charge_timeout_ms) {
  hal_ = hal;
  ceiling_mv_ = ceiling_mv;
  danger_mv_ = danger_mv > ceiling_mv + limits::VCAP_BAND_MV ? danger_mv : ceiling_mv + limits::VCAP_BAND_MV;
  charge_timeout_ms_ = charge_timeout_ms ? charge_timeout_ms : limits::CHARGE_TIMEOUT_MS;
  st_ = IDLE;
  hal_->set_arm(false);
  last_v_ = hal_->vcap_mv();
}

void PulseSequencer::finish(StimResult r) {
  hal_->set_arm(false);
  fire_req_ = false;
  result_ = r;
  st_ = IDLE;
}

void PulseSequencer::latch_fault(StimResult r) {
  hal_->set_arm(false);
  fire_req_ = false;
  result_ = r;
  fault_ = r;
  st_ = FAULT;
}

StimResult PulseSequencer::take_result() {
  StimResult r = result_;
  result_ = STIM_NONE;
  return r;
}

bool PulseSequencer::arm(uint32_t target_mv, uint64_t now) {
  if (st_ == FAULT || !hal_) return false;
  if (st_ != IDLE) return true;  // already running
  const uint32_t v = hal_->vcap_mv();
  if (v > danger_mv_) {  // self-test: over the energy ceiling before we even start
    latch_fault(STIM_FAULT_OVERVOLT);
    return false;
  }
  if (v > ceiling_mv_) return false;  // still charged from before: no new charge; IDLE's PRECHARGED check judges it
  if (target_mv > ceiling_mv_) target_mv = ceiling_mv_;
  target_mv_ = target_mv;
  fire_req_ = false;
  edge_sent_ = false;
  first_charge_ = true;
  t0_ = now;
  v_start_ = v;
  last_v_ = v;
  hal_->set_arm(true);
  st_ = CHARGING;
  return true;
}

void PulseSequencer::request_fire(uint64_t now) {
  if (st_ == CHARGING || st_ == HOLD || st_ == SETTLE) {
    fire_req_ = true;
    t_fire_req_ = now;
  } else if (st_ == IDLE) {
    edge_sent_ = false;
    result_ = STIM_ABORTED;
  }
}

void PulseSequencer::abort(uint64_t) {
  if (st_ == FAULT) return;
  if (st_ != IDLE) finish(STIM_ABORTED);
  hal_->set_arm(false);
}

void PulseSequencer::tick(uint64_t now) {
  if (!hal_) return;
  const uint32_t v = hal_->vcap_mv();
  // Over the energy ceiling at any time: latch. Between the target and this, the board's OV cut is doing its job.
  if (v > danger_mv_ && st_ != FAULT) {
    latch_fault(STIM_FAULT_OVERVOLT);
    last_v_ = v;
    return;
  }
  // A collapse with no FIRE is an uncommanded discharge (the dump is far slower than an SCR). Only judged while a
  // sequence is running (ticked every ~20 ms): after it ends the dump empties the cap on purpose, and the next tick
  // may be a second later.
  const bool running = st_ == CHARGING || st_ == HOLD || st_ == SETTLE;
  if (running && last_v_ > 50000 && v < uint32_t(float(last_v_) * limits::UNCOMMANDED_FRACTION)) {
    latch_fault(STIM_FAULT_UNCOMMANDED);
    last_v_ = v;
    return;
  }
  switch (st_) {
    case IDLE:
      // Energy with no ARM (stuck charger, failed dump): the cap must be empty within ~2 s of any sequence.
      if (v > limits::VCAP_IDLE_MAX_MV) {
        if (!idle_high_since_) idle_high_since_ = now ? now : 1;
        if (now - idle_high_since_ > limits::VCAP_IDLE_HIGH_MS) latch_fault(STIM_FAULT_PRECHARGED);
      } else {
        idle_high_since_ = 0;
      }
      break;
    case FAULT:
      break;
    case CHARGING:
      if (v >= target_mv_) {
        hal_->set_arm(false);
        uint32_t took = uint32_t(now - t0_);
        if (first_charge_) charge_ms_est_ = (charge_ms_est_ + took) / 2;
        first_charge_ = false;
        t_stop_ = now;
        st_ = fire_req_ ? SETTLE : HOLD;
      } else if (now - t0_ > charge_timeout_ms_) {
        finish(STIM_FAULT_TIMEOUT);  // not latched (owner 2026-12-11): alert, retry on the next event
      } else if (v_start_ < limits::CHARGE_RISE_MIN_MV && now - t0_ >= limits::CHARGE_RISE_MS &&
                 v < limits::CHARGE_RISE_MIN_MV) {
        finish(STIM_FAULT_NO_RISE);  // not latched (owner 2026-12-11)
      } else if (fire_req_ && now - t_fire_req_ > limits::FIRE_GRACE_MS) {
        finish(STIM_SKIPPED_BAND);
      }
      break;
    case HOLD:
      if (fire_req_) {
        st_ = SETTLE;
      } else if (v + limits::VCAP_BAND_MV < target_mv_) {
        // Drained while waiting for the scale to end: top up (the dump runs whenever CHG is low).
        ++topups_;
        t0_ = now;
        v_start_ = v;
        hal_->set_arm(true);
        st_ = CHARGING;
      }
      break;
    case SETTLE:
      if (now - t_stop_ >= limits::ARM_OFF_SETTLE_MS) {
        if (v > target_mv_ + limits::VCAP_BAND_MV) {
          // The charger runs on for as long as the CHG node holds up, so a small overshoot is normal: wait for the
          // dump to bring it into band. Still high after the limit means the charger or the dump is broken.
          // Not latched: a dump that never drains leaves the store charged, and IDLE's PRECHARGED check latches that.
          if (now - t_stop_ >= limits::OVERSHOOT_DRAIN_MS) finish(STIM_FAULT_OVERVOLT);
        } else if (v + limits::VCAP_BAND_MV < target_mv_) {
          if (now - t_fire_req_ > limits::FIRE_GRACE_MS) {
            finish(STIM_SKIPPED_BAND);
          } else {
            ++topups_;
            t0_ = now;
            v_start_ = v;
            hal_->set_arm(true);
            st_ = CHARGING;
          }
        } else {
          v_before_ = v;
          hit_base_ = hit_peak_ = hal_->hit_mv();
          hal_->fire_edge();
          edge_sent_ = true;
          t_fire_ = now;
          st_ = CHECK;
        }
      }
      break;
    case CHECK: {
      // HIT holds its peak for ~0.1 s; keep the highest reading over the check window.
      const int32_t h = hal_->hit_mv();
      if (h > hit_peak_) hit_peak_ = h;
      if (now - t_fire_ >= limits::FIRE_CHECK_MS) {
        v_after_ = v;
        delivery_ = hit_base_ < 0 || h < 0 ? DELIVERY_NO_SENSE
                    : hit_peak_ - hit_base_ >= int32_t(limits::HIT_SEEN_MIN_MV) ? DELIVERY_SEEN : DELIVERY_NOT_SEEN;
        finish(v_before_ >= v + limits::VCAP_DROP_MV ? STIM_FIRED : STIM_MISFIRE);
      }
    }
      break;
  }
  last_v_ = v;
}

ArmWave arm_schedule(uint32_t store_mv, uint32_t vbat_mv) {
  if (vbat_mv < 2700) vbat_mv = 2700;
  if (vbat_mv > 4300) vbat_mv = 4300;
  const uint32_t ton = 4640000u / vbat_mv;                              // 5.8 uH x 0.8 A / VBAT, ns
  const uint32_t vr = store_mv + 800 < 3000 ? 3000 : store_mv + 800;   // store + rectifier drop, mV
  const uint32_t toff = 47328000u / vr;                  // 5.8 uH x 10.2 x 0.8 A / Vstore, ns
  const uint32_t high = ton + ton / 4 + 100;
  uint32_t period = (ton + toff) * 13 / 10;
  if (period < high + 300) period = high + 300;
  return {period, high};
}

}  // namespace op
