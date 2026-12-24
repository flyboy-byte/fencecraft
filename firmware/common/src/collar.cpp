#include "op/collar.hpp"

#include <cmath>
#include <cstring>

#include "op/bytes.hpp"
#include "op/limits.hpp"

namespace op {

constexpr float kGnssTtlS = 60.0f;  // gnss_mode 1: 1 Hz when she would reach the warning zone within this

void EventQueue::push(const Event& ev) {
  if (n == kCap) {  // full: drop the oldest (logged), keep the newest
    pop();
    ++dropped;
  }
  e[(head + n) % kCap] = ev;
  ++n;
}

bool config_valid(const Config& c) {
  return c.audio_scale_s >= limits::AUDIO_MIN_S && c.audio_scale_s <= limits::AUDIO_MAX_S &&
         c.level <= limits::LEVEL_MAX && c.training <= 1 && c.report_interval_min >= limits::REPORT_MIN_MIN &&
         c.report_interval_min <= limits::REPORT_MAX_MIN && c.fix_interval_min >= limits::FIX_MIN_MIN &&
         c.fix_interval_min <= limits::FIX_MAX_MIN;
}

static uint32_t energy_to_mv(uint32_t mj, uint32_t cap_nf) {
  // E = 1/2 C V^2  ->  V = sqrt(2E / C)
  double v = std::sqrt(2.0 * (double(mj) * 1e-3) / (double(cap_nf) * 1e-9));
  return uint32_t(v * 1000.0);
}

uint32_t species_ceiling_mv(uint8_t species, uint32_t cap_nf, uint32_t vmax_mv) {
  uint32_t mj = species == SPECIES_SHEEP ? limits::ENERGY_CEILING_MJ_SHEEP : limits::ENERGY_CEILING_MJ_CATTLE;
  uint32_t v = energy_to_mv(mj, cap_nf);
  return v < vmax_mv ? v : vmax_mv;
}

uint32_t level_target_mv(uint8_t level, uint8_t species, uint32_t cap_nf, uint32_t vmax_mv) {
  if (level == 0 || level > limits::LEVEL_MAX) return 0;
  uint32_t v = energy_to_mv(limits::LEVEL_ENERGY_MJ[level], cap_nf);
  uint32_t ceil = species_ceiling_mv(species, cap_nf, vmax_mv);
  return v < ceil ? v : ceil;
}

void Collar::boot(CollarHal* hal, const CollarIdentity& id) {
  hal_ = hal;
  id_ = id;
  key_.set_key(id_.key);
  uint64_t now = hal_->now_ms();
  // Frame counter: +16 jump past the last saved value so a nonce is never reused (#38).
  uint8_t b[4];
  uint32_t saved = hal_->nv_load(NV_FC, b, 4) ? get_u32(b) : 0;
  fc_ = saved <= UINT32_MAX - 16 ? saved + 16 : 0;
  fc_saved_ = false;
  if (fc_) {
    put_u32(b, fc_);
    fc_saved_ = hal_->nv_save(NV_FC, b, 4);
  }
  // Last downlink counter accepted from the base: without it a reboot would accept a replayed old downlink.
  if (hal_->nv_load(NV_BASE_FC, b, 4)) base_guard_.accept(get_u32(b));
  // Pulse history survives resets (#35).
  if (!hal_->nv_load(NV_PULSES, reinterpret_cast<uint8_t*>(&hist_), sizeof hist_)) hist_ = PulseHistory();
  load_config();
  if (!load_fence(NV_FENCE, fence_)) fence_.valid = false;
  if (!load_fence(NV_FENCE_PENDING, pending_)) pending_.valid = false;
  {
    const uint32_t mj = id_.species == SPECIES_SHEEP ? limits::ENERGY_CEILING_MJ_SHEEP : limits::ENERGY_CEILING_MJ_CATTLE;
    seq_.init(&hal_->stim(), species_ceiling_mv(id_.species, id_.cap_nf, id_.vmax_mv), energy_to_mv(mj, id_.cap_nf),
              id_.charge_timeout_ms);
  }
  // A reset starts in SAFE until a good fix and a fence are confirmed (firmware-spec §6).
  cue_.reset(CueState::SAFE);
  hal_->buzzer(0);
  hal_->gnss_power(true);
  gnss_on_ = true;
  gnss_on_since_ = now;
  last_motion_ms_ = now;
  still_reported_ = false;
  last_safe_ = SAFE_GPS_BAD;  // no GPS_LOST alert just for booting
  gps_bad_ = true;             // until the first good fix
  gps_bad_since_ = now;
  cont_since_ = 0;
  batt_crit_ = false;
  last_batt_pct_ = BATT_UNKNOWN;
  next_status_at_ = now + (hal_->rand32() % 60000);
  // Event numbers start from this boot's frame counter, so (collar, seq) stays unique across reboots even when the
  // collar has no clock yet: the backend can drop resends without merging two boots' events.
  // Alerts not yet ACKed survive a reset (PROPOSED: a few small flash writes per alert).
  EventQueue old_q;
  if (hal_->nv_load(NV_EVENTS, reinterpret_cast<uint8_t*>(&old_q), sizeof old_q) && old_q.n <= EventQueue::kCap &&
      old_q.head < EventQueue::kCap) {
    for (uint8_t k = 0; k < old_q.n; ++k) evq_.push(old_q.e[(old_q.head + k) % EventQueue::kCap]);
    if (evq_.n) next_event_try_ = now + 5000 + hal_->rand32() % 5000;
  }
  evq_.next_seq = uint16_t(fc_) ? uint16_t(fc_) : 1;
  queue_event(EV_BOOT, kFirmwareVersion, now);
}

void Collar::load_config() {
  uint8_t cb[Config::kLen];
  Config c;
  cfg_ = (hal_->nv_load(NV_CONFIG, cb, Config::kLen) && c.decode(cb, Config::kLen) && config_valid(c)) ? c : Config();
  cfg_until_ = 0;
}

uint32_t Collar::now_time_s(uint64_t now) const {
  if (!have_time_) return 0;
  return fix_.time_s + uint32_t((now - fix_.at_ms) / 1000);
}

bool Collar::save_fence(uint8_t key, const Fence& f) {
  static uint8_t buf[8 + kMaxFenceBlob];
  if (!f.valid) {
    uint8_t z[8] = {0};
    return hal_->nv_save(key, z, 8);
  }
  size_t n = fence_encode(f, buf + 8, kMaxFenceBlob);
  put_u16(buf, f.version);
  put_u16(buf + 2, uint16_t(n));
  put_u32(buf + 4, f.crc);
  return hal_->nv_save(key, buf, 8 + n);
}

bool Collar::load_fence(uint8_t key, Fence& f) {
  static uint8_t buf[8 + kMaxFenceBlob];
  f.valid = false;
  if (!hal_->nv_load(key, buf, 8)) return false;
  uint16_t n = get_u16(buf + 2);
  if (n == 0 || n > kMaxFenceBlob) return false;
  if (!hal_->nv_load(key, buf, 8 + n)) return false;
  uint32_t crc = get_u32(buf + 4);
  if (crc32(buf + 8, n) != crc) return false;
  if (!fence_decode(buf + 8, n, get_u16(buf), f)) return false;
  f.crc = crc;
  return true;
}

void Collar::queue_event(uint8_t code, uint8_t value, uint64_t now) {
  Event e;
  e.time_s = now_time_s(now);
  e.code = code;
  e.value = value;
  e.seq = evq_.next_seq++;
  if (evq_.next_seq == 0) evq_.next_seq = 1;
  if (!have_time_ && n_untimed_ < EventQueue::kCap) untimed_[n_untimed_++] = {e.seq, now};
  e.lat_e7 = fix_.lat_e7;
  e.lon_e7 = fix_.lon_e7;
  evq_.push(e);
  save_events();
  if (!awaiting_ack_) {
    event_tries_ = 0;
    uint64_t t = now + 200 + hal_->rand32() % 2000;  // random backoff (protocol-spec §3)
    if (next_event_try_ == 0 || t < next_event_try_) next_event_try_ = t;
  }
}

// The first fix gives the time: date the events queued before it from their uptime. Never one already on the air: a
// resend must repeat the same time, or the base would take it for a new event (engine dedup, ingest.apply_event).
void Collar::date_untimed() {
  bool changed = false;
  for (uint8_t k = 0; k < evq_.n; ++k) {
    Event& e = evq_.e[(evq_.head + k) % EventQueue::kCap];
    if (e.time_s != 0 || (aired_ && e.seq == aired_seq_)) continue;
    for (uint8_t i = 0; i < n_untimed_; ++i) {
      if (untimed_[i].seq != e.seq) continue;
      const uint64_t ago_ms = fix_.at_ms > untimed_[i].ms ? fix_.at_ms - untimed_[i].ms : 0;
      e.time_s = fix_.time_s - uint32_t(ago_ms / 1000);
      changed = true;
      break;
    }
  }
  n_untimed_ = 0;
  if (changed) save_events();
}

void Collar::save_events() {
  hal_->nv_save(NV_EVENTS, reinterpret_cast<const uint8_t*>(&evq_), sizeof evq_);
}

bool Collar::need_continuous_gnss() const {
  if (!fence_.valid) return false;
  CueState s = cue_.state();
  if (s == CueState::WARN || s == CueState::PULSING || seq_.busy()) return true;
  if (cue_.homing(hal_->now_ms()) && fe_.ok && fe_.margin_m < cue_.guide_below_m(fence_.zone_width_m())) return true;  // guiding home
  if (s == CueState::ESCAPED || s == CueState::OUTSIDE_ON_ACTIVATION || s == CueState::SAFE) return false;
  if (!fe_.ok) return true;
  const float zone = fence_.zone_width_m();
  if (still()) return false;
  if (id_.gnss_mode >= 1) {  // by time to the line (CollarIdentity::gnss_mode)
    if (fe_.margin_m < 2.0f * zone) return true;
    const float toward = heading().out_component;  // m/s toward the nearest edge
    return toward > 0.05f && (fe_.margin_m - zone) / toward < kGnssTtlS;
  }
  return fe_.margin_m < 3.0f * zone;  // near a boundary: 1 Hz (#33)
}

uint32_t Collar::fix_interval_ms() const {
  uint32_t base = uint32_t(cfg_.fix_interval_min) * 60000u;
  CueState s = cue_.state();
  if (s == CueState::ESCAPED || s == CueState::OUTSIDE_ON_ACTIVATION) return 30000;  // watch for the return
  if (s == CueState::SAFE && fence_.valid) return 30000;
  uint64_t now = hal_->now_ms();
  if (now - last_motion_ms_ > 30u * 60000u || hal_->battery_pct() < limits::BATT_LOW_PCT) base = limits::GPS_IDLE_INTERVAL_MS;
  if (still()) return base < limits::STILL_FIX_MS ? base : limits::STILL_FIX_MS;
  if (fence_.valid && fe_.ok) {
    // Never let a walking animal (1.5 m/s) cross into the near zone between fixes (PROPOSED), nor a faster one: her
    // own speed from the fix when it is higher (owner 2026-12-07; a trotting cow is ~3 m/s).
    float room = fe_.margin_m - (id_.gnss_mode >= 1 ? 2.0f : 3.0f) * fence_.zone_width_m();
    const float pace = fix_.valid && fix_.speed_mps > 1.5f ? fix_.speed_mps : 1.5f;
    uint32_t t = room > 0 ? uint32_t(room / pace * 1000.0f) : 0;
    if (t < 10000) t = 10000;
    if (t < base) base = t;
  }
  return base;
}

// A lying cow twitches and a grazing one pauses, so one quiet or one busy second decides nothing (gnss_mode 2).
void Collar::track_activity(uint64_t now, bool moved) {
  if (id_.gnss_mode != 2) return;
  moved_this_s_ |= moved;
  if (now - activity_at_ < 1000) return;
  activity_at_ = now;
  const bool was = still();
  activity_ += ((moved_this_s_ ? 1.0f : 0.0f) - activity_) / 30.0f;
  moving_run_ = moved_this_s_ ? uint8_t(moving_run_ < 255 ? moving_run_ + 1 : 255) : 0;
  if (moving_run_ >= limits::STILL_WAKE_S) activity_ = 1.0f;  // steadily moving: don't wait for the average
  moved_this_s_ = false;
  if (was && !still()) next_fix_at_ = now;  // she is up: look now
}

bool Collar::still() const {
  return id_.gnss_mode == 2 && activity_ < limits::STILL_ACTIVITY && cue_.state() == CueState::IDLE && fence_.valid &&
         fe_.ok && fe_.margin_m > fence_.zone_width_m();
}

void Collar::handle_gnss(uint64_t now) {
  GnssFix f;
  bool fresh = hal_->gnss_poll(f);
  if (fresh && f.valid) {
    now = hal_->now_ms();  // sample time can be newer than the wake timestamp
    fix_ = f;
    const bool first = !have_time_;
    have_time_ = true;
    if (first) date_untimed();
    if (f.hdop < 5.0f) {
      last_good_fix_ms_ = f.at_ms;
      gps_lost_sent_ = false;
    }
    if (fence_.valid) {
      Vec2 p = fence_.frame.to_local(f.lat_e7, f.lon_e7);
      fe_ = fence_evaluate(fence_, p, on_outer_);
      check_return(now);
      if (id_.motion_mode == 1) {
        const float rad = f.course_deg * 3.14159265f / 180.0f;
        trk_.update(now, p, fe_.outward, now - last_motion_ms_ < limits::MOTION_QUIET_MS, id_.track_window_ms,
                    id_.track_dist_m, Vec2{f.speed_mps * std::sin(rad), f.speed_mps * std::cos(rad)});
      } else {
        hd_.update(now, f.speed_mps, f.course_deg, fe_.outward);
      }
    }
    // Whether the receiver may sleep is decided after the cues have run on this fix (wake(): rest_gnss_after_fix),
    // so the fix that ends SAFE is judged by the state it leads to, not by SAFE's 30 s.
    fix_taken_ = true;
  }
  if (!gnss_on_) {
    if (need_continuous_gnss() || now >= next_fix_at_) {
      hal_->gnss_power(true);
      gnss_on_ = true;
      gnss_on_since_ = now;
    }
  } else if (!need_continuous_gnss() && now - gnss_on_since_ > 90000 && now - last_good_fix_ms_ > 90000) {
    // Acquisition timed out: rest the receiver, retry later.
    hal_->gnss_power(false);
    gnss_on_ = false;
    next_fix_at_ = now + 120000;
  }
}

// A moving fence (has_outer): through its line, or left outside by a new one, she is not escaped. She is held by the
// outer ring until she is back inside the moving line. The pulse rules and hard limits are the same on either line.
bool Collar::fall_back(uint64_t now) {
  if (!fence_.has_outer || on_outer_ || !fix_.valid) return false;
  const FenceEval out = fence_evaluate(fence_, fence_.frame.to_local(fix_.lat_e7, fix_.lon_e7), true);
  if (!out.ok || out.margin_m < 0) return false;  // outside the outer ring too: a real escape
  on_outer_ = true;
  fe_ = out;
  if (seq_.busy()) seq_.abort(now);
  cue_.change_line(now);
  hd_.reset();
  trk_.reset();
  queue_event(EV_BEHIND, uint8_t(fence_.version), now);
  return true;
}

void Collar::check_return(uint64_t now) {
  if (!on_outer_ || cue_.state() != CueState::IDLE) return;  // never mid-warning
  const FenceEval in = fence_evaluate(fence_, fence_.frame.to_local(fix_.lat_e7, fix_.lon_e7));
  if (!in.ok || in.margin_m < limits::RETURN_MARGIN_M) return;
  on_outer_ = false;
  fe_ = in;
  cue_.change_line(now);
  queue_event(EV_RETURN, 0, now);
}

void Collar::maybe_switch_fence(uint64_t now) {
  if (!pending_.valid || !have_time_) return;
  if (now_time_s(now) < pending_.active_from) return;
  // Keep the durable pending copy until the active slot can take it. A reboot must not lose an ACKed fence.
  if (!save_fence(NV_FENCE, pending_)) return;
  fence_ = pending_;
  pending_.valid = false;
  on_outer_ = false;
  save_fence(NV_FENCE_PENDING, pending_);
  hd_.reset();
  trk_.reset();
  if (fix_.valid) fe_ = fence_evaluate(fence_, fence_.frame.to_local(fix_.lat_e7, fix_.lon_e7));
  else fe_ = FenceEval();
  if (seq_.busy()) seq_.abort(now);
  cue_.on_fence_switch(fe_);
  queue_event(EV_FENCE_ACTIVE, uint8_t(fence_.version), now);
  if (cue_.state() == CueState::OUTSIDE_ON_ACTIVATION && !fall_back(now)) queue_event(EV_OUTSIDE_ON_ACTIVATION, 0, now);
}

// GPS bad: no usable fix for 30 s while the fence needs 1 Hz (counted from when it started needing it), or for longer
// than the longest scheduled gap while periodic. Once bad, only a new good fix clears it: SAFE changes which limit
// applies, so the limit alone would flap.
void Collar::update_gps_bad(uint64_t now) {
  const bool cont = need_continuous_gnss();
  if (!cont) cont_since_ = 0;
  else if (!cont_since_) cont_since_ = now;
  uint64_t ref = last_good_fix_ms_;
  if (cont && cont_since_ > ref) ref = cont_since_;
  uint32_t periodic = uint32_t(cfg_.fix_interval_min) * 60000u;
  if (periodic < limits::GPS_IDLE_INTERVAL_MS) periodic = limits::GPS_IDLE_INTERVAL_MS;
  const uint32_t limit = cont ? limits::GPS_STALE_CONT_MS : periodic + limits::GPS_STALE_MARGIN_MS;
  if (last_good_fix_ms_ && now - ref > limit) {
    if (!gps_bad_) {
      gps_bad_ = true;
      gps_bad_since_ = now;
    }
  } else if (gps_bad_ && last_good_fix_ms_ > gps_bad_since_) {
    gps_bad_ = false;
  }
}

void Collar::run_cues(uint64_t now) {
  uint8_t safe = SAFE_NONE;
  uint8_t batt = hal_->battery_pct();
  if (batt != BATT_UNKNOWN) last_batt_pct_ = batt;
  if (!fence_.valid) safe |= SAFE_NO_FENCE;
  update_gps_bad(now);
  if (gps_bad_) safe |= SAFE_GPS_BAD;
  if (batt == BATT_UNKNOWN) {
    // no reading: keep the state it was in (Codex #90 F1)
  } else if (batt < limits::BATT_CRIT_PCT) {
    batt_crit_ = true;
  } else if (batt >= limits::BATT_CRIT_CLEAR_PCT) {
    batt_crit_ = false;
  }
  if (batt_crit_) safe |= SAFE_LOW_BATT;
  if (seq_.faulted()) safe |= SAFE_STIM_FAULT;
  const int8_t temp = hal_->temp_c();
  if (temp == TEMP_UNKNOWN ? (last_safe_ & SAFE_OVERTEMP) : temp > limits::BATT_SAFE_TEMP_C) safe |= SAFE_OVERTEMP;
  if ((safe & SAFE_GPS_BAD) && !(last_safe_ & SAFE_GPS_BAD) && !gps_lost_sent_ && fence_.valid) {
    queue_event(EV_GPS_LOST, 0, now);
    gps_lost_sent_ = true;
  }
  if ((safe & SAFE_LOW_BATT) && !(last_safe_ & SAFE_LOW_BATT)) queue_event(EV_LOW_BATT, batt, now);
  if ((safe & SAFE_OVERTEMP) && !(last_safe_ & SAFE_OVERTEMP)) queue_event(EV_OVERTEMP, uint8_t(temp), now);
  last_safe_ = safe;
  safe_ = safe;

  CueInputs in;
  in.now_ms = now;
  in.time_s = now_time_s(now);
  in.fe = fence_.valid && fix_.valid ? fe_ : FenceEval();
  in.zone_w_m = fence_.valid ? fence_.zone_width_m() : 10.0f;
  in.hd = heading();
  uint64_t fix_age = now - fix_.at_ms;
  if (!fix_.valid || fix_age > limits::PULSE_FIX_AGE_MAX_MS) {
    in.hd.outward = false;  // stale fix: never escalate on old data
  }
  in.pulse_grade_fix = fix_.valid && fix_.hdop < limits::PULSE_HDOP_MAX && fix_.sats >= limits::PULSE_SATS_MIN &&
                       fix_age < limits::PULSE_FIX_AGE_MAX_MS;
  in.safe = safe;
  in.arm_lead_ms = seq_.expected_charge_ms() + 300;
  if (in.arm_lead_ms > limits::ARM_LEAD_MS) in.arm_lead_ms = limits::ARM_LEAD_MS;
  in.battery_ok_for_pulse = last_batt_pct_ >= limits::BATT_PULSE_MIN_PCT;
  in.audio_scale_s = cfg_.audio_scale_s;
  in.level = cfg_.level;
  in.training = cfg_.training != 0;

  CueOutputs o = cue_.step(in, hist_);
  switch (o.stim_cmd) {
    case CMD_ARM:
      seq_.arm(level_target_mv(cfg_.level, id_.species, id_.cap_nf, id_.vmax_mv), now);
      break;
    case CMD_FIRE: {
      // The budget entry is on flash before the edge (Codex PR #113 F2): a failed save or a reset after the edge can't
      // hand back pulses. No save, no FIRE: this pulse is skipped with a fault alert; the next event tries again.
      PulseHistory h = hist_;
      h.add(in.time_s);
      if (hal_->nv_save(NV_PULSES, reinterpret_cast<const uint8_t*>(&h), sizeof h)) {
        fire_time_s_ = in.time_s;
        seq_.request_fire(now);
      } else {
        seq_.fail(STIM_FAULT_NV_SAVE);
      }
      break;
    }
    case CMD_ABORT:
      seq_.abort(now);
      break;
    default:
      break;
  }
  if ((o.event == EV_ESCAPE || o.event == EV_OUTSIDE_ON_ACTIVATION) && fall_back(now)) o.event = 0;
  if (o.event) queue_event(o.event, o.event_value, now);
  seq_.tick(now);
  StimResult r = seq_.take_result();
  if (r != STIM_NONE) {
    bool fired = r == STIM_FIRED;
    if (cue_.state() == CueState::PULSING) {
      // Any edge spends the budget, whatever V_CAP did (Codex PR #113 F1); FIRED/MISFIRE stay diagnostics. Same time as
      // the entry saved before FIRE, so this matches it; with no edge, the save drops it (if that fails, flash holds one
      // pulse too many: the safe side).
      cue_.on_pulse_result(seq_.edge_sent(), fire_time_s_, hist_);
      hal_->nv_save(NV_PULSES, reinterpret_cast<const uint8_t*>(&hist_), sizeof hist_);
    }
    if (fired) {
      ++pulses_total_;
      if (pulses_today_ < 255) ++pulses_today_;
      // value: level in the low 4 bits, what HIT saw in the high 4 (Delivery; 0 = no sense on this board).
      queue_event(EV_PULSE, uint8_t((cfg_.level & 0x0F) | (seq_.delivery() << 4)), now);
    } else if (r == STIM_MISFIRE) {
      ++misfires_;
      queue_event(EV_MISFIRE, uint8_t(seq_.v_before_mv() / 2000), now);
    } else if (r >= STIM_FAULT_TIMEOUT) {
      ++stim_faults_;
      queue_event(EV_FAULT, r, now);
    }
  }
  uint16_t hz = o.buzzer_hz;
  if (hz != buzzer_) {
    hal_->buzzer(hz);
    buzzer_ = hz;
  }
}

bool Collar::send(uint8_t type, uint8_t flags, const uint8_t* p, size_t n) {
  if (!fc_) return false;
  if (!fc_saved_) {
    uint8_t b[4];
    put_u32(b, fc_);
    if (!hal_->nv_save(NV_FC, b, 4)) return false;
    fc_saved_ = true;
  }
  FrameHeader h;
  h.type = type;
  h.flags = flags;
  h.net = id_.net;
  h.src = id_.id;
  h.dst = id_.base_id;
  uint8_t fr[kMaxFrame];
  size_t len = frame_seal(key_, h, fc_, DIR_UP, p, n, fr);
  if (!len || !hal_->radio().send(fr, len)) return false;
  ++fc_;
  if (fc_ && fc_ % 16 == 0) {
    uint8_t b[4];
    put_u32(b, fc_);
    fc_saved_ = hal_->nv_save(NV_FC, b, 4);
  }
  hal_->radio().listen_after_tx(1000, 500);  // downlink window (protocol-spec §3)
  tx_in_flight_ = true;
  ++uplinks_;
  return true;
}

uint16_t Collar::status_flags(uint64_t now) const {
  uint16_t fl = 0;
  if (fix_.valid && !(safe_ & SAFE_GPS_BAD)) fl |= SF_GPS_VALID;
  if (fe_.ok && fe_.margin_m >= 0) fl |= SF_INSIDE;
  if (cfg_.training) fl |= SF_TRAINING;
  if (seq_.faulted()) fl |= SF_STIM_FAULT;
  if (pending_.valid) fl |= SF_FENCE_PENDING;
  if (off_unsaved_) fl |= SF_OFF_UNSAVED;
  if (hal_->charging()) fl |= SF_CHARGING;
  const uint8_t batt = hal_->battery_pct();
  if ((batt == BATT_UNKNOWN ? last_batt_pct_ : batt) < limits::BATT_LOW_PCT) fl |= SF_LOW_BATT;
  if (have_time_ && hist_.count_24h(now_time_s(now)) >= limits::PULSE_MAX_PER_DAY) fl |= SF_PULSE_SPENT;
  return fl;
}

void Collar::schedule_status(uint64_t now) {
  uint32_t r_s = uint32_t(cfg_.report_interval_min) * 60u;
  if (have_time_) {
    // Slot per interval, re-hashed every interval so two collars never collide every time (PROPOSED).
    uint32_t t = now_time_s(now);
    uint32_t k = t / r_s + 1;
    uint32_t h = (id_.id ^ (k * 2654435761u)) * 2246822519u;
    h ^= h >> 15;
    uint32_t slot_ms = (h % (r_s * 2u)) * 500u + hal_->rand32() % 200u;
    uint64_t start_of_k = now + (uint64_t(k) * r_s - t) * 1000u;
    next_status_at_ = start_of_k + slot_ms;
  } else {
    next_status_at_ = now + uint64_t(r_s) * 1000u + hal_->rand32() % 30000u;
  }
}

void Collar::handle_tx(uint64_t now) {
  RadioHal& radio = hal_->radio();
  bool open = radio.rx_open();
  if (tx_in_flight_ && !radio.busy() && !open && was_rx_open_) tx_in_flight_ = false;
  if (was_rx_open_ && !open) {
    // Window closed.
    tx_in_flight_ = false;
    if (awaiting_ack_) {
      awaiting_ack_ = false;
      if (++event_tries_ >= 3) {
        event_tries_ = 0;
        next_event_try_ = next_status_at_ + 3000;  // retry after the next status contact (#39)
      } else {
        next_event_try_ = now + 2000 + hal_->rand32() % 4000;
      }
    }
  }
  was_rx_open_ = open;
  if (radio.busy() || open || tx_in_flight_) return;

  uint8_t p[kMaxPayload];
  if (pending_ack_) {
    size_t n = ack_out_.encode(p);
    if (send(MT_ACK, F_IS_ACK, p, n)) pending_ack_ = false;
    return;
  }
  if (evq_.n && now >= next_event_try_) {
    const Event* e = evq_.front();
    size_t n = e->encode(p);
    if (send(MT_EVENT, F_ACK_REQ, p, n)) {
      awaiting_ack_ = true;
      awaiting_seq_ = e->seq;
      aired_ = true;
      aired_seq_ = e->seq;
    }
    return;
  }
  if (now >= next_status_at_) {
    Status s;
    s.time_s = now_time_s(now);
    s.lat_e7 = fix_.lat_e7;
    s.lon_e7 = fix_.lon_e7;
    float hd = fix_.hdop * 10.0f;
    s.hdop_x10 = uint8_t(hd > 255 ? 255 : hd);
    s.sats = fix_.sats;
    s.batt_pct = hal_->battery_pct();
    s.temp_c = hal_->temp_c();
    s.solar_mv = hal_->solar_mv();
    s.state = uint8_t(cue_.state());
    s.zone = cue_.zone();
    s.fence_version = fence_version();
    uint32_t a = cue_.audio_cues() - audio_at_day_start_;
    s.audio_today = uint8_t(a > 255 ? 255 : a);
    s.pulse_today = pulses_today_;
    float sp = heading().speed * 10.0f;
    s.speed_dms = uint8_t(sp > 255 ? 255 : sp);
    s.evq_depth = evq_.n;
    s.flags = status_flags(now);
    size_t n = s.encode(p);
    if (send(MT_STATUS, 0, p, n)) {
      schedule_status(now);
      reported_safe_ = s.state == uint8_t(CueState::SAFE);
    }
  } else if (reported_safe_ && cue_.state() != CueState::SAFE) {
    // The base last heard "safe mode" (often just booting: no fix or fence yet). Tell it the collar is working again
    // within a minute instead of a whole report interval later. Once per safe spell, so airtime stays bounded.
    reported_safe_ = false;
    uint64_t soon = now + 5000u + hal_->rand32() % 55000u;
    if (soon < next_status_at_) next_status_at_ = soon;
  }
}

void Collar::on_downlink(const FrameHeader& h, const uint8_t* p, size_t n, uint64_t now) {
  switch (h.type) {
    case MT_ACK: {
      Ack a;
      if (a.decode(p, n) && a.type == MT_EVENT && awaiting_ack_ && a.id == awaiting_seq_ && evq_.n &&
          evq_.front()->seq == a.id) {
        evq_.pop();
        save_events();
        awaiting_ack_ = false;
        event_tries_ = 0;
        next_event_try_ = now + 1500 + hal_->rand32() % 1000;  // next queued event soon after
      }
      break;
    }
    case MT_FENCE_CHUNK: {
      FenceChunk c;
      if (c.decode(p, n)) asm_.add(c);
      break;
    }
    case MT_FENCE_COMMIT: {
      FenceCommit c;
      if (!c.decode(p, n)) break;
      uint8_t st;
      if ((fence_.valid && fence_.version == c.version && fence_.crc == c.crc) ||
          (pending_.valid && pending_.version == c.version && pending_.crc == c.crc)) {
        st = ACK_OK;  // already have it
      } else {
        st = asm_.commit(c, scratch_);
        if (st == ACK_OK) {
          if (save_fence(NV_FENCE_PENDING, scratch_)) {
            pending_ = scratch_;
            asm_.reset();
            maybe_switch_fence(now);
          } else {
            st = ACK_REJECTED;
          }
        }
      }
      ack_out_ = Ack{MT_FENCE_COMMIT, st, c.version};
      pending_ack_ = true;
      break;
    }
    case MT_FENCE_OFF: {  // #106: the owner took her off fencing (trailer, barn, vet)
      if (n < 2) break;
      const uint16_t tag = get_u16(p);
      if (fence_.valid || pending_.valid) {
        fence_.valid = false;
        pending_.valid = false;
        asm_.reset();
        hd_.reset();
        trk_.reset();
        fe_ = FenceEval();
        if (seq_.busy()) seq_.abort(now);
        queue_event(EV_FENCE_ACTIVE, 0, now);  // fence 0: none
      }
      // Saved every time, a repeat too: a reboot must not bring the fence back, so Off is confirmed only once both
      // are on flash. A failed save answers REJECTED; the base keeps the downlink and the next one tries again (#102).
      const bool a = save_fence(NV_FENCE, fence_);
      const bool b = save_fence(NV_FENCE_PENDING, pending_);
      off_unsaved_ = !(a && b);
      ack_out_ = Ack{MT_FENCE_OFF, off_unsaved_ ? ACK_REJECTED : ACK_OK, tag};
      pending_ack_ = true;
      break;
    }
    case MT_CONFIG: {
      Config c;
      uint8_t st = ACK_REJECTED;
      if (c.decode(p, n) && config_valid(c)) {  // rejected whole, never clamped
        bool saved = true;
        if (!c.ttl_q) {
          uint8_t b[Config::kLen];
          c.encode(b);
          saved = hal_->nv_save(NV_CONFIG, b, Config::kLen);
        }
        if (saved) {
          cfg_ = c;
          cfg_until_ = c.ttl_q ? now + uint64_t(c.ttl_q) * 900000u : 0;
          st = ACK_OK;
          schedule_status(now);
        }
      }
      ack_out_ = Ack{MT_CONFIG, st, c.version};
      pending_ack_ = true;
      break;
    }
    default:
      break;
  }
}

void Collar::handle_rx(uint64_t now) {
  RadioHal& radio = hal_->radio();
  uint8_t buf[kMaxFrame], pl[kMaxPayload];
  RxMeta m;
  int n;
  while ((n = radio.recv(buf, sizeof buf, m)) > 0) {
    FrameHeader h;
    if (!header_read(buf, size_t(n), h)) continue;
    if (h.net != id_.net || h.src != id_.base_id || (h.dst != id_.id && h.dst != kBroadcast)) continue;
    uint32_t fc = base_guard_.candidate(h.fc_lo);
    if (!base_guard_.fresh(fc)) continue;
    int pn = frame_open(key_, buf, size_t(n), fc, DIR_DOWN, pl);
    if (pn < 0) continue;
    base_guard_.accept(fc);
    uint8_t fb[4];  // downlinks are rare (a few an hour), so saving each one is cheap on flash
    put_u32(fb, fc);
    // A command accepted without its replay watermark could be replayed after a reset.
    if (!hal_->nv_save(NV_BASE_FC, fb, 4)) continue;
    if (h.flags & F_MORE) radio.extend_rx(400);
    on_downlink(h, pl, size_t(pn), now);
  }
}

void Collar::rest_gnss_after_fix(uint64_t now) {
  if (!fix_taken_) return;
  fix_taken_ = false;
  if (gnss_on_ && !need_continuous_gnss()) {
    hal_->gnss_power(false);
    gnss_on_ = false;
    next_fix_at_ = now + fix_interval_ms();
  }
}

uint64_t Collar::wake() {
  uint64_t now = hal_->now_ms();
  const bool moved = hal_->imu_moved();
  if (moved) {
    last_motion_ms_ = now;
    still_reported_ = false;
  } else if (id_.watch_for_drop && !still_reported_ && now - last_motion_ms_ >= limits::DROP_STILL_MIN * 60000u) {
    // One report per quiet interval. No inference from GPS and no change to containment.
    queue_event(EV_COLLAR_OFF, limits::DROP_STILL_MIN, now);
    still_reported_ = true;
  }
  track_activity(now, moved);
  handle_gnss(now);
  now = hal_->now_ms();  // a fix may have arrived during this wake
  maybe_switch_fence(now);
  if (cfg_until_ && now >= cfg_until_) {
    load_config();
    schedule_status(now);
  }
  uint32_t day = now_time_s(now) / 86400u;
  if (have_time_ && day != day_) {
    day_ = day;
    audio_at_day_start_ = cue_.audio_cues();
    pulses_today_ = 0;
  }
  run_cues(now);
  rest_gnss_after_fix(now);
  handle_rx(now);
  handle_tx(now);

  // Next wake.
  CueState s = cue_.state();
  RadioHal& radio = hal_->radio();
  if (s == CueState::WARN || s == CueState::PULSING || seq_.busy()) return now + 20;
  if (radio.busy() || radio.rx_open() || tx_in_flight_ || pending_ack_) return now + 50;
  uint64_t next = next_status_at_;
  if (evq_.n && next_event_try_ < next) next = next_event_try_;
  if (gnss_on_) next = next < now + 1000 ? next : now + 1000;
  else if (next_fix_at_ < next) next = next_fix_at_;
  if (id_.gnss_mode == 2 && now + 1000 < next) next = now + 1000;  // the accelerometer, once a second
  if (pending_.valid && have_time_) {
    uint64_t at = now + (uint64_t(pending_.active_from > now_time_s(now) ? pending_.active_from - now_time_s(now) : 0)) * 1000u;
    if (at < next) next = at;
  }
  if (next <= now) next = now + 10;
  return next;
}

}  // namespace op
