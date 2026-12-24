// The collar application: one wake-driven loop over the HAL (firmware-spec §3). Same code on boards and in the sim.
#pragma once
#include <cstdint>

#include "op/cue.hpp"
#include "op/geofence.hpp"
#include "op/hal.hpp"
#include "op/limits.hpp"
#include "op/proto.hpp"
#include "op/stim.hpp"

namespace op {

enum Species : uint8_t { SPECIES_SHEEP = 0, SPECIES_CATTLE = 1 };

struct CollarIdentity {
  uint32_t id = 0;
  uint16_t net = 0;
  uint32_t base_id = 1;
  uint8_t key[16] = {0};   // K_collar (derived at provisioning; the ranch key never goes on a collar)
  uint8_t species = SPECIES_CATTLE;
  uint32_t cap_nf = 10000;   // storage cap measured at provisioning
  uint32_t vmax_mv = 250000; // board V_MAX
  uint32_t charge_timeout_ms = 0;  // from bring-up T4★; 0 = limits::CHARGE_TIMEOUT_MS
  // How movement is judged (#54, strategies under test in the sim): 0 = GNSS Doppler speed, 1 = track over a window.
  uint8_t motion_mode = 0;
  uint32_t track_window_ms = limits::TRACK_WINDOW_MS;
  float track_dist_m = limits::TRACK_DIST_M;
  // When the GPS stays on (#33). 0: within 3 warning zones of a line (today). 1 (PROPOSED 2026-12-04, off by default,
  // the owner's call): within 2 zones, or when she is heading into the warning zone within GNSS_TTL_S at her speed;
  // elsewhere in the band a fix every 10 s or more. The ranch-year report found the 3-zone band keeps the GPS on about
  // a third of the day in a 600 x 400 m paddock (PLAN §4b).
  // 2 (PROPOSED Claude 2026-12-21, a trial for the simulator): mode 1, and the receiver rests while the accelerometer says
  // she is lying or standing still outside the warning zone: a fix every STILL_FIX_MS, and at once when she moves. Trusts
  // the accelerometer: before a cow wears it, a sensor stuck on "still" must be caught.
  uint8_t gnss_mode = 0;
  // Simulator trial only. A board without a tested motion sensor must leave this disabled.
  bool watch_for_drop = false;
};

// O33 (2026-12-05): the firmware build, sent as the BOOT event's value so the ranch can see which collars run which
// build. Raise it with any change to what the collar does; 0 means a build from before this existed.
constexpr uint8_t kFirmwareVersion = 5;

enum NvKey : uint8_t { NV_FC = 1, NV_PULSES = 2, NV_FENCE = 3, NV_FENCE_PENDING = 4, NV_CONFIG = 5, NV_BASE_FC = 6, NV_EVENTS = 7 };

struct EventQueue {
  static constexpr int kCap = 64;
  Event e[kCap];
  uint8_t head = 0, n = 0;
  uint16_t next_seq = 1;
  uint32_t dropped = 0;
  void push(const Event& ev);
  const Event* front() const { return n ? &e[head] : nullptr; }
  void pop() { if (n) { head = uint8_t((head + 1) % kCap); --n; } }
};

bool config_valid(const Config& c);
// Storage-cap target voltage for an energy level, clamped to the species ceiling and V_MAX.
uint32_t level_target_mv(uint8_t level, uint8_t species, uint32_t cap_nf, uint32_t vmax_mv);
uint32_t species_ceiling_mv(uint8_t species, uint32_t cap_nf, uint32_t vmax_mv);

class Collar {
 public:
  void boot(CollarHal* hal, const CollarIdentity& id);
  uint64_t wake();  // runs one step, returns the next wake time (absolute ms on the HAL clock)

  // Observability (sim, tests, logs).
  CueState state() const { return cue_.state(); }
  uint8_t zone() const { return cue_.zone(); }
  uint16_t event_id() const { return cue_.event_id(); }
  bool fired_home() const { return cue_.fired_home(); }
  uint8_t event_pulses() const { return cue_.event_pulses(); }
  bool on_outer() const { return on_outer_; }
  uint16_t fence_version() const { return fence_.valid ? fence_.version : 0; }
  bool fence_pending() const { return pending_.valid; }
  const FenceEval& last_eval() const { return fe_; }
  const HeadingFilter::Out& heading() const { return id_.motion_mode == 1 ? trk_.last() : hd_.last(); }
  bool gnss_on() const { return gnss_on_; }
  uint16_t buzzer_hz() const { return buzzer_; }
  uint32_t audio_cues_total() const { return cue_.audio_cues(); }
  uint32_t withheld(uint8_t why) const { return cue_.withheld(why); }
  uint32_t pulses_total() const { return pulses_total_; }
  uint32_t stim_faults() const { return stim_faults_; }
  uint32_t misfires() const { return misfires_; }
  uint32_t topups() const { return seq_.topups(); }
  uint8_t safe_reason() const { return safe_; }
  const Config& config() const { return cfg_; }
  uint32_t frame_counter() const { return fc_; }
  uint8_t event_queue_depth() const { return evq_.n; }
  uint32_t events_dropped() const { return evq_.dropped; }
  const EventQueue& events() const { return evq_; }
  const PulseHistory& pulse_history() const { return hist_; }
  uint32_t uplinks_sent() const { return uplinks_; }
  bool stim_faulted() const { return seq_.faulted(); }
  uint16_t status_flags(uint64_t now) const;  // what the next STATUS will say

 private:
  uint32_t now_time_s(uint64_t now) const;
  void handle_gnss(uint64_t now);
  void rest_gnss_after_fix(uint64_t now);  // after run_cues: may the receiver sleep after this fix?
  void evaluate(uint64_t now);
  void maybe_switch_fence(uint64_t now);
  void run_cues(uint64_t now);
  bool fall_back(uint64_t now);    // through the moving line: hold her on the outer ring instead
  void check_return(uint64_t now);  // back inside the moving line
  void update_gps_bad(uint64_t now);
  void handle_rx(uint64_t now);
  void handle_tx(uint64_t now);
  void on_downlink(const FrameHeader& h, const uint8_t* p, size_t n, uint64_t now);
  bool send(uint8_t type, uint8_t flags, const uint8_t* p, size_t n);
  void queue_event(uint8_t code, uint8_t value, uint64_t now);
  void save_events();
  void load_config();
  bool save_fence(uint8_t key, const Fence& f);  // true once on flash
  bool load_fence(uint8_t key, Fence& f);
  void schedule_status(uint64_t now);
  uint32_t fix_interval_ms() const;
  bool need_continuous_gnss() const;

  CollarHal* hal_ = nullptr;
  CollarIdentity id_;
  Aes128 key_;
  uint32_t fc_ = 0;  // zero means the transmit counter is exhausted
  bool fc_saved_ = false;
  ReplayGuard base_guard_;
  Fence fence_, pending_, scratch_;
  FenceAssembler asm_;
  Config cfg_;
  uint64_t cfg_until_ = 0;  // a temporary setting ends at this time (0: none)
  PulseHistory hist_;
  uint32_t fire_time_s_ = 0;  // GPS time of the pulse saved before FIRE (its history entry)
  CueEngine cue_;
  HeadingFilter hd_;
  TrackFilter trk_;
  PulseSequencer seq_;
  EventQueue evq_;
  GnssFix fix_;
  FenceEval fe_;
  bool on_outer_ = false;  // judged against the fence's outer ring (not saved: a reboot works it out again)
  bool have_time_ = false;
  // O34 (2026-12-05): events queued this boot before the first fix carry time 0. Their uptime is kept here so the
  // first fix can date them; RAM only (an event from before a reset can't be dated and stays 0).
  struct Untimed { uint16_t seq; uint64_t ms; };
  Untimed untimed_[EventQueue::kCap] = {};
  uint8_t n_untimed_ = 0;
  bool aired_ = false;      // an event has been sent at least once: this one (only the queue's head is ever sent)
  uint16_t aired_seq_ = 0;
  void date_untimed();
  bool gnss_on_ = false;
  bool fix_taken_ = false;  // a fix was taken this wake; rest_gnss_after_fix decides about the receiver
  uint64_t gnss_on_since_ = 0, next_fix_at_ = 0, last_good_fix_ms_ = 0, last_motion_ms_ = 0;
  // gnss_mode 2: share of recent seconds with movement (about the last 30 s), and the second being counted.
  bool still_reported_ = false;
  float activity_ = 1.0f;
  bool moved_this_s_ = false;
  uint8_t moving_run_ = 0;  // seconds in a row with movement
  uint64_t activity_at_ = 0;
  void track_activity(uint64_t now, bool moved);
  bool still() const;
  bool gps_lost_sent_ = false;
  bool gps_bad_ = true;
  bool batt_crit_ = false;
  uint8_t last_batt_pct_ = BATT_UNKNOWN;  // preserve battery restrictions across missing readings this boot
  uint64_t gps_bad_since_ = 0, cont_since_ = 0;
  uint8_t safe_ = SAFE_NONE, last_safe_ = SAFE_NONE;
  uint16_t buzzer_ = 0;
  // radio
  uint64_t next_status_at_ = 0, next_event_try_ = 0;
  bool reported_safe_ = false;  // last STATUS said SAFE: report again soon once it clears
  bool awaiting_ack_ = false;
  uint16_t awaiting_seq_ = 0;
  uint8_t event_tries_ = 0;
  bool pending_ack_ = false;
  bool off_unsaved_ = false;  // an Off fence that isn't on flash yet (#102)
  Ack ack_out_;
  bool was_rx_open_ = false;
  bool tx_in_flight_ = false;
  uint32_t uplinks_ = 0;
  // counters
  uint32_t day_ = 0;
  uint32_t audio_at_day_start_ = 0;
  uint8_t pulses_today_ = 0;
  uint32_t pulses_total_ = 0, stim_faults_ = 0, misfires_ = 0;
};

}  // namespace op
