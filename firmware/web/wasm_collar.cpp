// The collar firmware core in a web page (firmware/web/README.md): one Collar over a HAL that the page drives with the
// phone's own GPS and motion. Same core, same limits, same cue and pulse sequencing as the board build and the sim.
// What is not real: the radio (no base: uplinks go nowhere), the battery (full), and the pulse board (a model of it;
// a pulse is a vibration and a red screen).
#include <cstddef>
#include <cstdint>
#include <cstring>

#include "op/bytes.hpp"
#include "op/collar.hpp"
#include "op/geofence.hpp"

using namespace op;

#define WF_EXPORT extern "C" __attribute__((visibility("default")))

// ---- freestanding runtime (no libc in this build) ----
extern "C" {
void* memcpy(void* d, const void* s, size_t n) { return __builtin_memcpy(d, s, n); }
void* memmove(void* d, const void* s, size_t n) {
  unsigned char* dd = (unsigned char*)d;
  const unsigned char* ss = (const unsigned char*)s;
  if (dd < ss) for (size_t i = 0; i < n; ++i) dd[i] = ss[i];
  else for (size_t i = n; i-- > 0;) dd[i] = ss[i];
  return d;
}
void* memset(void* d, int c, size_t n) {
  unsigned char* p = (unsigned char*)d;
  for (size_t i = 0; i < n; ++i) p[i] = (unsigned char)c;
  return d;
}
int memcmp(const void* a, const void* b, size_t n) {
  const unsigned char *x = (const unsigned char*)a, *y = (const unsigned char*)b;
  for (size_t i = 0; i < n; ++i) if (x[i] != y[i]) return x[i] < y[i] ? -1 : 1;
  return 0;
}
void __cxa_pure_virtual() { __builtin_trap(); }
int __cxa_atexit(void (*)(void*), void*, void*) { return 0; }
void* __dso_handle = nullptr;
}
void operator delete(void*) noexcept {}
void operator delete(void*, size_t) noexcept {}

namespace {

// Pulse board model, the same shape as the sim's (firmware/sim/sim.cpp Board): ARM charges the cap at ~1 W up to V_MAX;
// with ARM off the CHG node decays and the dump empties the cap; FIRE is blocked while CHG is high (interlock).
struct Board {
  double c = 15e-6, v = 0, chg = 0, v_max = 312;  // pulse board v1 (owner, 2026-12-11; was 10 uF / 250 V)
  bool arm = false;
  uint64_t t = 0;
  void advance(uint64_t now) {
    if (t == 0 || now < t) t = now;
    while (t < now) {
      if (!arm && chg < 1e-3 && v < 0.5) { t = now; return; }
      const double dt = 0.001;
      t += 1;
      // exp(-dt/tau) for the small steps used here, without a libm: 1 - dt/tau is within 0.1 % at these taus.
      if (arm) chg += (1.0 - chg) * (dt / 0.005 > 1 ? 1 : dt / 0.005);
      else chg *= 1.0 - dt / 0.10;
      if (chg > 0.5 && v < v_max) {
        double e = 0.5 * c * v * v + 1.0 * dt;
        const double emax = 0.5 * c * v_max * v_max;
        if (e > emax) e = emax;
        v = __builtin_sqrt(2 * e / c);
      }
      const double tau = chg < 0.3 ? (0.22 * 40 / (0.22 + 40)) : 40;
      v *= 1.0 - dt / tau;
    }
  }
};

struct WebHal final : CollarHal, RadioHal, StimHal {
  uint64_t now = 0;
  GnssFix pending;
  bool has_pending = false;
  bool gnss_pwr = false;
  bool moved = false;
  uint16_t buzz = 0;
  uint8_t nv[8][8 + kMaxFenceBlob];
  uint16_t nv_len[8] = {0};
  Board board;
  uint32_t fired = 0;
  double last_energy_j = 0;
  uint32_t rng = 0x9e3779b9u;

  uint64_t now_ms() override { return now; }
  void gnss_power(bool on) override { gnss_pwr = on; }
  bool gnss_poll(GnssFix& f) override {
    // A fix the phone gave while the firmware had its GPS off never reaches it: the collar sees what its schedule lets
    // it see, as on a board.
    if (!gnss_pwr || !has_pending) return false;
    has_pending = false;
    f = pending;
    f.at_ms = now;
    return true;
  }
  RadioHal& radio() override { return *this; }
  StimHal& stim() override { return *this; }
  void buzzer(uint16_t hz) override { buzz = hz; }
  uint8_t battery_pct() override { return 90; }
  uint16_t solar_mv() override { return 0; }
  int8_t temp_c() override { return 20; }
  bool charging() override { return false; }
  bool imu_moved() override {
    bool m = moved;
    moved = false;
    return m;
  }
  bool nv_load(uint8_t key, uint8_t* buf, size_t len) override {
    if (key >= 8 || nv_len[key] < len) return false;
    std::memcpy(buf, nv[key], len);
    return true;
  }
  bool nv_save(uint8_t key, const uint8_t* buf, size_t len) override {
    if (key >= 8 || len > sizeof(nv[0])) return false;
    std::memcpy(nv[key], buf, len);
    nv_len[key] = uint16_t(len);
    return true;
  }
  uint32_t rand32() override {
    rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5;
    return rng;
  }
  // No base in a walk: frames go nowhere and nothing comes back.
  bool send(const uint8_t*, size_t) override { return true; }
  bool busy() override { return false; }
  void listen_after_tx(uint32_t, uint32_t) override {}
  void extend_rx(uint32_t) override {}
  bool rx_open() override { return false; }
  int recv(uint8_t*, size_t, RxMeta&) override { return 0; }
  void set_arm(bool on) override {
    board.advance(now);
    board.arm = on;
  }
  uint32_t vcap_mv() override {
    board.advance(now);
    return uint32_t(board.v * 1000.0);
  }
  void fire_edge() override {
    board.advance(now);
    if (board.chg >= 0.5 || board.v < 5) return;  // interlock
    last_energy_j = 0.5 * board.c * board.v * board.v;
    board.v = 0;
    ++fired;
    hit_at = now ? now : 1;
  }
  // v1's delivery sense, as the sim's (firmware/sim/sim.cpp) but held flat for 0.1 s (no libm here): ~0.4 V.
  uint64_t hit_at = 0;
  int32_t hit_mv() override { return hit_at && now - hit_at <= 100 ? 400 : 0; }
};

WebHal hal;
Collar collar;
CollarIdentity ident;

// Fence under construction (inclusion ring only, lat/lon in 1e-7 degrees).
int32_t f_lat[kMaxVerts], f_lon[kMaxVerts];
int f_n = 0;

}  // namespace

WF_EXPORT void wf_fence_clear() { f_n = 0; }

WF_EXPORT int wf_fence_add(int32_t lat_e7, int32_t lon_e7) {
  if (f_n >= kMaxVerts) return 0;
  f_lat[f_n] = lat_e7;
  f_lon[f_n] = lon_e7;
  return ++f_n;
}

// Encode the fence the way the server does and put it in the collar's flash; wf_boot then loads it like a reboot
// after a fence was committed over the air. Returns the blob length, or 0 if the fence is not usable.
WF_EXPORT int wf_fence_commit(uint16_t version, uint16_t zone_width_dm) {
  if (f_n < 3) return 0;
  static Fence f;
  f = Fence();
  int64_t slat = 0, slon = 0;
  for (int i = 0; i < f_n; ++i) { slat += f_lat[i]; slon += f_lon[i]; }
  f.origin_lat = int32_t(slat / f_n);
  f.origin_lon = int32_t(slon / f_n);
  f.frame.init(f.origin_lat, f.origin_lon);
  f.version = version;
  f.zone_width_dm = zone_width_dm;
  f.n_polys = 1;
  f.poly[0].n = uint8_t(f_n);
  for (int i = 0; i < f_n; ++i) {
    Vec2 p = f.frame.to_local(f_lat[i], f_lon[i]);
    f.poly[0].x_dm[i] = int32_t(p.x * 10.0f + (p.x >= 0 ? 0.5f : -0.5f));
    f.poly[0].y_dm[i] = int32_t(p.y * 10.0f + (p.y >= 0 ? 0.5f : -0.5f));
  }
  f.valid = true;
  static uint8_t buf[8 + kMaxFenceBlob];
  size_t n = fence_encode(f, buf + 8, kMaxFenceBlob);
  if (n == 0) return 0;
  put_u16(buf, version);
  put_u16(buf + 2, uint16_t(n));
  put_u32(buf + 4, crc32(buf + 8, n));
  hal.nv_save(NV_FENCE, buf, 8 + n);
  return int(n);
}

// Power the collar on (or reset it). Flash (the fence, pulse history) survives, as on a board.
WF_EXPORT void wf_boot(double now_ms, uint8_t species, uint8_t motion_mode) {
  hal.now = uint64_t(now_ms);
  hal.board = Board();
  hal.buzz = 0;
  ident = CollarIdentity();
  ident.id = 1;
  ident.species = species;
  ident.motion_mode = motion_mode;
  ident.cap_nf = uint32_t(hal.board.c * 1e9 + 0.5);
  ident.vmax_mv = uint32_t(hal.board.v_max * 1000);
  collar = Collar();
  collar.boot(&hal, ident);
}

// A fix from the phone. time_s: GPS time (Unix seconds). hdop/sats come from the phone's accuracy (see walk.js).
WF_EXPORT void wf_fix(double now_ms, uint32_t time_s, int32_t lat_e7, int32_t lon_e7, float hdop, uint8_t sats,
                      float speed_mps, float course_deg) {
  hal.now = uint64_t(now_ms);
  GnssFix f;
  f.valid = true;
  f.time_s = time_s;
  f.lat_e7 = lat_e7;
  f.lon_e7 = lon_e7;
  f.hdop = hdop;
  f.sats = sats;
  f.speed_mps = speed_mps;
  f.course_deg = course_deg;
  hal.pending = f;
  hal.has_pending = true;
}

WF_EXPORT void wf_motion() { hal.moved = true; }

// Run the firmware up to now; returns the next time it wants to wake (ms on the same clock).
WF_EXPORT double wf_wake(double now_ms) {
  hal.now = uint64_t(now_ms);
  return double(collar.wake());
}

WF_EXPORT int wf_state() { return int(collar.state()); }
WF_EXPORT int wf_zone() { return collar.zone(); }
WF_EXPORT int wf_buzzer_hz() { return hal.buzz; }
WF_EXPORT int wf_gnss_on() { return hal.gnss_pwr ? 1 : 0; }
WF_EXPORT int wf_safe_reason() { return collar.safe_reason(); }
WF_EXPORT int wf_fence_version() { return collar.fence_version(); }
WF_EXPORT float wf_margin_m() { return collar.last_eval().ok ? collar.last_eval().margin_m : 1e9f; }
WF_EXPORT int wf_heading_out() { return collar.heading().outward ? 1 : 0; }
WF_EXPORT int wf_stationary() { return collar.heading().stationary ? 1 : 0; }
WF_EXPORT float wf_speed() { return collar.heading().speed; }
WF_EXPORT int wf_pulses() { return int(hal.fired); }
WF_EXPORT int wf_pulses_firmware() { return int(collar.pulses_total()); }
WF_EXPORT int wf_audio_cues() { return int(collar.audio_cues_total()); }
WF_EXPORT int wf_event_id() { return collar.event_id(); }
WF_EXPORT float wf_last_pulse_j() { return float(hal.last_energy_j); }
WF_EXPORT float wf_vcap() { return float(hal.board.v); }
WF_EXPORT int wf_stim_faults() { return int(collar.stim_faults()); }
