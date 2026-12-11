// Heading filter, pulse history and the cue state machine (firmware-spec §4-§6).
#pragma once
#include <cstdint>

#include "op/geofence.hpp"
#include "op/limits.hpp"

namespace op {

class HeadingFilter {
 public:
  struct Out {
    bool outward = false;     // confirmed heading out of the allowed area
    bool stationary = true;   // slow for STATIONARY_MS: a standing animal is never pulsed
    float speed = 0;          // smoothed, m/s
    float out_component = 0;  // velocity . outward, m/s
  };
  void reset();
  Out update(uint64_t t_ms, float speed_mps, float course_deg, Vec2 outward);
  const Out& last() const { return out_; }

 private:
  bool have_ = false;
  float ema_ = 0;
  uint8_t out_n_ = 0, in_n_ = 0;
  uint64_t slow_since_ = 0;
  Out out_;
};

// Movement from where the animal actually went (#54, a strategy under test in the sim). Heading out = steady progress
// toward the boundary over a window, however slow, while the accelerometer says it is moving, and the receiver's own
// Doppler velocity, averaged over the same window, agrees (2026-12-07, O64: position drift alone reached 3 m in 45 s on
// standing cattle, and a board with no IMU reports motion all the time; Doppler noise is independent of position
// drift and averages out). Stopped = accelerometer still for MOTION_QUIET_MS. Shares HeadingFilter::Out so the cue
// engine doesn't care which one runs.
class TrackFilter {
 public:
  void reset() { *this = TrackFilter(); }
  // vel: the fix's Doppler velocity, east and north, m/s (speed and course from the receiver).
  HeadingFilter::Out update(uint64_t t_ms, Vec2 pos, Vec2 outward, bool imu_recent, uint32_t window_ms, float dist_m,
                            Vec2 vel);
  const HeadingFilter::Out& last() const { return out_; }

 private:
  static constexpr int kN = 64;
  Vec2 p_[kN];
  Vec2 v_[kN];
  uint64_t t_[kN] = {0};
  uint8_t head_ = 0, n_ = 0;
  HeadingFilter::Out out_;
  const Vec2* at_or_before(uint64_t t, uint64_t& found_t) const;
};

// Last PULSE_MAX_PER_DAY pulse times (GPS seconds). Persisted by the app; reloaded at boot (#35).
struct PulseHistory {
  uint32_t t[limits::PULSE_MAX_PER_DAY] = {0};
  uint8_t n = 0;  // valid entries (ring, newest at head-1)
  uint8_t head = 0;
  void add(uint32_t now_s);
  uint8_t count_24h(uint32_t now_s) const;
  uint32_t last() const;
};

enum class CueState : uint8_t { IDLE = 0, WARN = 1, PULSING = 2, ESCAPED = 3, OUTSIDE_ON_ACTIVATION = 4, SAFE = 5 };

enum SafeReason : uint8_t {
  SAFE_NONE = 0, SAFE_NO_FENCE = 1, SAFE_GPS_BAD = 2, SAFE_LOW_BATT = 4, SAFE_STIM_FAULT = 8, SAFE_OVERTEMP = 16,
  SAFE_WATCHDOG = 32,
};

struct CueInputs {
  uint64_t now_ms = 0;
  uint32_t time_s = 0;      // GPS seconds of the current fix
  bool new_fix = false;     // a fresh fix arrived this step
  FenceEval fe;
  float zone_w_m = 10;
  HeadingFilter::Out hd;
  bool pulse_grade_fix = false;  // HDOP/sats/age good enough to pulse
  uint8_t safe = SAFE_NONE;      // non-zero -> SAFE: no cues at all
  uint32_t arm_lead_ms = limits::ARM_LEAD_MS;  // from the sequencer's learned charge time
  bool battery_ok_for_pulse = true;
  uint8_t audio_scale_s = 10;
  uint8_t level = 1;
  bool training = false;
};

enum CueCmd : uint8_t { CMD_NONE = 0, CMD_ARM = 1, CMD_FIRE = 2, CMD_ABORT = 3 };

struct CueOutputs {
  uint16_t buzzer_hz = 0;  // 0 = silent
  uint8_t stim_cmd = CMD_NONE;
  uint8_t event = 0;       // EventCode to queue, 0 = none
  uint8_t event_value = 0;
};

// Why a due pulse was not given (proportionality review 2026-12-11 P4): the first gate that blocked it, counted each
// time a zone's tone ends with no pulse. Containment is the product of these gates; this makes it a number.
enum Withheld : uint8_t {
  WH_TRAINING_OR_LEVEL, WH_SAFE, WH_BATTERY, WH_FIX, WH_DIRECTION, WH_DAY_CAP, WH_INTERVAL, WH_EVENT_CAP, WH_COUNT
};

class CueEngine {
 public:
  void reset(CueState s = CueState::IDLE);
  CueOutputs step(const CueInputs& in, PulseHistory& hist);
  // Called by the app after the sequencer finishes a FIRE: fired=true means V_CAP dropped.
  void on_pulse_result(bool fired, uint32_t time_s, PulseHistory& hist);
  // New fence switched in: animal outside -> OUTSIDE_ON_ACTIVATION.
  void on_fence_switch(const FenceEval& fe);
  // The line she is judged against changes (outer ring and back): quiet again, but the event's zone and pulse count
  // stay, so changing lines never gives fresh pulses.
  void change_line(uint64_t now_ms);
  // Escaped recently enough that she is still being guided home (the GPS stays on).
  // The same for a cow a new fence switched on around while she was already outside (not from SAFE): sound only.
  bool homing(uint64_t now_ms) const {
    const bool out = state_ == CueState::ESCAPED || (state_ == CueState::OUTSIDE_ON_ACTIVATION && !from_safe_ && clock_set_);
    return out && now_ms - escaped_at_ms_ < limits::RETURN_GUIDE_MAX_MS;
  }

  // Margin below which way-home guidance applies: an escaped cow is helped from the warning zone on (she is still
  // ESCAPED until RETURN_MARGIN_M past it, and heading out again there must not go unheard); a cow a new fence left
  // outside only once clearly outside, so GPS noise at the line is not a cue.
  float guide_below_m(float zone_w_m) const { return state_ == CueState::ESCAPED ? zone_w_m : -limits::RETURN_MARGIN_M; }

  CueState state() const { return state_; }
  bool fired_home() const { return fire_home_; }  // for logs and the sim's safety monitor
  uint8_t zone() const { return zone_; }
  uint8_t event_pulses() const { return event_pulses_; }
  uint16_t event_id() const { return event_id_; }
  uint32_t audio_cues() const { return audio_cues_; }
  uint32_t withheld(uint8_t why) const { return why < WH_COUNT ? withheld_[why] : 0; }
  // Pulse permission (all caps and preconditions), exposed for tests and the sim's invariant checks.
  bool pulse_allowed(const CueInputs& in, const PulseHistory& hist) const;

 private:
  void enter_idle(const CueInputs& in, bool keep_event);
  void start_audio(const CueInputs& in);
  void enter_escaped(const CueInputs& in);
  void guide_home(const CueInputs& in, const PulseHistory& hist, CueOutputs& out);
  bool caps_allow(const CueInputs& in, const PulseHistory& hist) const;  // everything but the zone and event rules
  Withheld why_withheld(const CueInputs& in, const PulseHistory& hist) const;
  uint32_t withheld_[WH_COUNT] = {0};

  CueState state_ = CueState::IDLE;
  uint8_t zone_ = 0;  // current zone in this event, 1..ZONES_MAX (0 = no event)
  uint8_t event_pulses_ = 0;
  uint16_t event_id_ = 0;
  uint64_t audio_start_ms_ = 0;
  uint64_t idle_since_ms_ = 0;
  bool armed_ = false;
  uint64_t fire_at_ms_ = 0;
  uint32_t audio_cues_ = 0;
  uint64_t escaped_at_ms_ = 0;
  uint8_t home_pulses_ = 0;  // this escape
  bool guiding_ = false;     // a way-home cue is sounding (or its pulse is firing)
  bool fire_home_ = false;   // the last FIRE was a way-home pulse (a short beep may precede it, #112)
  uint8_t away_turns_ = 0;   // turns away that were warned, since the last way-home pulse
  bool turn_counted_ = false;
  bool from_safe_ = false;   // OUTSIDE_ON_ACTIVATION reached by leaving SAFE: never cued (a fault, not a new fence)
  bool clock_set_ = false;   // escaped_at_ms_ holds the time she was found outside the new fence
};

}  // namespace op
