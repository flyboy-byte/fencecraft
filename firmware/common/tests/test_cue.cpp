// Heading filter, pulse history, cue state machine and pulse sequencer: the safety rules.
#include "op/cue.hpp"
#include "op/stim.hpp"
#include "op/proto.hpp"
#include "test.hpp"

using namespace op;

TEST(heading_filter_needs_two_fixes_and_movement) {
  HeadingFilter h;
  Vec2 east{1, 0};
  auto o = h.update(1000, 1.0f, 90.0f, east);
  CHECK(!o.outward);
  o = h.update(2000, 1.0f, 90.0f, east);
  CHECK(o.outward);
  CHECK(!o.stationary);
  o = h.update(3000, 1.0f, 270.0f, east);  // one fix back: still outward (hysteresis)
  CHECK(o.outward);
  o = h.update(4000, 1.0f, 270.0f, east);
  CHECK(!o.outward);
  // Slow for 10 s -> stationary.
  HeadingFilter s;
  for (int i = 0; i <= 12; ++i) o = s.update(uint64_t(i) * 1000 + 1, 0.05f, 90.0f, east);
  CHECK(o.stationary);
  CHECK(!o.outward);
  // Sideways (along the fence) is not outward.
  HeadingFilter side;
  side.update(1000, 1.0f, 0.0f, east);
  o = side.update(2000, 1.0f, 0.0f, east);
  CHECK(!o.outward);
}

TEST(pulse_history_rolling_24h) {
  PulseHistory p;
  for (int i = 0; i < 25; ++i) p.add(1000u + uint32_t(i) * 100u);
  CHECK_EQ(p.n, limits::PULSE_MAX_PER_DAY);
  CHECK_EQ(p.count_24h(4000), limits::PULSE_MAX_PER_DAY);
  CHECK_EQ(p.last(), 1000u + 24u * 100u);
  CHECK_EQ(p.count_24h(1000 + 2400 + 86400), 0);
  // Clock going backwards keeps the pulses counted.
  CHECK_EQ(p.count_24h(10), limits::PULSE_MAX_PER_DAY);
}

namespace {

struct Sim {
  CueEngine cue;
  PulseHistory hist;
  CueInputs in;
  uint64_t t = 1000;
  int pulses = 0, arms = 0, aborts = 0, fires = 0;
  uint8_t last_event = 0;
  Sim() {
    in.fe.ok = true;
    in.zone_w_m = 10;
    in.audio_scale_s = 6;
    in.level = 1;
    in.pulse_grade_fix = true;
    in.arm_lead_ms = 2000;
  }
  // Animal at margin m, heading out or not, moving or not, for dt_ms (100 ms steps). fire_ok: pulse lands.
  void run(float margin, bool out, bool moving, uint32_t dt_ms, bool fire_ok = true) {
    for (uint32_t e = 0; e < dt_ms; e += 100) {
      t += 100;
      in.now_ms = t;
      in.time_s = uint32_t(t / 1000) + 100000;
      in.fe.margin_m = margin;
      in.hd.outward = out;
      in.hd.stationary = !moving;
      CueOutputs o = cue.step(in, hist);
      if (o.event) last_event = o.event;
      if (o.stim_cmd == CMD_ARM) ++arms;
      if (o.stim_cmd == CMD_ABORT) ++aborts;
      if (o.stim_cmd == CMD_FIRE) {
        ++fires;
        if (fire_ok) ++pulses;
        cue.on_pulse_result(fire_ok, in.time_s, hist);
      }
    }
  }
};

}  // namespace

TEST(cue_full_escalation_two_pulses_then_escaped) {
  Sim s;
  s.run(50, false, true, 1000);
  CHECK(s.cue.state() == CueState::IDLE);
  s.run(8, true, true, 200);
  CHECK(s.cue.state() == CueState::WARN);
  CHECK_EQ(s.cue.zone(), 1);
  s.run(8, true, true, 5000);  // under the 6 s scale: no pulse yet
  CHECK_EQ(s.pulses, 0);
  CHECK_EQ(s.arms, 1);
  s.run(5, true, true, 1200);
  CHECK_EQ(s.pulses, 1);
  CHECK_EQ(s.cue.zone(), 2);
  s.run(2, true, true, 6200);
  CHECK_EQ(s.pulses, 2);
  CHECK_EQ(s.cue.zone(), 3);
  s.run(-2, true, true, 6200);  // zone 3 ends in ESCAPED, never a third pulse
  CHECK_EQ(s.pulses, 2);
  CHECK(s.cue.state() == CueState::ESCAPED);
  CHECK_EQ(s.last_event, EV_ESCAPE);
  s.run(-5, true, true, 20000);
  CHECK(s.cue.state() == CueState::ESCAPED);
  s.run(8, false, true, 2000);  // inside but still in the zone: stays ESCAPED (no ESCAPE/RETURN spam)
  CHECK(s.cue.state() == CueState::ESCAPED);
  s.run(16, false, true, 200);  // past zone width + RETURN_MARGIN
  CHECK(s.cue.state() == CueState::IDLE);
  CHECK_EQ(s.last_event, EV_RETURN);
  s.run(8, true, true, 7000);  // pushes again at once: zone 3 audio, then ESCAPED, no pulse
  CHECK_EQ(s.pulses, 2);
}

TEST(cue_turn_back_and_standing_never_pulse) {
  Sim s;
  s.run(8, true, true, 4000);
  CHECK(s.cue.state() == CueState::WARN);
  s.run(8, false, true, 500);  // turned back
  CHECK(s.cue.state() == CueState::IDLE);
  s.run(8, true, false, 10000);  // heading "out" but standing
  CHECK(s.cue.state() == CueState::IDLE);
  CHECK_EQ(s.pulses, 0);
  // Standing mid-scale stops the audio and the ARM.
  s.run(8, true, true, 5500);
  CHECK(s.cue.state() == CueState::WARN);
  CHECK(s.arms >= 1);
  s.run(8, true, false, 2000);
  CHECK(s.cue.state() == CueState::IDLE);
  CHECK(s.aborts >= 1);
  CHECK_EQ(s.pulses, 0);
}

TEST(cue_jiggling_does_not_reset_the_event) {
  Sim s;
  for (int k = 0; k < 6; ++k) {
    s.run(8, true, true, 6300);  // a full zone, pulse
    s.run(8, false, true, 1000);  // turn back briefly
  }
  CHECK(s.pulses <= int(limits::PULSE_MAX_PER_EVENT));
  // After a calm minute the event ends and a new one may pulse again (still under the caps).
  s.run(20, false, true, 61000);
  int before = s.pulses;
  s.run(8, true, true, 6300);
  CHECK_EQ(s.pulses, before + 1);
}

TEST(cue_daily_cap_and_min_interval) {
  Sim s;
  // Fill the history with 20 recent pulses.
  for (int i = 0; i < 20; ++i) s.hist.add(100000u + uint32_t(i));
  s.run(50, false, true, 61000);
  s.run(8, true, true, 6300);
  CHECK_EQ(s.pulses, 0);  // capped: audio continues to the next zone
  CHECK_EQ(s.cue.zone(), 2);
}

TEST(cue_training_mode_is_audio_only) {
  Sim s;
  s.in.training = true;
  s.run(8, true, true, 20000);
  CHECK_EQ(s.pulses, 0);
  CHECK(s.cue.withheld(WH_TRAINING_OR_LEVEL) >= 1);
  CHECK_EQ(s.arms, 0);
  CHECK(s.cue.state() == CueState::ESCAPED);
}

TEST(cue_safe_and_bad_fix) {
  Sim s;
  s.in.pulse_grade_fix = false;
  s.run(8, true, true, 6300);
  CHECK_EQ(s.pulses, 0);
  CHECK(s.cue.withheld(WH_FIX) >= 1);  // the tone ended with no pulse, and the counter says why
  CHECK_EQ(s.cue.withheld(WH_DIRECTION), 0u);
  s.in.pulse_grade_fix = true;
  s.in.safe = SAFE_GPS_BAD;
  s.run(8, true, true, 7000);
  CHECK(s.cue.state() == CueState::SAFE);
  CHECK_EQ(s.pulses, 0);
  // Leaving SAFE while outside goes to OUTSIDE_ON_ACTIVATION, not straight into cues.
  s.in.safe = SAFE_NONE;
  s.run(-3, true, true, 7000);
  CHECK(s.cue.state() == CueState::OUTSIDE_ON_ACTIVATION);
  CHECK_EQ(s.pulses, 0);
}

TEST(cue_fence_moved_onto_animal) {
  Sim s;
  FenceEval fe;
  fe.ok = true;
  fe.margin_m = -4;
  s.cue.on_fence_switch(fe);
  CHECK(s.cue.state() == CueState::OUTSIDE_ON_ACTIVATION);
  s.run(-4, true, true, 30000);
  CHECK_EQ(s.pulses, 0);
  CHECK_EQ(s.arms, 0);
  s.run(6, false, true, 200);
  CHECK(s.cue.state() == CueState::IDLE);
}

// A fence that switches on around a cow already outside: she gets the way-home sound while she walks further out, never
// a pulse (she did not choose to cross it), silence when she turns, and nothing after RETURN_GUIDE_MAX_MS.
TEST(cue_fence_moved_onto_animal_guides_by_sound_only) {
  Sim s;
  FenceEval fe;
  fe.ok = true;
  fe.margin_m = -20;
  s.cue.on_fence_switch(fe);
  CHECK(s.cue.state() == CueState::OUTSIDE_ON_ACTIVATION);
  s.run(-20, false, true, 20000);  // walking in or grazing: silent
  CHECK_EQ(s.cue.audio_cues(), 0u);
  s.run(-25, true, true, 4000);  // heading further out: sound
  CHECK(s.cue.audio_cues() > 0);
  const uint32_t heard = s.cue.audio_cues();
  s.run(-25, false, true, 20000);  // turned: silent
  CHECK_EQ(s.cue.audio_cues(), heard);
  s.run(-40, true, true, 120000);  // on and on: the tone keeps rising, but no arm and no pulse
  CHECK_EQ(s.arms, 0);
  CHECK_EQ(s.pulses, 0);
  CHECK(s.cue.state() == CueState::OUTSIDE_ON_ACTIVATION);
  s.run(-40, true, true, limits::RETURN_GUIDE_MAX_MS);
  const uint32_t at_end = s.cue.audio_cues();
  s.run(-40, true, true, 30000);
  CHECK_EQ(s.cue.audio_cues(), at_end);  // given up: quiet until she is back
  s.run(6, false, true, 200);
  CHECK(s.cue.state() == CueState::IDLE);
}

// Leaving SAFE outside the fence stays silent for good: that was a fault, not a fence she could have known.
TEST(cue_leaving_safe_outside_is_never_guided) {
  Sim s;
  s.in.safe = SAFE_GPS_BAD;
  s.run(-30, true, true, 1000);
  CHECK(s.cue.state() == CueState::SAFE);
  s.in.safe = SAFE_NONE;
  s.run(-30, true, true, 200);
  CHECK(s.cue.state() == CueState::OUTSIDE_ON_ACTIVATION);
  s.run(-40, true, true, 60000);
  CHECK_EQ(s.cue.audio_cues(), 0u);
  CHECK_EQ(s.pulses, 0);
}

// She went out, came back inside the line but not past the zone (still ESCAPED), and heads out again: she hears it
// from the warning zone on, not only once she is 5 m outside again.
TEST(cue_escaped_cow_back_in_the_zone_is_warned_if_she_heads_out_again) {
  Sim s;
  s.run(-45, true, true, 1000);
  CHECK(s.cue.state() == CueState::ESCAPED);
  s.run(3, false, true, 20000);  // back inside the line, inside the 10 m zone: silent while she is not heading out
  CHECK(s.cue.state() == CueState::ESCAPED);
  const uint32_t quiet = s.cue.audio_cues();
  s.run(3, true, true, 4000);  // heading out again from 3 m inside: sound, but never a pulse in this band
  CHECK(s.cue.audio_cues() > quiet);
  CHECK_EQ(s.pulses, 0);
  CHECK_EQ(s.arms, 0);
  s.run(12, true, true, 4000);  // past the zone but not 5 m beyond it: no way-home cue yet, no restart
  const uint32_t heard = s.cue.audio_cues();
  s.run(16, false, true, 200);
  CHECK(s.cue.state() == CueState::IDLE);
  CHECK_EQ(s.cue.audio_cues(), heard);
  CHECK_EQ(s.pulses, 0);
}

// Armed on the way home beyond 5 m out, then back into the band still heading out: the store is dumped at once, and a
// long walk out through the band never arms or pulses (review of #124).
TEST(cue_way_home_arm_dumped_in_the_band_and_never_rearmed_there) {
  Sim s;
  s.run(-45, true, true, 1000);
  CHECK(s.cue.state() == CueState::ESCAPED);
  for (int i = 0; i < 600 && s.arms == 0; ++i) s.run(-45, true, true, 100);
  CHECK(s.arms > 0);
  const int pulses = s.pulses, arms = s.arms, aborts = s.aborts;
  s.run(-2, true, true, 200);  // back in the band, still heading out
  CHECK(s.aborts > aborts);
  s.run(-2, true, true, 120000);  // a long walk out through the band: sound only
  CHECK_EQ(s.arms, arms);
  CHECK_EQ(s.pulses, pulses);
}

TEST(cue_backstop_far_outside) {
  Sim s;
  s.run(8, true, true, 2000);
  s.run(-31, true, true, 200);  // beyond 3 x zone width
  CHECK(s.cue.state() == CueState::ESCAPED);
  CHECK_EQ(s.pulses, 0);
}

namespace {

// Pulse board model for unit tests: ARM charges at a fixed rate, CHG decays with tau 100 ms after ARM stops,
// FIRE is blocked while CHG > 0.5 (interlock), the dump drains with tau 220 ms once CHG < 0.3.
struct FakeStim : StimHal {
  bool arm_on = false;
  double v = 0, chg = 0;  // volts, CHG node 0..1
  int fire_edges = 0, discharges = 0;
  bool dead_scr = false;
  int32_t hit = -1;          // -1: no delivery sense (the default board)
  bool open_electrode = false;  // the store empties but no current comes back (strap off, dry contact)
  void set_arm(bool on) override { arm_on = on; }
  void fire_edge() override {
    ++fire_edges;
    if (chg < 0.5 && !dead_scr && v > 5) {
      v = 0;
      ++discharges;
      if (hit >= 0 && !open_electrode) hit = 450;
    }
  }
  uint32_t vcap_mv() override { return uint32_t(v * 1000); }
  int32_t hit_mv() override { return hit; }
  void advance(double dt) {
    if (arm_on) {
      chg = 1;
      v += 400.0 * dt;  // 400 V/s
      if (v > 250) v = 250;
    } else {
      chg *= std::exp(-dt / 0.1);
      if (chg < 0.3) v *= std::exp(-dt / 0.22);
    }
  }
};

void run_seq(PulseSequencer& q, FakeStim& f, uint64_t& t, uint32_t ms) {
  for (uint32_t e = 0; e < ms; e += 10) {
    t += 10;
    f.advance(0.01);
    q.tick(t);
  }
}

}  // namespace

TEST(sequencer_clean_pulse) {
  FakeStim f;
  PulseSequencer q;
  q.init(&f, 250000);
  uint64_t t = 0;
  CHECK(q.arm(141000, t));
  run_seq(q, f, t, 600);  // ~0.35 s to reach 141 V, then hold
  CHECK(q.state() == PulseSequencer::HOLD || q.state() == PulseSequencer::CHARGING);
  q.request_fire(t);
  run_seq(q, f, t, 800);
  CHECK_EQ(q.take_result(), STIM_FIRED);
  CHECK_EQ(f.discharges, 1);
  CHECK(q.topups() >= 1);  // the dump drained the hold: a finding for the board design
}

TEST(sequencer_says_what_hit_saw) {
  // Codex #100 B-I2: STIM_FIRED means the store emptied; the delivery field says whether current came back.
  for (int k = 0; k < 3; ++k) {
    FakeStim f;
    if (k > 0) f.hit = 0;
    f.open_electrode = k == 2;
    PulseSequencer q;
    q.init(&f, 250000);
    uint64_t t = 0;
    q.arm(141000, t);
    run_seq(q, f, t, 600);
    q.request_fire(t);
    run_seq(q, f, t, 800);
    CHECK_EQ(q.take_result(), STIM_FIRED);  // the store emptied every time
    CHECK_EQ(q.delivery(), k == 0 ? DELIVERY_NO_SENSE : k == 1 ? DELIVERY_SEEN : DELIVERY_NOT_SEEN);
  }
}

TEST(sequencer_misfire_and_uncommanded) {
  FakeStim f;
  f.dead_scr = true;
  PulseSequencer q;
  q.init(&f, 250000);
  uint64_t t = 0;
  q.arm(200000, t);
  q.request_fire(t);
  run_seq(q, f, t, 2000);
  CHECK_EQ(q.take_result(), STIM_MISFIRE);
  CHECK_EQ(f.discharges, 0);
  // Uncommanded discharge: the cap collapses with no FIRE.
  FakeStim g;
  PulseSequencer r;
  r.init(&g, 250000);
  t = 0;
  r.arm(200000, t);
  run_seq(r, g, t, 600);
  g.v = 0;  // SCR fires on its own
  run_seq(r, g, t, 20);
  CHECK(r.faulted());
  CHECK_EQ(r.fault_reason(), STIM_FAULT_UNCOMMANDED);
  CHECK(!g.arm_on);
  CHECK(!r.arm(150000, t));  // latched until serviced
}

TEST(sequencer_charge_timeout_and_overvolt) {
  struct Stuck : FakeStim { void set_arm(bool on) override { arm_on = false; (void)on; } };
  Stuck s;
  PulseSequencer q;
  q.init(&s, 250000);
  uint64_t t = 0;
  q.arm(150000, t);
  run_seq(q, s, t, 3500);
  // No rise at all is caught at 300 ms, before the timeout. Not latched (owner 2026-12-11): an alert, and the next
  // event tries again, so a collar with a flaky board keeps trying to hold the fence.
  CHECK(!q.faulted());
  CHECK_EQ(q.take_result(), STIM_FAULT_NO_RISE);
  CHECK(!s.arm_on);
  CHECK(q.arm(150000, t));
  // A charger that rises, then stalls short of target: the timeout catches it.
  FakeStim w;
  PulseSequencer p;
  p.init(&w, 250000);
  t = 0;
  p.arm(150000, t);
  for (int e = 0; e < 350; ++e) {
    t += 10;
    w.advance(0.01);
    if (w.v > 100) w.v = 100;
    p.tick(t);
  }
  CHECK(!p.faulted());
  CHECK_EQ(p.take_result(), STIM_FAULT_TIMEOUT);
  CHECK(!w.arm_on);
  FakeStim o;
  o.v = 300;
  PulseSequencer r;
  r.init(&o, 250000);
  CHECK(!r.arm(150000, 0));
  CHECK_EQ(r.fault_reason(), STIM_FAULT_OVERVOLT);
}

TEST(sequencer_no_rise_shorted_switch) {
  // Shorted output SCR (hardware/stimulus/CANDIDATE.md): the charger runs but V_CAP stays near 0 V.
  FakeStim f;
  PulseSequencer q;
  q.init(&f, 250000);
  uint64_t t = 0;
  q.arm(200000, t);
  for (int e = 0; e < 40; ++e) {
    t += 10;
    f.advance(0.01);
    f.v = 2;  // the short holds it down
    q.tick(t);
    if (q.state() == PulseSequencer::IDLE) break;
  }
  CHECK(!q.faulted());
  CHECK_EQ(q.take_result(), STIM_FAULT_NO_RISE);
  CHECK(!f.arm_on);
  CHECK(t <= 320);
  // A normal charge (400 V/s here, ~120 V at 300 ms) is not tripped, nor is a top-up that starts high.
  FakeStim g;
  PulseSequencer r;
  r.init(&g, 250000);
  t = 0;
  r.arm(200000, t);
  run_seq(r, g, t, 800);
  CHECK(!r.faulted());
}

TEST(sequencer_abort_leaves_arm_off) {
  FakeStim f;
  PulseSequencer q;
  q.init(&f, 250000);
  uint64_t t = 0;
  q.arm(200000, t);
  run_seq(q, f, t, 200);
  q.abort(t);
  CHECK(!f.arm_on);
  CHECK_EQ(q.take_result(), STIM_ABORTED);
  run_seq(q, f, t, 2000);
  CHECK(f.v < 20);
  CHECK_EQ(f.fire_edges, 0);
}

// Found by the simulator: after an abort the collar sleeps ~1 s, the dump has emptied the cap by the next tick, and
// that must not read as an uncommanded discharge.
TEST(sequencer_dump_after_abort_is_not_a_fault) {
  FakeStim f;
  PulseSequencer q;
  q.init(&f, 250000);
  uint64_t t = 0;
  q.arm(200000, t);
  run_seq(q, f, t, 600);
  CHECK(f.v > 100);
  q.abort(t);
  f.v = 1;
  t += 1000;
  q.tick(t);
  CHECK(!q.faulted());
  CHECK(q.arm(200000, t));
}

// Found by the simulator: the CHG node keeps the charger running briefly after ARM stops, so the cap overshoots.
TEST(sequencer_overshoot_drains_then_fires_or_faults) {
  for (int drains = 0; drains < 2; ++drains) {
    FakeStim f;
    PulseSequencer q;
    q.init(&f, 250000);
    uint64_t t = 0;
    q.arm(141000, t);
    q.request_fire(t);
    while (q.state() == PulseSequencer::CHARGING && t < 2000) run_seq(q, f, t, 20);
    CHECK_EQ(q.state(), PulseSequencer::SETTLE);
    f.v = 185;
    for (int i = 0; i < 10; ++i) q.tick(t += 20);
    CHECK(!q.faulted());
    CHECK_EQ(f.fire_edges, 0);
    if (drains) {
      f.v = 145;
      q.tick(t += 20);
      CHECK_EQ(f.fire_edges, 1);
    } else {
      for (int i = 0; i < 40; ++i) q.tick(t += 20);
      // Not latched (2026-12-11 P2): this pulse is dropped with an alert; a dump that never drains is IDLE's
      // PRECHARGED latch, 2 s later.
      CHECK_EQ(q.take_result(), STIM_FAULT_OVERVOLT);
      CHECK(!q.faulted());
      CHECK_EQ(f.fire_edges, 0);
      for (int i = 0; i < 120; ++i) q.tick(t += 20);
      CHECK_EQ(q.fault_reason(), STIM_FAULT_PRECHARGED);
    }
  }
}

// Proportionality review 2026-12-11 P2/P3: the lockout sits at the species energy ceiling (#113), not at the charge
// target; between them the board's OV cut holds the store. The charge timeout is per collar.
TEST(sequencer_latches_at_the_energy_ceiling_not_the_target) {
  FakeStim f;
  PulseSequencer q;
  q.init(&f, 312000, 365000);  // cattle: target capped at vmax 312 V, 1 J on 15 uF = 365 V
  f.v = 330;                   // over target + band, under the energy ceiling: the OV cut's range
  q.tick(10);
  CHECK(!q.faulted());
  CHECK(!q.arm(312000, 20));   // charged from before: no new charge, no latch
  CHECK(!q.faulted());
  f.v = 370;                   // over 1 J
  q.tick(30);
  CHECK(q.faulted());
  CHECK_EQ(q.fault_reason(), STIM_FAULT_OVERVOLT);
  // No danger value given: the old rule, ceiling + band.
  FakeStim g;
  PulseSequencer r;
  r.init(&g, 250000);
  g.v = 266;
  r.tick(10);
  CHECK(r.faulted());
  // A collar whose board charges in 4 s (set at bring-up) is not timed out at the compiled 3 s.
  struct Slow : FakeStim { void advance2(double dt) { if (arm_on) { chg = 1; v += (v < 60 ? 400.0 : 30.0) * dt; } } };
  Slow w;
  PulseSequencer p;
  p.init(&w, 250000, 0, 5000);
  uint64_t t = 0;
  p.arm(150000, t);
  while (p.state() == PulseSequencer::CHARGING && t < 6000) { t += 10; w.advance2(0.01); p.tick(t); }
  CHECK_EQ(p.state(), PulseSequencer::HOLD);
  CHECK(t > 3000);
}

// #54 track strategy: a grazing cow creeping out at 0.1 m/s is seen as heading out; a stopped one is not.
TEST(track_filter_sees_slow_grazing_and_stops) {
  TrackFilter f;
  Vec2 out{1, 0}, still{0, 0};
  HeadingFilter::Out o;
  for (int s = 0; s <= 60; ++s) {
    // Doppler as a cheap receiver gives it: the true 0.1 m/s plus +-0.07 m/s noise, east and north.
    Vec2 v{0.1f + ((s * 37) % 15 - 7) * 0.01f, ((s * 53) % 15 - 7) * 0.01f};
    o = f.update(uint64_t(s) * 1000, Vec2{0.1f * s, 0}, out, true, 45000, 3.0f, v);
  }
  CHECK(o.outward);
  CHECK(!o.stationary);
  o = f.update(61000, Vec2{6.1f, 0}, out, false, 45000, 3.0f, still);  // accelerometer still: stopped
  CHECK(!o.outward);
  CHECK(o.stationary);
  TrackFilter g;  // turned around: clears even though the long window still points out
  for (int s = 0; s <= 50; ++s) g.update(uint64_t(s) * 1000, Vec2{0.1f * s, 0}, out, true, 45000, 3.0f, Vec2{0.1f, 0});
  for (int s = 51; s <= 60; ++s)
    o = g.update(uint64_t(s) * 1000, Vec2{5.0f - 0.3f * (s - 50), 0}, out, true, 45000, 3.0f, Vec2{-0.3f, 0});
  CHECK(!o.outward);
  TrackFilter n;  // standing still with GPS wander of +-1 m: never outward
  for (int s = 0; s <= 60; ++s)
    o = n.update(uint64_t(s) * 1000, Vec2{(s % 7) * 0.3f - 1.0f, 0}, out, true, 45000, 3.0f, still);
  CHECK(!o.outward);
}

// O64 (2026-12-07 lab audit A2): a cow standing still, head working in the grass (IMU busy every second, or a board with
// no IMU), while the position drifts 4 m outward over 45 s. The old rule pulsed her; the Doppler stays near zero.
TEST(track_filter_ignores_drift_on_a_standing_cow) {
  TrackFilter f;
  Vec2 out{1, 0};
  HeadingFilter::Out o;
  bool ever = false;
  for (int s = 0; s <= 120; ++s) {
    Vec2 v{((s * 37) % 15 - 7) * 0.01f, ((s * 53) % 15 - 7) * 0.01f};  // Doppler noise only, mean ~0
    o = f.update(uint64_t(s) * 1000, Vec2{4.0f * s / 45.0f, 0.5f}, out, true, 45000, 3.0f, v);
    ever = ever || o.outward;
  }
  CHECK(!ever);
  // Walked out for 35 s, then stopped for 12 s: not heading out any more, though the long window is mostly walking.
  TrackFilter st;
  for (int s = 0; s <= 47; ++s) {
    const bool walking = s <= 35;
    o = st.update(uint64_t(s) * 1000, Vec2{0.15f * (walking ? s : 35), 0}, out, true, 45000, 3.0f,
                  Vec2{walking ? 0.15f : 0.0f, 0});
  }
  CHECK(!o.outward);
  // The same drift with the cow truly walking out at 0.09 m/s: heading out.
  TrackFilter w;
  for (int s = 0; s <= 60; ++s)
    o = w.update(uint64_t(s) * 1000, Vec2{4.0f * s / 45.0f, 0}, out, true, 45000, 3.0f, Vec2{0.09f, 0.02f});
  CHECK(o.outward);
}

// #112: an escaped cow heading further away hears the sound and may get the pulse; turning back is silence at once; two
// pulses at most for the whole escape, and nothing after RETURN_GUIDE_MAX_MS.
TEST(cue_guides_an_escaped_cow_home) {
  Sim s;
  s.run(-45, true, true, 1000);  // more than 3 zones out
  CHECK(s.cue.state() == CueState::ESCAPED);
  CHECK_EQ(s.pulses, 0);
  s.run(-50, true, true, 4000);  // walking further off: sound, no pulse yet
  CHECK_EQ(s.pulses, 0);
  const uint32_t heard = s.cue.audio_cues();
  CHECK(heard > 0);
  s.run(-50, false, true, 20000);  // turned back: silent, nothing more
  CHECK_EQ(s.pulses, 0);
  CHECK_EQ(s.cue.audio_cues(), heard);
  s.run(-60, true, true, 60000);  // off again, for a minute
  CHECK_EQ(s.pulses, 2);
  CHECK(s.cue.state() == CueState::ESCAPED);
  s.run(-60, true, true, limits::RETURN_GUIDE_MAX_MS);
  const uint32_t at_end = s.cue.audio_cues();
  s.run(-60, true, true, 30000);
  CHECK_EQ(s.cue.audio_cues(), at_end);  // given up: quiet until she is back
  CHECK_EQ(s.pulses, 2);
}

// The owner's example (2026-12-07): north is away. N: sound. S, E: quiet. N: sound. W: quiet. N: beep, then the pulse.
TEST(cue_remembers_warnings_across_her_turns_away) {
  Sim s;
  s.run(-45, true, true, 1000);
  CHECK(s.cue.state() == CueState::ESCAPED);
  s.run(-45, true, true, 4000);    // north
  s.run(-45, false, true, 20000);  // south, east
  s.run(-45, true, true, 4000);    // north
  s.run(-45, false, true, 10000);  // west
  CHECK_EQ(s.pulses, 0);
  s.run(-45, true, true, 2000);    // north a third time: still the beep
  CHECK_EQ(s.pulses, 0);
  s.run(-45, true, true, 1500);
  CHECK_EQ(s.pulses, 1);
  s.run(-45, false, true, 20000);
  s.run(-45, true, true, 4000);    // after a pulse the warnings come first again
  CHECK_EQ(s.pulses, 1);
}

TEST(arm_schedule_follows_the_charger_sim) {
  // Codex CP1 (2026-12-11): the Wio drove a fixed 40 kHz. Values from hardware/stimulus/sim/charger.py f_sched.
  ArmWave a = arm_schedule(0, 3700);         // empty store: ~45 kHz, ~1.67 us high
  CHECK_NEAR(1e9 / a.period_ns / 1e3, 45.0, 2.0);
  CHECK_NEAR(a.high_ns, 1668, 20);
  ArmWave b = arm_schedule(300000, 3700);    // near 300 V: ~510 kHz, the 0.8 A cut still ends each pulse
  CHECK_NEAR(1e9 / b.period_ns / 1e3, 510.0, 15.0);
  CHECK(b.high_ns > 4640000u / 3700);
  ArmWave c = arm_schedule(300000, 3000);    // low cell: longer high, slower
  CHECK(c.high_ns > b.high_ns && c.period_ns > b.period_ns);
  CHECK(arm_schedule(0, 1000).high_ns == arm_schedule(0, 2700).high_ns);  // clamped
}

TEST(sequencer_edge_sent_spends_the_budget) {
  // Codex PR #113 F1: the budget follows the FIRE edge, not the V_CAP drop. A dead SCR reads MISFIRE but the edge went out.
  FakeStim f;
  f.dead_scr = true;
  PulseSequencer q;
  q.init(&f, 250000);
  uint64_t t = 0;
  q.arm(200000, t);
  CHECK(!q.edge_sent());
  q.request_fire(t);
  run_seq(q, f, t, 1500);
  CHECK_EQ(q.take_result(), STIM_MISFIRE);
  CHECK(q.edge_sent());
  CHECK_EQ(f.fire_edges, 1);
  // A new sequence aborted before FIRE: no edge.
  f.dead_scr = false;
  f.v = 0;
  q.arm(200000, t);
  CHECK(!q.edge_sent());
  run_seq(q, f, t, 200);
  q.abort(t);
  CHECK_EQ(q.take_result(), STIM_ABORTED);
  CHECK(!q.edge_sent());
}
