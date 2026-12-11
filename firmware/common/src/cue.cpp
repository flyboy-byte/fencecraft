#include "op/cue.hpp"

#include <cmath>

#include "op/proto.hpp"

namespace op {

void HeadingFilter::reset() { *this = HeadingFilter(); }

HeadingFilter::Out HeadingFilter::update(uint64_t t_ms, float speed, float course_deg, Vec2 outward) {
  const float rad = course_deg * 3.14159265f / 180.0f;
  Vec2 v{speed * std::sin(rad), speed * std::cos(rad)};
  ema_ = have_ ? 0.5f * ema_ + 0.5f * speed : speed;
  have_ = true;
  out_.speed = ema_;
  out_.out_component = dot(v, outward);
  const bool moving = ema_ >= limits::MOVING_SPEED_MPS;
  const bool cond = moving && out_.out_component >= limits::OUTWARD_FRACTION * speed;
  if (cond) {
    in_n_ = 0;
    if (out_n_ < 255) ++out_n_;
    if (out_n_ >= limits::HEADING_CONFIRM_FIXES) out_.outward = true;
  } else {
    out_n_ = 0;
    if (in_n_ < 255) ++in_n_;
    if (in_n_ >= limits::HEADING_CONFIRM_FIXES) out_.outward = false;
  }
  if (moving) {
    slow_since_ = 0;
    out_.stationary = false;
  } else {
    if (slow_since_ == 0) slow_since_ = t_ms ? t_ms : 1;
    out_.stationary = (t_ms - slow_since_) >= limits::STATIONARY_MS;
  }
  return out_;
}

const Vec2* TrackFilter::at_or_before(uint64_t t, uint64_t& found_t) const {
  // Newest sample no newer than t; else the oldest held.
  for (int k = 0; k < n_; ++k) {
    int i = (head_ + kN - 1 - k) % kN;
    if (t_[i] <= t) { found_t = t_[i]; return &p_[i]; }
  }
  if (!n_) return nullptr;
  int oldest = (head_ + kN - n_) % kN;
  found_t = t_[oldest];
  return &p_[oldest];
}

HeadingFilter::Out TrackFilter::update(uint64_t t, Vec2 pos, Vec2 outward, bool imu_recent, uint32_t window_ms,
                                       float dist_m, Vec2 vel) {
  p_[head_] = pos;
  v_[head_] = vel;
  t_[head_] = t;
  head_ = uint8_t((head_ + 1) % kN);
  if (n_ < kN) ++n_;
  out_ = HeadingFilter::Out();
  out_.stationary = !imu_recent;
  uint64_t t_long = 0, t_short = 0;
  const Vec2* a = at_or_before(t > window_ms ? t - window_ms : 0, t_long);
  const Vec2* b = at_or_before(t > limits::TRACK_SHORT_MS ? t - limits::TRACK_SHORT_MS : 0, t_short);
  if (!a || t - t_long < window_ms / 2) return out_;  // not enough track yet
  const Vec2 d = pos - *a;
  const float span = float(t - t_long) / 1000.0f;
  out_.speed = length(d) / span;
  const float out_long = dot(d, outward);
  out_.out_component = out_long / span;
  const float out_short = b ? dot(pos - *b, outward) : 0.0f;
  // The receiver's Doppler velocity over the same window must agree: drift moves the position, not the Doppler.
  // And she is still going out now: a cow that walked out and stopped keeps a long window full of walking for 45 s
  // (sim re-run of lab job 000192, 2026-12-07: a second pulse 10 s after she stopped).
  Vec2 vsum{0, 0}, vrecent{0, 0};
  int vn = 0, rn = 0;
  const uint64_t t_recent = t > limits::TRACK_SHORT_MS ? t - limits::TRACK_SHORT_MS : 0;
  for (int k = 0; k < n_; ++k) {
    int i = (head_ + kN - 1 - k) % kN;
    if (t_[i] < t_long) break;
    vsum = vsum + v_[i];
    ++vn;
    if (t_[i] >= t_recent) {
      vrecent = vrecent + v_[i];
      ++rn;
    }
  }
  const float v_out = vn ? dot(vsum, outward) / float(vn) : 0.0f;
  const float v_now = rn ? dot(vrecent, outward) / float(rn) : 0.0f;
  const bool doppler_agrees = v_out >= limits::TRACK_DOPPLER_FRACTION * (dist_m / span) &&
                              v_out >= limits::TRACK_DOPPLER_FRACTION * out_.out_component &&
                              v_now >= limits::TRACK_NOW_MPS;
  // Not going back now (a cow that turned around clears within seconds, even with the long window still outward).
  out_.outward = imu_recent && out_long >= dist_m && out_short >= -limits::TRACK_BACK_M && doppler_agrees;
  return out_;
}

void PulseHistory::add(uint32_t now_s) {
  t[head] = now_s;
  head = uint8_t((head + 1) % limits::PULSE_MAX_PER_DAY);
  if (n < limits::PULSE_MAX_PER_DAY) ++n;
}

uint8_t PulseHistory::count_24h(uint32_t now_s) const {
  uint8_t c = 0;
  for (uint8_t i = 0; i < n; ++i) {
    uint8_t k = uint8_t((head + limits::PULSE_MAX_PER_DAY - 1 - i) % limits::PULSE_MAX_PER_DAY);
    // A pulse "in the future" (clock went backwards) counts, so a bad clock can never free up pulses.
    if (t[k] > now_s || now_s - t[k] < limits::PULSE_WINDOW_S) ++c;
  }
  return c;
}

uint32_t PulseHistory::last() const {
  return n ? t[(head + limits::PULSE_MAX_PER_DAY - 1) % limits::PULSE_MAX_PER_DAY] : 0;
}

void CueEngine::reset(CueState s) {
  *this = CueEngine();
  state_ = s;
}

void CueEngine::enter_idle(const CueInputs& in, bool keep_event) {
  state_ = CueState::IDLE;
  armed_ = false;
  idle_since_ms_ = in.now_ms;
  if (!keep_event) {
    zone_ = 0;
    event_pulses_ = 0;
  }
}

void CueEngine::start_audio(const CueInputs& in) {
  state_ = CueState::WARN;
  audio_start_ms_ = in.now_ms;
  armed_ = false;
  ++audio_cues_;
}

void CueEngine::enter_escaped(const CueInputs& in) {
  state_ = CueState::ESCAPED;
  armed_ = false;
  escaped_at_ms_ = in.now_ms;
  home_pulses_ = 0;
  guiding_ = false;
  away_turns_ = 0;
}

// She is out. Each turn further away starts the sound and each turn back or stop ends it, which is what tells her the
// way. The warnings are remembered across turns: after RETURN_SOUND_TURNS of them, the next turn is a short beep and the
// pulse. Only past RETURN_MARGIN_M outside, so GPS noise at the line never counts as being out (an escaped cow: from the warning zone, see guide_below_m).
void CueEngine::guide_home(const CueInputs& in, const PulseHistory& hist, CueOutputs& out) {
  if (!homing(in.now_ms) || in.fe.margin_m >= guide_below_m(in.zone_w_m) || !in.hd.outward || in.hd.stationary) {
    if (armed_) out.stim_cmd = CMD_ABORT;
    armed_ = false;
    guiding_ = false;
    return;
  }
  if (!guiding_) {
    guiding_ = true;
    turn_counted_ = false;
    audio_start_ms_ = in.now_ms;
    ++audio_cues_;
  }
  const uint32_t scale_ms = uint32_t(in.audio_scale_s) * 1000u;
  const uint64_t el = in.now_ms - audio_start_ms_;
  out.buzzer_hz = uint16_t(2000 + (el >= scale_ms ? 2000 : 2000 * el / scale_ms));
  const uint8_t before = uint8_t(away_turns_ - (turn_counted_ ? 1 : 0));  // warned turns before this one
  const uint32_t due_ms = before >= limits::RETURN_SOUND_TURNS ? limits::RETURN_TURN_MS : scale_ms;
  // A fence that switched on around her gives sound only: she did not choose to cross it, so no pulse (owner's call).
  // In the band between the warning zone and 5 m outside she hears it but is never pulsed: a cow can be ESCAPED
  // while still inside the line (the third zone's sound ran out), and she has had her pulses for that.
  const bool may = state_ == CueState::ESCAPED && in.fe.margin_m < -limits::RETURN_MARGIN_M &&
                   home_pulses_ < limits::PULSE_MAX_PER_EVENT && caps_allow(in, hist);
  // Armed beyond 5 m out and she stepped back into the band still heading out: dump now. Waiting for the tone to end
  // held a charged store for up to the whole scale (review of #124, 2026-12-10).
  if (armed_ && in.fe.margin_m >= -limits::RETURN_MARGIN_M) {
    out.stim_cmd = CMD_ABORT;
    armed_ = false;
  }
  if (!armed_ && may && el + in.arm_lead_ms >= due_ms) {
    armed_ = true;
    out.stim_cmd = CMD_ARM;
  }
  if (!turn_counted_ && el >= limits::RETURN_TURN_MS) {
    turn_counted_ = true;
    if (away_turns_ < 200) ++away_turns_;
  }
  if (el < due_ms) return;
  if (armed_ && may) {
    if (home_pulses_ == 0) ++event_id_;  // the way home counts as its own event
    state_ = CueState::PULSING;
    fire_at_ms_ = in.now_ms;
    fire_home_ = true;
    out.stim_cmd = CMD_FIRE;
  } else if (el >= scale_ms) {  // no pulse left or none allowed: the tone rises again, still the same turn
    if (armed_) out.stim_cmd = CMD_ABORT;
    armed_ = false;
    audio_start_ms_ = in.now_ms;
  }
}

bool CueEngine::caps_allow(const CueInputs& in, const PulseHistory& hist) const {
  if (in.training || in.level == 0 || in.level > limits::LEVEL_MAX) return false;
  if (in.safe != SAFE_NONE || !in.battery_ok_for_pulse || !in.pulse_grade_fix) return false;
  if (!in.hd.outward || in.hd.stationary) return false;
  if (hist.count_24h(in.time_s) >= limits::PULSE_MAX_PER_DAY) return false;
  if (hist.n && (hist.last() > in.time_s || in.time_s - hist.last() < limits::PULSE_MIN_INTERVAL_S)) return false;
  return true;
}

Withheld CueEngine::why_withheld(const CueInputs& in, const PulseHistory& hist) const {
  // Same order as caps_allow and pulse_allowed, so the first failing gate is the one reported.
  if (in.training || in.level == 0 || in.level > limits::LEVEL_MAX) return WH_TRAINING_OR_LEVEL;
  if (in.safe != SAFE_NONE) return WH_SAFE;
  if (!in.battery_ok_for_pulse) return WH_BATTERY;
  if (!in.pulse_grade_fix) return WH_FIX;
  if (!in.hd.outward || in.hd.stationary) return WH_DIRECTION;
  if (hist.count_24h(in.time_s) >= limits::PULSE_MAX_PER_DAY) return WH_DAY_CAP;
  if (hist.n && (hist.last() > in.time_s || in.time_s - hist.last() < limits::PULSE_MIN_INTERVAL_S)) return WH_INTERVAL;
  return WH_EVENT_CAP;
}

bool CueEngine::pulse_allowed(const CueInputs& in, const PulseHistory& hist) const {
  if (zone_ == 0 || zone_ >= limits::ZONES_MAX) return false;
  if (event_pulses_ >= limits::PULSE_MAX_PER_EVENT) return false;
  return caps_allow(in, hist);
}

void CueEngine::on_fence_switch(const FenceEval& fe) {
  armed_ = false;
  zone_ = 0;
  event_pulses_ = 0;
  if (state_ == CueState::SAFE) return;
  state_ = (fe.ok && fe.margin_m < 0) ? CueState::OUTSIDE_ON_ACTIVATION : CueState::IDLE;
  from_safe_ = false;
  clock_set_ = false;  // set at her first step, when the time is known
  guiding_ = false;
  away_turns_ = 0;
  turn_counted_ = false;
}

void CueEngine::change_line(uint64_t now_ms) {
  armed_ = false;
  if (state_ == CueState::SAFE) return;
  state_ = CueState::IDLE;
  idle_since_ms_ = now_ms;
}

void CueEngine::on_pulse_result(bool fired, uint32_t time_s, PulseHistory& hist) {
  if (state_ != CueState::PULSING) return;
  if (guiding_) {  // a way-home pulse: still escaped, and the next one gets its own full sound first
    if (fired) {
      hist.add(time_s);
      ++home_pulses_;
      away_turns_ = 0;  // the next one is earned the same way: warnings first
    }
    armed_ = false;
    guiding_ = false;
    state_ = CueState::ESCAPED;
    return;
  }
  if (fired) {
    hist.add(time_s);
    ++event_pulses_;
  }
  armed_ = false;
  // Next zone starts its own full audio cycle on the next step.
  if (zone_ < limits::ZONES_MAX) ++zone_;
  state_ = CueState::WARN;
  audio_start_ms_ = 0;  // marker: restart audio at next step
}

CueOutputs CueEngine::step(const CueInputs& in, PulseHistory& hist) {
  CueOutputs out;
  const float w = in.zone_w_m;
  const float escape = -float(limits::ESCAPE_ZONES) * w;

  if (in.safe != SAFE_NONE) {
    if (state_ != CueState::SAFE) {
      if (armed_ || state_ == CueState::PULSING) out.stim_cmd = CMD_ABORT;
      state_ = CueState::SAFE;
      armed_ = false;
      zone_ = 0;
      event_pulses_ = 0;
    }
    return out;
  }
  if (state_ == CueState::SAFE) {
    // Leaving SAFE never cues an animal that is already outside.
    if (in.fe.ok && in.fe.margin_m < 0) {
      state_ = CueState::OUTSIDE_ON_ACTIVATION;
      from_safe_ = true;
      clock_set_ = false;
      out.event = EV_OUTSIDE_ON_ACTIVATION;
    } else {
      enter_idle(in, false);
    }
    return out;
  }
  if (!in.fe.ok) return out;  // no fence: the app also raises SAFE_NO_FENCE

  switch (state_) {
    case CueState::IDLE: {
      if (zone_ && in.now_ms - idle_since_ms_ >= limits::EVENT_RESET_MS) {
        zone_ = 0;
        event_pulses_ = 0;
      }
      if (in.fe.margin_m < escape) {
        enter_escaped(in);
        out.event = EV_ESCAPE;
        break;
      }
      if (in.fe.margin_m < w && in.hd.outward && !in.hd.stationary) {
        if (zone_ == 0) {
          zone_ = 1;
          event_pulses_ = 0;
          ++event_id_;
        }
        start_audio(in);
        out.buzzer_hz = 2000;
      }
      break;
    }
    case CueState::WARN: {
      if (audio_start_ms_ == 0) start_audio(in);
      const uint32_t scale_ms = uint32_t(in.audio_scale_s) * 1000u;
      const uint64_t el = in.now_ms - audio_start_ms_;
      if (in.fe.margin_m < escape) {
        if (armed_) out.stim_cmd = CMD_ABORT;
        enter_escaped(in);
        out.event = EV_ESCAPE;
        break;
      }
      if (in.hd.stationary || !in.hd.outward || in.fe.margin_m >= w + 1.0f) {
        if (armed_) out.stim_cmd = CMD_ABORT;
        enter_idle(in, true);
        break;
      }
      out.buzzer_hz = uint16_t(2000 + (el >= scale_ms ? 2000 : 2000 * el / scale_ms));
      if (!armed_ && zone_ < limits::ZONES_MAX && el + in.arm_lead_ms >= scale_ms && pulse_allowed(in, hist)) {
        armed_ = true;
        out.stim_cmd = CMD_ARM;
      }
      if (el >= scale_ms) {
        if (zone_ >= limits::ZONES_MAX) {
          if (armed_) out.stim_cmd = CMD_ABORT;
          enter_escaped(in);
          out.event = EV_ESCAPE;
          out.buzzer_hz = 0;
        } else if (armed_ && pulse_allowed(in, hist)) {
          state_ = CueState::PULSING;
          fire_at_ms_ = in.now_ms;
          fire_home_ = false;
          out.stim_cmd = CMD_FIRE;
        } else {
          // No pulse this zone (training, caps, fix quality): next zone, audio only.
          if (!armed_ || !pulse_allowed(in, hist)) ++withheld_[why_withheld(in, hist)];
          if (armed_) out.stim_cmd = CMD_ABORT;
          ++zone_;
          start_audio(in);
        }
      }
      break;
    }
    case CueState::PULSING:
      out.buzzer_hz = 4000;  // hold the top tone until the pulse lands, so the pairing is tight
      if (in.now_ms - fire_at_ms_ > limits::FIRE_GRACE_MS + 500) {
        out.stim_cmd = CMD_ABORT;
        on_pulse_result(false, in.time_s, hist);
      }
      break;
    case CueState::ESCAPED:
      // Clearly back inside, past the zone. The event is kept until EVENT_RESET_MS of calm, so an animal that ran
      // all three zones gets audio only (zone 3) if it pushes again straight away: no fresh pulses from a loop.
      if (in.fe.margin_m >= w + limits::RETURN_MARGIN_M) {
        if (armed_) out.stim_cmd = CMD_ABORT;
        guiding_ = false;
        enter_idle(in, true);
        out.event = EV_RETURN;
      } else {
        guide_home(in, hist, out);
      }
      break;
    case CueState::OUTSIDE_ON_ACTIVATION:
      if (in.fe.margin_m >= limits::RETURN_MARGIN_M) {
        guiding_ = false;
        enter_idle(in, false);
        break;
      }
      if (from_safe_) break;
      if (!clock_set_) {  // 30 minutes of way-home sound from the first step outside the new fence
        clock_set_ = true;
        escaped_at_ms_ = in.now_ms;
        home_pulses_ = 0;
        away_turns_ = 0;
      }
      guide_home(in, hist, out);
      break;
    case CueState::SAFE:
      break;
  }
  return out;
}

}  // namespace op
