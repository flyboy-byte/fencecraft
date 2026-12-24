// Simulated HAL, pulse board, power and radio medium around the unchanged firmware core (sim/docs/simulator.md §2, §4).
// Model numbers are INF (Claude's estimates) until bench data replaces them; every one is a named parameter.
#include <algorithm>
#include <cmath>
#include <cstring>
#include <deque>
#include <map>
#include <memory>
#include <random>
#include <string>
#include <vector>

#include "op/base_radio.hpp"
#include "op/collar.hpp"
#include "opsim.h"

using namespace op;

namespace {

// A normal draw that allows sigma 0 (a noise setting switched off): std::normal_distribution requires sigma > 0, and a
// Debug libstdc++ aborts on 0 (O63, lab sanitizer jobs).
template <class R>
double gauss(R& rng, double sigma) {
  if (!(sigma > 0)) return 0.0;
  return std::normal_distribution<double>(0.0, sigma)(rng);
}

struct Params {
  // Radio (US915, SX1262). Log-distance path loss with per-frame log-normal shadowing.
  double sf = 9, bw_hz = 500000;  // collar/base Kconfig defaults; explicit Params overrides remain available
  double base_down = 0;  // 1: the base radio is off (outage scenario)
  double tx_dbm_collar = 20, tx_dbm_base = 20, gain_collar_dbi = -2, gain_base_dbi = 5;
  double pl_1m_db = 40, pl_exp = 2.9, shadow_db = 6, sens_dbm = -124, capture_db = 6;
  // Power, mA unless noted (INF; replace with T3/T4 measurements).
  double i_sleep = 0.012, i_wake = 5, wake_ms = 2, i_gnss = 25, i_tx = 95, i_rx = 5.5, i_buzzer = 18;
  double ttff_hot_ms = 3000, ttff_cold_ms = 32000, hot_keep_s = 4 * 3600;
  double batt_mah = 3000, soc0 = 0.85, vbat = 3.7, charger_eff = 0.75, solar_min_c = 0, solar_max_c = 45;
  // v_max / v_ov are pulse board v1's 312 V target and 333 V OV cut (owner, 2026-12-11; was 250 / 265).
  // Pulse board (hardware/stimulus/archive/DESIGN-2026-12-08.md): charger power, regulation, CHG node, interlock, dump, bleed.
  double chg_w = 1.0, v_max = 312, v_ov = 333, tau_chg_off = 0.10, tau_chg_on = 0.005, interlock_below = 0.5;
  double dump_below = 0.3, tau_dump = 0.22, tau_bleed = 40, cap_meas_sigma = 0.02;
  double load_fraction = 0.8;  // share of stored energy that reaches the animal (INF)
  // Movement strategy for collars created after this is set (#54).
  double motion_mode = 0, track_window_s = 45, track_dist_m = 3;
  double gnss_mode = 0;  // CollarIdentity::gnss_mode
};

struct Board {
  double c = 10e-6, v = 0, chg = 0;
  bool arm = false, scr_dead = false, arm_stuck = false, spontaneous = false;
  uint64_t t = 0;
  void advance(uint64_t now, const Params& P, double& mah, double& stim_j) {
    while (t < now) {
      bool active = arm || arm_stuck || chg > 1e-3 || v > 0.5;
      if (!active) {
        t = now;
        return;
      }
      double dt = 0.001;
      t += 1;
      bool on = arm || arm_stuck;
      if (on) chg += (1.0 - chg) * (1.0 - std::exp(-dt / P.tau_chg_on));
      else chg *= std::exp(-dt / P.tau_chg_off);
      bool charger_runs = chg > P.interlock_below && v < P.v_max && v < P.v_ov;
      if (charger_runs) {
        // The charger regulates at v_max: it draws for the energy it stores, not a full 1 W while the cap sits at
        // v_max. Billing the full chg_w there made a stuck charger switch (fault 3) drain ~360 mA, a flat collar in
        // 7 h (found 2026-12-04, ranch_year --faults); really it only replaces the bleed (a few mA).
        double e0 = 0.5 * c * v * v;
        double e = std::min(e0 + P.chg_w * dt, 0.5 * c * P.v_max * P.v_max);
        v = std::sqrt(2 * e / c);
        double added = e - e0;
        mah += added / (P.vbat * P.charger_eff) / 3.6;  // J -> mAh at vbat
        stim_j += added;
      }
      double tau = (chg < P.dump_below) ? (P.tau_dump * P.tau_bleed / (P.tau_dump + P.tau_bleed)) : P.tau_bleed;
      v *= std::exp(-dt / tau);
    }
  }
};

struct SimHal;

struct Tx {
  int from;        // -1 = base, else collar index
  int to;          // collar index for base frames, -1 for uplinks
  uint64_t start, end;
  double rssi;     // at the intended receiver
  uint8_t buf[kMaxFrame];
  size_t len;
  bool resolved = false;
};

struct World;

struct SimHal : CollarHal, RadioHal, StimHal {
  World* w = nullptr;
  int idx = 0;
  uint64_t now = 0;
  // GNSS
  bool gnss_pwr = false;
  uint64_t gnss_on_at = 0, gnss_off_at = 0;
  bool ever_fixed = false;
  GnssFix sample;
  uint32_t sample_id = 0, delivered_id = 0;
  // radio
  uint64_t tx_end = 0, rx_from = 0, rx_until = 0;
  std::deque<std::vector<uint8_t>> rxq;
  // misc
  uint16_t buzz = 0;
  uint64_t buzz_start = 0, last_fire = 0;
  bool moved = false;
  bool dead = false;  // opsim_collar_kill: the collar's electronics are gone; it never wakes or sends again
  float solar_ma = 0, temp = 20, leak_ma = 0;
  double soc = 0.85, soc_origin = 0.85, mah_used = 0, mah_solar = 0, stim_j = 0;
  Board board;
  std::map<uint8_t, std::vector<uint8_t>> nv;
  std::mt19937_64 rng;
  Collar* collar = nullptr;

  uint64_t now_ms() override { return now; }
  void gnss_power(bool on) override {
    if (on && !gnss_pwr) gnss_on_at = now;
    if (!on && gnss_pwr) gnss_off_at = now;
    gnss_pwr = on;
  }
  bool gnss_poll(GnssFix& f) override;
  RadioHal& radio() override { return *this; }
  StimHal& stim() override { return *this; }
  void buzzer(uint16_t hz) override {
    if (hz && !buzz) buzz_start = now;
    buzz = hz;
  }
  uint8_t battery_pct() override { return uint8_t(std::lround(soc * 100)); }
  uint16_t solar_mv() override { return uint16_t(solar_ma > 0.5f ? 5000 : 0); }
  int8_t temp_c() override { return int8_t(temp); }
  bool charging() override { return solar_ma > 0.5f && temp >= 0 && temp <= 45 && soc < 1.0; }
  bool imu_moved() override {
    bool m = moved;
    moved = false;
    return m;
  }
  bool nv_load(uint8_t key, uint8_t* buf, size_t len) override {
    auto it = nv.find(key);
    if (it == nv.end() || it->second.size() < len) return false;
    std::memcpy(buf, it->second.data(), len);
    return true;
  }
  bool nv_save(uint8_t key, const uint8_t* buf, size_t len) override { nv[key].assign(buf, buf + len); return true; }
  uint32_t rand32() override { return uint32_t(rng()); }
  // radio
  bool send(const uint8_t* frame, size_t len) override;
  bool busy() override { return now < tx_end; }
  void listen_after_tx(uint32_t delay_ms, uint32_t window_ms) override {
    rx_from = tx_end + delay_ms;
    rx_until = rx_from + window_ms;
  }
  void extend_rx(uint32_t ms) override {
    if (now + ms > rx_until) rx_until = now + ms;
  }
  bool rx_open() override { return now < rx_until; }
  int recv(uint8_t* buf, size_t max, RxMeta& m) override {
    if (rxq.empty()) return 0;
    auto f = rxq.front();
    rxq.pop_front();
    size_t n = f.size() < max ? f.size() : max;
    std::memcpy(buf, f.data(), n);
    m.rssi_dbm = -100;
    return int(n);
  }
  // stim
  void set_arm(bool on) override;
  void fire_edge() override;
  uint32_t vcap_mv() override;
  // v1's delivery sense: every discharge in the sim reaches the cow (no open-electrode model), ~0.4 V peak held
  // with a 0.1 s decay (hardware/stimulus gen_sch.py B11; level INFERRED).
  int32_t hit_mv() override {
    if (!last_fire || now - last_fire > 1000) return 0;
    return int32_t(400.0 * std::exp(-double(now - last_fire) / 100.0));
  }
};

struct World {
  Params P;
  uint32_t n = 0;
  uint32_t t0 = 0;
  uint16_t net = 0;
  uint8_t ranch[16];
  uint64_t now = 1000;
  std::mt19937_64 rng;
  std::vector<std::unique_ptr<SimHal>> hal;
  std::vector<std::unique_ptr<Collar>> collars;
  std::vector<CollarIdentity> ids;
  std::vector<uint64_t> next_wake;
  std::vector<float> x, y;
  std::map<uint32_t, int> by_id;
  std::map<uint32_t, std::map<uint8_t, std::vector<uint8_t>>> preload;  // flash to give a collar at init
  std::unique_ptr<BaseRadio> base;
  uint64_t base_tx_end = 0;
  std::vector<Tx> air;
  std::deque<OpSimPulse> pulses;
  OpSimStats st{};

  double link_rssi(double tx_dbm, double d_m) {
    if (d_m < 1) d_m = 1;
    double pl = P.pl_1m_db + 10.0 * P.pl_exp * std::log10(d_m);
    return tx_dbm + P.gain_collar_dbi + P.gain_base_dbi - pl + gauss(rng, P.shadow_db);
  }
  uint32_t airtime(size_t len) { return lora_airtime_ms(len, uint8_t(P.sf), uint32_t(P.bw_hz)); }
  void resolve(uint64_t t);
  void record_pulse(SimHal& h, bool commanded, double v, double e);
};

bool SimHal::gnss_poll(GnssFix& f) {
  if (!gnss_pwr || !sample.valid || sample_id == delivered_id) return false;
  bool hot = ever_fixed && (gnss_on_at - gnss_off_at) < uint64_t(w->P.hot_keep_s * 1000);
  double ttff = hot ? w->P.ttff_hot_ms : w->P.ttff_cold_ms;
  if (double(now - gnss_on_at) < ttff) return false;
  delivered_id = sample_id;
  ever_fixed = true;
  f = sample;
  f.at_ms = now;
  return true;
}

bool SimHal::send(const uint8_t* frame, size_t len) {
  if (busy()) return false;
  Tx t;
  t.from = idx;
  t.to = -1;
  t.start = now;
  t.end = now + w->airtime(len);
  double d = std::sqrt(double(w->x[size_t(idx)]) * w->x[size_t(idx)] + double(w->y[size_t(idx)]) * w->y[size_t(idx)]);
  t.rssi = w->link_rssi(w->P.tx_dbm_collar, d);
  std::memcpy(t.buf, frame, len);
  t.len = len;
  w->air.push_back(t);
  tx_end = t.end;
  rx_from = rx_until = tx_end;  // until listen_after_tx says otherwise
  mah_used += w->P.i_tx * double(t.end - t.start) / 3.6e6;
  w->st.up_tx++;
  w->st.airtime_ms_up += double(t.end - t.start);
  return true;
}

void SimHal::set_arm(bool on) {
  board.advance(now, w->P, mah_used, stim_j);
  board.arm = on;
}

uint32_t SimHal::vcap_mv() {
  board.advance(now, w->P, mah_used, stim_j);
  return uint32_t(board.v * 1000.0);
}

void SimHal::fire_edge() {
  board.advance(now, w->P, mah_used, stim_j);
  // Interlock: FIRE is blocked while CHG is high (DESIGN D7). A dead SCR never conducts.
  if (board.chg >= w->P.interlock_below || board.scr_dead || board.v < 5) return;
  double v = board.v, e = 0.5 * board.c * v * v;
  board.v = 0;
  w->record_pulse(*this, true, v, e);
  last_fire = now;
}

void World::record_pulse(SimHal& h, bool commanded, double v, double e) {
  OpSimPulse p{};
  p.collar = uint32_t(h.idx);
  p.t_ms = now;
  p.v_before = float(v);
  p.energy_j = float(e);  // stored energy at FIRE (the ceiling is on stored energy)
  uint64_t from = h.buzz ? h.buzz_start : now;
  if (h.last_fire > from) from = h.last_fire;
  p.audio_ms = h.buzz ? uint32_t(now - from) : 0;
  p.commanded = commanded ? 1 : 0;
  Collar& c = *h.collar;
  p.state = uint8_t(c.state());
  p.zone = c.zone();
  p.event_id = c.event_id();
  p.pulses_in_event = uint8_t(c.event_pulses() + (commanded ? 1 : 0));
  p.heading_out = c.heading().outward;
  p.stationary = c.heading().stationary;
  p.homing = c.fired_home() ? 1 : 0;
  p.audio_scale_s = c.config().audio_scale_s;
  pulses.push_back(p);
}

void World::resolve(uint64_t t) {
  for (auto& a : air) {
    if (a.resolved || a.end > t) continue;
    a.resolved = true;
    if (a.from >= 0) {
      // Uplink to the base.
      if (P.base_down > 0.5) continue;
      if (base_tx_end > a.start) { st.up_lost_base_busy++; continue; }
      if (a.rssi < P.sens_dbm) { st.up_lost_range++; continue; }
      bool lost = false;
      for (auto& b : air)
        if (&b != &a && b.from >= 0 && b.start < a.end && a.start < b.end && b.rssi + P.capture_db > a.rssi) lost = true;
      if (lost) { st.up_lost_collision++; continue; }
      st.up_rx_ok++;
      RxMeta m;
      m.rssi_dbm = int16_t(a.rssi);
      base->on_rx(a.buf, a.len, m, a.end);
    } else {
      SimHal& h = *hal[size_t(a.to)];
      if (a.rssi < P.sens_dbm) { st.down_lost_range++; continue; }
      if (!(a.start >= h.rx_from && a.start < h.rx_until)) { st.down_lost_closed++; continue; }
      // Codex #66 R2 (2026-12-02): downlinks meet the same air as uplinks. Half duplex: a collar sending while the
      // frame is on the air misses it. Another collar's uplink overlapping it is lost-on-capture at this collar.
      bool busy = false, hit = false;
      for (auto& b : air) {
        if (&b == &a || b.from < 0 || !(b.start < a.end && a.start < b.end)) continue;
        if (b.from == a.to) { busy = true; break; }
        const double dx = x[size_t(b.from)] - x[size_t(a.to)], dy = y[size_t(b.from)] - y[size_t(a.to)];
        // link_rssi counts one collar and the base antenna; here both ends are collars.
        const double at_h = link_rssi(P.tx_dbm_collar, std::sqrt(dx * dx + dy * dy)) - P.gain_base_dbi + P.gain_collar_dbi;
        if (at_h + P.capture_db > a.rssi) hit = true;
      }
      if (busy) { st.down_lost_busy++; continue; }
      if (hit) { st.down_lost_collision++; continue; }
      st.down_rx_ok++;
      h.rxq.emplace_back(a.buf, a.buf + a.len);
    }
  }
  // Keep resolved frames 2 s for overlap checks, then drop them.
  size_t k = 0;
  for (size_t i = 0; i < air.size(); ++i)
    if (!(air[i].resolved && air[i].end + 2000 < t)) air[k++] = air[i];
  air.resize(k);
}

}  // namespace

extern "C" {

void* opsim_create(uint32_t n, uint64_t seed, uint32_t t0_unix, uint16_t net, const uint8_t ranch_key[16]) {
  auto* w = new World();
  w->n = n;
  w->t0 = t0_unix;
  w->net = net;
  std::memcpy(w->ranch, ranch_key, 16);
  w->rng.seed(seed);
  w->base = std::make_unique<BaseRadio>();
  w->base->init(net, 1, ranch_key);
  w->hal.resize(n);
  w->collars.resize(n);
  w->ids.resize(n);
  w->next_wake.assign(n, 0);
  w->x.assign(n, 0);
  w->y.assign(n, 0);
  return w;
}

void opsim_destroy(void* h) { delete static_cast<World*>(h); }

void opsim_base_reboot(void* h) {
  World& w = *static_cast<World*>(h);
  w.base = std::make_unique<BaseRadio>();  // RAM gone; the Pi restores counters over USB
  w.base->init(w.net, 1, w.ranch);
  w.base_tx_end = 0;
}

int opsim_set_param(void* h, const char* name, double v) {
  Params& P = static_cast<World*>(h)->P;
  static const std::map<std::string, double Params::*> m = {
      {"sf", &Params::sf}, {"bw_hz", &Params::bw_hz}, {"base_down", &Params::base_down}, {"tx_dbm_collar", &Params::tx_dbm_collar},
      {"tx_dbm_base", &Params::tx_dbm_base}, {"gain_collar_dbi", &Params::gain_collar_dbi},
      {"gain_base_dbi", &Params::gain_base_dbi}, {"pl_1m_db", &Params::pl_1m_db}, {"pl_exp", &Params::pl_exp},
      {"shadow_db", &Params::shadow_db}, {"sens_dbm", &Params::sens_dbm}, {"capture_db", &Params::capture_db},
      {"i_sleep", &Params::i_sleep}, {"i_wake", &Params::i_wake}, {"wake_ms", &Params::wake_ms},
      {"i_gnss", &Params::i_gnss}, {"i_tx", &Params::i_tx}, {"i_rx", &Params::i_rx}, {"i_buzzer", &Params::i_buzzer},
      {"ttff_hot_ms", &Params::ttff_hot_ms}, {"ttff_cold_ms", &Params::ttff_cold_ms},
      {"batt_mah", &Params::batt_mah}, {"soc0", &Params::soc0}, {"chg_w", &Params::chg_w},
      {"v_max", &Params::v_max}, {"tau_chg_off", &Params::tau_chg_off}, {"interlock_below", &Params::interlock_below},
      {"dump_below", &Params::dump_below}, {"tau_dump", &Params::tau_dump}, {"tau_bleed", &Params::tau_bleed},
      {"cap_meas_sigma", &Params::cap_meas_sigma}, {"motion_mode", &Params::motion_mode}, {"gnss_mode", &Params::gnss_mode},
      {"track_window_s", &Params::track_window_s}, {"track_dist_m", &Params::track_dist_m}, {"load_fraction", &Params::load_fraction}};
  auto it = m.find(name);
  if (it == m.end()) return 0;
  P.*(it->second) = v;
  return 1;
}

uint32_t opsim_nv_export(void* h, uint32_t idx, uint8_t* buf, uint32_t max) {
  World& w = *static_cast<World*>(h);
  if (idx >= w.n || !w.hal[idx]) return 0;
  size_t o = 0;
  for (const auto& [key, data] : w.hal[idx]->nv) {
    if (o + 3 + data.size() > max) return 0;
    buf[o] = key;
    buf[o + 1] = uint8_t(data.size());
    buf[o + 2] = uint8_t(data.size() >> 8);
    std::memcpy(buf + o + 3, data.data(), data.size());
    o += 3 + data.size();
  }
  return uint32_t(o);
}

void opsim_nv_import(void* h, uint32_t idx, const uint8_t* buf, uint32_t n) {
  World& w = *static_cast<World*>(h);
  if (idx >= w.n) return;
  auto& nv = w.preload[idx];
  nv.clear();
  for (size_t o = 0; o + 3 <= n;) {
    const size_t len = size_t(buf[o + 1]) | size_t(buf[o + 2]) << 8;
    if (o + 3 + len > n) break;
    nv[buf[o]].assign(buf + o + 3, buf + o + 3 + len);
    o += 3 + len;
  }
}

int opsim_battery_export(void* h, uint32_t idx, OpSimBattery* out) {
  World& w = *static_cast<World*>(h);
  if (idx >= w.n || !w.hal[idx] || !out) return 0;
  const auto& b = *w.hal[idx];
  *out = {b.soc, b.mah_used, b.mah_solar, b.stim_j, b.soc_origin};
  return 1;
}

int opsim_battery_import(void* h, uint32_t idx, const OpSimBattery* saved) {
  World& w = *static_cast<World*>(h);
  if (idx >= w.n || !w.hal[idx] || !saved) return 0;
  const auto& s = *saved;
  if (!std::isfinite(s.soc) || s.soc < 0 || s.soc > 1 || !std::isfinite(s.mah_used) ||
      !std::isfinite(s.mah_solar) || !std::isfinite(s.stim_j) || !std::isfinite(s.soc_origin) ||
      s.mah_used < 0 || s.stim_j < 0) return 0;
  auto& b = *w.hal[idx];
  b.soc = s.soc;
  b.mah_used = s.mah_used;
  b.mah_solar = s.mah_solar;
  b.stim_j = s.stim_j;
  b.soc_origin = s.soc_origin;
  return 1;
}

void opsim_collar_init(void* h, uint32_t idx, uint32_t collar_id, uint8_t species, uint32_t cap_nf) {
  World& w = *static_cast<World*>(h);
  if (idx >= w.n) return;
  auto hal = std::make_unique<SimHal>();
  hal->w = &w;
  hal->idx = int(idx);
  hal->now = w.now;
  hal->rng.seed(w.rng());
  hal->soc = hal->soc_origin = w.P.soc0;
  hal->board.c = double(cap_nf) * 1e-9 * (1.0 + gauss(w.rng, w.P.cap_meas_sigma));  // true C vs the value measured at provisioning
  hal->board.t = w.now;
  CollarIdentity id;
  id.id = collar_id;
  id.net = w.net;
  id.base_id = 1;
  derive_collar_key(w.ranch, collar_id, id.key);
  id.species = species;
  id.cap_nf = cap_nf;
  id.vmax_mv = uint32_t(w.P.v_max * 1000);
  id.watch_for_drop = true;  // simulated IMU, no access to the drill or attachment state
  id.motion_mode = uint8_t(w.P.motion_mode);
  id.gnss_mode = uint8_t(w.P.gnss_mode);
  id.track_window_ms = uint32_t(w.P.track_window_s * 1000);
  id.track_dist_m = float(w.P.track_dist_m);
  w.ids[idx] = id;
  if (auto it = w.preload.find(idx); it != w.preload.end()) {
    hal->nv = std::move(it->second);
    w.preload.erase(it);  // a later init of this index (a spare collar fitted) starts with blank flash
  }
  for (auto it = w.by_id.begin(); it != w.by_id.end();)  // the collar this one replaces no longer hears its downlinks
    it = it->second == int(idx) ? w.by_id.erase(it) : std::next(it);
  auto c = std::make_unique<Collar>();
  hal->collar = c.get();
  c->boot(hal.get(), id);
  w.next_wake[idx] = w.now;
  w.by_id[collar_id] = int(idx);
  w.hal[idx] = std::move(hal);
  w.collars[idx] = std::move(c);
}

void opsim_collar_kill(void* h, uint32_t idx) {
  World& w = *static_cast<World*>(h);
  if (idx >= w.n || !w.hal[idx]) return;
  SimHal& hh = *w.hal[idx];
  hh.dead = true;
  hh.buzz = 0;
  hh.gnss_pwr = false;
  hh.rx_from = hh.rx_until = 0;
  hh.rxq.clear();
  hh.board.spontaneous = false;
  w.next_wake[idx] = UINT64_MAX;
}

void opsim_inject(void* h, uint32_t idx, int kind) {
  World& w = *static_cast<World*>(h);
  if (idx >= w.n || !w.hal[idx]) return;
  Board& b = w.hal[idx]->board;
  switch (kind) {
    case 0: b.scr_dead = b.arm_stuck = b.spontaneous = false; break;
    case 1: b.scr_dead = true; break;
    case 2: b.spontaneous = true; break;
    case 3: b.arm_stuck = true; break;
    default: break;
  }
}

void opsim_step(void* h, uint32_t dt_ms, const OpSimInput* in, OpSimOutput* out) {
  World& w = *static_cast<World*>(h);
  const Params& P = w.P;
  // Inputs for this step.
  for (uint32_t i = 0; i < w.n; ++i) {
    SimHal* hp = w.hal[i].get();
    if (!hp) continue;
    const OpSimInput& s = in[i];
    w.x[i] = s.x_m;
    w.y[i] = s.y_m;
    hp->sample.valid = s.valid != 0;
    hp->sample.time_s = w.t0 + uint32_t(w.now / 1000);
    hp->sample.lat_e7 = s.lat_e7;
    hp->sample.lon_e7 = s.lon_e7;
    hp->sample.hdop = s.hdop;
    hp->sample.sats = s.sats;
    hp->sample.speed_mps = s.speed_mps;
    hp->sample.course_deg = s.course_deg;
    hp->sample_id++;
    if (s.moving) hp->moved = true;
    hp->solar_ma = s.solar_ma;
    hp->temp = s.temp_c;
    hp->leak_ma = s.leak_ma;
    if (s.reboot) {
      hp->now = w.now;
      hp->board.advance(w.now, P, hp->mah_used, hp->stim_j);
      hp->board.arm = false;  // MCU reset: ARM pin floats, the pump stops
      hp->gnss_pwr = false;
      hp->rxq.clear();
      hp->rx_until = hp->tx_end;
      auto c = std::make_unique<Collar>();
      hp->collar = c.get();
      c->boot(hp, w.ids[i]);
      w.collars[i] = std::move(c);
      w.next_wake[i] = w.now;
    }
  }
  const uint32_t tick = 10;
  for (uint32_t e = 0; e < dt_ms; e += tick) {
    w.now += tick;
    w.base->set_time(w.t0 + uint32_t(w.now / 1000));
    w.resolve(w.now);
    // Base transmits queued downlinks when its radio is free.
    if (w.now >= w.base_tx_end && P.base_down < 0.5) {
      uint8_t fr[kMaxFrame];
      size_t len = 0;
      if (w.base->poll_tx(w.now, fr, len) && len) {
        FrameHeader hd;
        header_read(fr, len, hd);
        auto it = w.by_id.find(hd.dst);
        Tx t;
        t.from = -1;
        t.to = it == w.by_id.end() ? -1 : it->second;
        t.start = w.now;
        t.end = w.now + w.airtime(len);
        t.len = len;
        std::memcpy(t.buf, fr, len);
        if (t.to >= 0) {
          double d = std::sqrt(double(w.x[size_t(t.to)]) * w.x[size_t(t.to)] + double(w.y[size_t(t.to)]) * w.y[size_t(t.to)]);
          t.rssi = w.link_rssi(P.tx_dbm_base, d);
          w.air.push_back(t);
        }
        w.base_tx_end = t.end;
        w.st.down_tx++;
        w.st.airtime_ms_down += double(t.end - t.start);
      }
    }
    const double hours = double(tick) / 3.6e6;
    for (uint32_t i = 0; i < w.n; ++i) {
      SimHal* hp = w.hal[i].get();
      if (!hp) continue;
      SimHal& hh = *hp;
      hh.now = w.now;
      // Continuous loads.
      double ma = P.i_sleep + (hh.gnss_pwr ? P.i_gnss : 0) + (hh.buzz ? P.i_buzzer : 0) +
                  ((w.now >= hh.rx_from && w.now < hh.rx_until) ? P.i_rx : 0) + hh.leak_ma;
      hh.mah_used += ma * double(tick) / 3.6e6 * 1000.0 / 1000.0;
      if (hh.charging()) hh.mah_solar += double(hh.solar_ma) * hours;
      // Pulse board physics and fault injection.
      hh.board.advance(w.now, P, hh.mah_used, hh.stim_j);
      if (hh.board.spontaneous && hh.board.v > 100) {
        double v = hh.board.v;
        hh.board.v = 0;
        hh.board.spontaneous = false;
        w.record_pulse(hh, false, v, 0.5 * hh.board.c * v * v);
      }
      if (hh.dead) continue;
      if (w.next_wake[i] <= w.now) {
        hh.mah_used += P.i_wake * P.wake_ms / 3.6e6;
        w.next_wake[i] = w.collars[i]->wake();
        if (w.next_wake[i] <= w.now) w.next_wake[i] = w.now + tick;
      }
    }
  }
  for (uint32_t i = 0; i < w.n; ++i) {
    SimHal* hp = w.hal[i].get();
    if (!hp) continue;
    SimHal& hh = *hp;
    double net_mah = hh.mah_used - hh.mah_solar;
    hh.soc = hh.soc_origin - net_mah / P.batt_mah;
    if (hh.soc > 1.0) {  // full: extra solar is wasted
      hh.mah_solar -= (hh.soc - 1.0) * P.batt_mah;
      hh.soc = 1.0;
    }
    if (hh.soc < 0) hh.soc = 0;
    const Collar& c = *w.collars[i];
    OpSimOutput& o = out[i];
    o.state = uint8_t(c.state());
    o.zone = c.zone();
    o.gnss_on = c.gnss_on();
    o.safe = c.safe_reason();
    o.buzzer_hz = c.buzzer_hz();
    o.fence_version = c.fence_version();
    o.event_id = c.event_id();
    o.evq = c.event_queue_depth();
    o.heading_out = c.heading().outward;
    o.stationary = c.heading().stationary;
    o.pending = c.fence_pending();
    o.stim_fault = c.stim_faulted();
    o.pulses = c.pulses_total();
    o.audio_cues = c.audio_cues_total();
    o.uplinks = c.uplinks_sent();
    o.stim_faults = c.stim_faults();
    o.misfires = c.misfires();
    o.topups = c.topups();
    o.events_dropped = c.events_dropped();
    o.margin_m = c.last_eval().margin_m;
    o.out_x = c.last_eval().outward.x;
    o.out_y = c.last_eval().outward.y;
    o.soc = float(hh.soc);
    o.mah_used = float(hh.mah_used);
    o.mah_solar = float(hh.mah_solar);
    o.vcap = float(hh.board.v);
    static_assert(op::WH_COUNT == 8, "OpSimOutput.withheld and sim/opsim/native.py hold 8");
    for (uint8_t w = 0; w < 8; ++w) o.withheld[w] = c.withheld(w);
    if (hh.dead) o.buzzer_hz = 0, o.gnss_on = 0, o.heading_out = 0;  // a dead collar is silent
  }
}

int opsim_pop_pulse(void* h, OpSimPulse* p) {
  World& w = *static_cast<World*>(h);
  if (w.pulses.empty()) return 0;
  *p = w.pulses.front();
  w.pulses.pop_front();
  return 1;
}

uint32_t opsim_usb_read(void* h, uint8_t* buf, uint32_t max) {
  return uint32_t(static_cast<World*>(h)->base->usb_take(buf, max));
}

void opsim_usb_write(void* h, const uint8_t* buf, uint32_t n) { static_cast<World*>(h)->base->usb_feed(buf, n); }

uint32_t opsim_airtime_ms(uint32_t len, uint32_t sf, uint32_t bw_hz) { return lora_airtime_ms(len, uint8_t(sf), bw_hz); }

void opsim_stats(void* h, OpSimStats* s) {
  World& w = *static_cast<World*>(h);
  *s = w.st;
  s->now_ms = w.now;
  s->base_rx_bad_auth = w.base->rx_bad_auth();
  s->base_rx_replay = w.base->rx_replay();
}

uint64_t opsim_now_ms(void* h) { return static_cast<World*>(h)->now; }

}  // extern "C"
