// Fencecraft collar on the Seeed Wio Tracker L1 (Zephyr). The same collar core as the simulator and host tests
// (firmware/common); this file only wires it to the board and gives it an identity.
//
// Identity: written once over the USB console and kept in flash:
//   provision <collar id> <net, hex> <base id> <collar key, 32 hex>
// The key is the collar's own (K_collar, derived by the ranch at provisioning); the ranch key never goes on a collar.
// Until it is provisioned the collar stays off the air. `status` prints what it is doing.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>

#include <zephyr/console/console.h>
#include <zephyr/drivers/watchdog.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/sys/reboot.h>

#include "board_hal.hpp"
#include "op/collar.hpp"
#include "op/stim.hpp"

LOG_MODULE_REGISTER(collar, LOG_LEVEL_INF);

namespace {

// Watchdog: the collar restarts if the loop stops for this long (it boots into what flash holds: fence, counters).
// The nRF watchdog keeps counting in sleep, so the loop never sleeps longer than kFeedMs.
constexpr uint32_t kWatchdogMs = 60000, kFeedMs = 15000;
const struct device* const kWdt = DEVICE_DT_GET(DT_ALIAS(watchdog0));
int g_wdt_channel = -1;

void watchdog_start() {
  if (!device_is_ready(kWdt)) {
    LOG_ERR("watchdog not ready: running without one");
    return;
  }
  struct wdt_timeout_cfg cfg {};
  cfg.window.min = 0;
  cfg.window.max = kWatchdogMs;
  cfg.flags = WDT_FLAG_RESET_SOC;
  g_wdt_channel = wdt_install_timeout(kWdt, &cfg);
  if (g_wdt_channel < 0 || wdt_setup(kWdt, WDT_OPT_PAUSE_HALTED_BY_DBG)) {
    LOG_ERR("watchdog setup failed: running without one");
    g_wdt_channel = -1;
  }
}

void watchdog_feed() {
  if (g_wdt_channel >= 0) wdt_feed(kWdt, g_wdt_channel);
}

constexpr uint8_t kNvIdentity = 0x20;  // above the core's own NvKey values
constexpr uint32_t kIdentityMagic = 0x46434944;  // "FCID"

// Per-board calibration from bring-up (hardware/stimulus/docs/bringup-v1.md T4★; owner 2026-12-11 A1/A2):
//   cal <vmax volts> <charge timeout ms>
// vmax: a margin below the board's measured OV cut or plateau. Bounds: the target can't exceed the OV cut's top (345 V)
// or it is never reached; the timeout stays 1-10 s so a dead charger is still found. Energy stays capped by the species
// ceiling and the hardware whatever is stored here.
constexpr uint8_t kNvCal = 0x21;
constexpr uint32_t kCalMagic = 0x4643434C;  // "FCCL"
constexpr uint32_t kVmaxDefaultMv = 312000, kVmaxMinMv = 100000, kVmaxMaxMv = 345000;
constexpr uint32_t kTimeoutMinMs = 1000, kTimeoutMaxMs = 10000;
struct StoredCal {
  uint32_t magic;
  uint32_t vmax_mv;
  uint32_t charge_timeout_ms;
};

struct StoredIdentity {
  uint32_t magic;
  uint32_t id;
  uint16_t net;
  uint32_t base_id;
  uint8_t key[16];
};

fc::BoardHal g_hal;
op::Collar g_collar;
K_SEM_DEFINE(g_provisioned, 0, 1);
volatile bool g_running = false;

StoredCal load_cal() {
  StoredCal c{};
  if (!g_hal.nv_load(kNvCal, reinterpret_cast<uint8_t*>(&c), sizeof(c)) || c.magic != kCalMagic) {
    c = StoredCal{kCalMagic, kVmaxDefaultMv, 0};
  }
  return c;
}

// The cattle energy ceiling (#113) on this board's store, as a reading: the sequencer latches only above it.
[[maybe_unused]] uint32_t cattle_danger_mv(uint32_t cap_nf) {
  return uint32_t(std::sqrt(2.0 * op::limits::ENERGY_CEILING_MJ_CATTLE * 1e-3 / (double(cap_nf) * 1e-9)) * 1000.0);
}
constexpr uint32_t kCapNf = 15000;  // pulse board v1: C6 + C6B

bool hex_bytes(const char* s, uint8_t* out, size_t n) {
  if (std::strlen(s) != n * 2) return false;
  for (size_t i = 0; i < n; ++i) {
    char b[3] = {s[2 * i], s[2 * i + 1], 0};
    char* end = nullptr;
    unsigned long v = std::strtoul(b, &end, 16);
    if (*end) return false;
    out[i] = uint8_t(v);
  }
  return true;
}

void status() {
  uint64_t now = g_hal.now_ms();
  std::printf("fencecraft collar: %s, fence v%u%s, state %u zone %u, gnss %s, cues %u, pulses %u, flags 0x%x, "
              "uplinks %u, parts failed 0x%x\n",
              g_running ? "running" : "not provisioned", g_collar.fence_version(),
              g_collar.fence_pending() ? " (+pending)" : "", unsigned(g_collar.state()), g_collar.zone(),
              g_collar.gnss_on() ? "on" : "off", unsigned(g_collar.audio_cues_total()),
              unsigned(g_collar.pulses_total()), unsigned(g_running ? g_collar.status_flags(now) : 0),
              unsigned(g_collar.uplinks_sent()), unsigned(g_hal.failed_parts()));
  // Due pulses not given, by the first gate that blocked them (op::Withheld).
  std::printf("withheld: training/level %u, safe %u, battery %u, fix %u, direction %u, day cap %u, interval %u, event cap %u\n",
              unsigned(g_collar.withheld(0)), unsigned(g_collar.withheld(1)), unsigned(g_collar.withheld(2)),
              unsigned(g_collar.withheld(3)), unsigned(g_collar.withheld(4)), unsigned(g_collar.withheld(5)),
              unsigned(g_collar.withheld(6)), unsigned(g_collar.withheld(7)));
}


// Power bench A3 (collar-energy README): time to a fix after the GPS has been off. Before provisioning only. Prints one
// line per fix the receiver reports, then a summary; the summary is kept in RAM so `gpstest last` reads it after the
// USB lead goes back in (the run itself happens unplugged when the battery current is being logged).
struct GpsTest {
  bool done = false;
  uint32_t ran_s = 0, first_fix_ms = 0, good_ms = 0, fixes = 0;
  uint8_t sats = 0;
  uint16_t hdop_x10 = 0;
} g_gpstest;
constexpr uint32_t kGpsTestDefaultS = 120, kGpsTestMaxS = 1800;
constexpr uint16_t kGoodHdopX10 = 20;  // "useful" fix: HDOP under 2

void print_ms(const char* what, uint32_t ms) {
  if (ms) std::printf("%s %u.%u s", what, unsigned(ms / 1000), unsigned(ms % 1000 / 100));
  else std::printf("%s none", what);
}

void gpstest_summary() {
  const GpsTest& g = g_gpstest;
  if (!g.done) {
    std::printf("gpstest: no run yet\n");
    return;
  }
  std::printf("gpstest: %u s run, %u fixes, ", unsigned(g.ran_s), unsigned(g.fixes));
  print_ms("first fix", g.first_fix_ms);
  print_ms(", HDOP<2", g.good_ms);
  std::printf(", last %u sats HDOP %u.%u\n", unsigned(g.sats), unsigned(g.hdop_x10 / 10), unsigned(g.hdop_x10 % 10));
}

void gpstest(uint32_t secs) {
  g_gpstest = GpsTest{};
  op::GnssFix f;
  g_hal.gnss_power(true);
  while (g_hal.gnss_poll(f)) {}  // drop a fix left from an earlier `gps on` (polls return nothing while it is off)
  const uint64_t t0 = g_hal.now_ms();
  std::printf("gpstest: GPS on for %u s; s, fix, sats, HDOP, lat, lon (1e-7 deg)\n", unsigned(secs));
  for (uint64_t now = t0; now - t0 < uint64_t(secs) * 1000; now = g_hal.now_ms()) {
    k_msleep(100);
    if (!g_hal.gnss_poll(f)) continue;
    const uint32_t ms = uint32_t(g_hal.now_ms() - t0);
    const uint16_t hdop_x10 = uint16_t(f.hdop >= 99.0f ? 990 : f.hdop * 10.0f + 0.5f);
    GpsTest& g = g_gpstest;
    g.sats = f.sats;
    g.hdop_x10 = hdop_x10;
    if (f.valid) {
      ++g.fixes;
      if (!g.first_fix_ms) g.first_fix_ms = ms ? ms : 1;
      if (!g.good_ms && hdop_x10 < kGoodHdopX10) g.good_ms = ms ? ms : 1;
    }
    std::printf("%u.%u %s %u %u.%u %d %d\n", unsigned(ms / 1000), unsigned(ms % 1000 / 100), f.valid ? "fix" : "no",
                unsigned(f.sats), unsigned(hdop_x10 / 10), unsigned(hdop_x10 % 10), int(f.lat_e7), int(f.lon_e7));
  }
  g_hal.gnss_power(false);
  g_gpstest.ran_s = secs;
  g_gpstest.done = true;
  gpstest_summary();
  std::printf("gps off\n");
}

#if CONFIG_FC_PULSE_BOARD
// Pulse board bring-up from this console (hardware/stimulus/docs/bringup-v1.md). Only while not provisioned, so the
// collar's own cues never share the board. `charge`, `pulse`, `ilock` and `hold` run the collar's own PulseSequencer:
// the code the cows get. `ilock` sends one raw FIRE edge halfway through a charge, while ARM runs (T6: the interlock
// must hold it off). `hold` keeps the store at its target, topping it up, for long enough to pull the battery by hand
// (T7). `run` holds ARM with no voltage target (the OV-cut test, T4★) but stops above the cattle energy limit, the
// same reading the collar latches on, so a cut that fails can't take the store to the TVS. `fire` is one raw FIRE edge.
enum BenchCmd : uint8_t { B_NONE, B_CHARGE, B_PULSE, B_ILOCK, B_HOLD, B_RUN, B_STOP };
volatile uint8_t g_bench = B_NONE;
volatile uint32_t g_bench_mv = 0;
volatile uint32_t g_bench_s = 0;  // `hold` seconds
constexpr uint32_t kHoldDefaultS = 20, kHoldMaxS = 60;
constexpr uint32_t kIlockMinMs = 20;  // past the interlock's first ~1 ms after ARM starts (Codex pass 2 S1)

void bench_watch(uint64_t from, uint32_t ms) {  // VCAP every 250 ms: the dump after ARM stops
  for (uint64_t t = from; g_hal.now_ms() - t < ms && g_bench != B_STOP; k_msleep(250))
    std::printf("  %5u ms  %u V\n", unsigned(g_hal.now_ms() - t), unsigned(g_hal.vcap_mv() / 1000));
}

void bench_thread(void*, void*, void*) {
  op::PulseSequencer seq;
  for (;;) {
    k_msleep(10);
    const uint8_t c = g_bench;
    if (c == B_NONE || c == B_STOP) { g_bench = B_NONE; continue; }
    g_bench = B_NONE;
    if (seq.faulted()) std::printf("sequencer fault %u, cleared\n", unsigned(seq.fault_reason()));
    const StoredCal cal = load_cal();  // `cal` applies to the next bench command
    seq.init(&g_hal, cal.vmax_mv, cattle_danger_mv(kCapNf), cal.charge_timeout_ms);
    g_hal.battery_pct();  // a fresh cell reading for the ARM wave
    const uint64_t t0 = g_hal.now_ms();
    uint64_t printed = t0;
    if (c == B_RUN) {
      const uint32_t limit = cattle_danger_mv(kCapNf);
      g_hal.set_arm(true);
      uint32_t peak = 0;
      bool over = false;
      while (g_bench != B_STOP && g_hal.now_ms() - t0 < 60000) {
        k_msleep(10);
        const uint32_t v = g_hal.vcap_mv();  // also steps the ARM wave with the store
        if (v > peak) peak = v;
        if (v > limit) { over = true; break; }
        if (g_hal.now_ms() - printed >= 1000) { printed = g_hal.now_ms(); std::printf("  %u s  %u V\n", unsigned((printed - t0) / 1000), unsigned(v / 1000)); }
      }
      g_hal.set_arm(false);
      if (over) {
        std::printf("STOPPED at %u V, over the %u V limit: the OV cut did not stop the charger. Stop the bring-up.\n",
                    unsigned(peak / 1000), unsigned(limit / 1000));
      }
      std::printf("run stopped: peak %u V (store); VCAP pin %u mV\n", unsigned(peak / 1000), unsigned(peak / 1338 * 10));
      bench_watch(g_hal.now_ms(), 3000);
      continue;
    }
    if (!seq.arm(g_bench_mv, t0)) { std::printf("refused: fault %u or store already charged\n", unsigned(seq.fault_reason())); continue; }
    if (c == B_PULSE) seq.request_fire(g_hal.now_ms());
    bool reported = false;
    uint64_t t_edge = 0, t_held = 0;  // ilock: when the edge went out; hold: when the store first reached the target
    uint32_t v_edge = 0, v_low = 0;
    for (;;) {
      k_msleep(10);
      const uint64_t now = g_hal.now_ms();
      if (g_bench == B_STOP) { seq.abort(now); std::printf("stopped\n"); break; }
      seq.tick(now);
      if (c == B_ILOCK && !t_edge && seq.state() == op::PulseSequencer::CHARGING && now - t0 >= kIlockMinMs &&
          g_hal.vcap_mv() >= g_bench_mv / 2) {
        v_edge = v_low = g_hal.vcap_mv();
        g_hal.fire_edge();  // ARM is running: the interlock must hold this off
        t_edge = now ? now : 1;
        std::printf("FIRE edge at %u V while ARM runs\n", unsigned(v_edge / 1000));
      }
      if (t_edge && now - t_edge <= 200) {
        const uint32_t v = g_hal.vcap_mv();
        if (v < v_low) v_low = v;
      }
      if ((c == B_CHARGE || c == B_ILOCK) && seq.state() == op::PulseSequencer::HOLD && !reported) {
        reported = true;
        std::printf("reached %u V in %u ms; ARM off\n", unsigned(g_hal.vcap_mv() / 1000), unsigned(now - t0));
        seq.abort(now);
        if (c == B_ILOCK && !t_edge) {
          std::printf("no FIRE edge sent: the charge passed half the target too fast; try a higher target\n");
        } else if (c == B_ILOCK) {
          const bool held = v_low + op::limits::VCAP_DROP_MV > v_edge;
          std::printf("lowest within 200 ms of the edge %u V: %s\n", unsigned(v_low / 1000),
                      held ? "the interlock held FIRE off (pass)" : "the store dropped: the interlock let FIRE through (fail)");
        }
        break;
      }
      if (c == B_HOLD && seq.state() == op::PulseSequencer::HOLD && !t_held) {
        t_held = now ? now : 1;
        std::printf("reached %u V in %u ms; holding %u s, pull the battery from J3 now\n",
                    unsigned(g_hal.vcap_mv() / 1000), unsigned(now - t0), unsigned(g_bench_s));
      }
      if (c == B_HOLD && t_held) {
        if (now - printed >= 1000) {
          printed = now;
          std::printf("  %u s  %u V, %u top-ups\n", unsigned((now - t_held) / 1000), unsigned(g_hal.vcap_mv() / 1000),
                      unsigned(seq.topups()));
        }
        if (now - t_held >= uint64_t(g_bench_s) * 1000) {
          std::printf("held %u s, %u top-ups, no fault; ARM off\n", unsigned(g_bench_s), unsigned(seq.topups()));
          seq.abort(now);
          break;
        }
      }
      const op::StimResult r = seq.take_result();
      if (r != op::STIM_NONE && c == B_HOLD) {
        std::printf("result %u after %u s; ARM off\n", unsigned(r), unsigned(t_held ? (now - t_held) / 1000 : 0));
        break;
      }
      if (r != op::STIM_NONE) {
        std::printf("result %u: before %u V, after %u V, HIT peak %d mV, %u ms\n", unsigned(r),
                    unsigned(seq.v_before_mv() / 1000), unsigned(seq.v_after_mv() / 1000), int(seq.hit_peak_mv()),
                    unsigned(now - t0));
        if (c == B_ILOCK && t_edge && r == op::STIM_FAULT_UNCOMMANDED)
          std::printf("the store dropped after the edge: the interlock let FIRE through (fail)\n");
        break;
      }
      if (seq.faulted()) { std::printf("fault %u\n", unsigned(seq.fault_reason())); break; }
    }
    seq.take_result();
    bench_watch(g_hal.now_ms(), 3000);
  }
}
K_THREAD_DEFINE(g_bench_tid, 2048, bench_thread, nullptr, nullptr, nullptr, 6, 0, 0);
#endif

void console_thread(void*, void*, void*) {
  console_getline_init();
  for (;;) {
    char* line = console_getline();
    if (!line) continue;
    char cmd[16] = {0}, keyhex[40] = {0};
    unsigned long id = 0, base = 0;
    unsigned int net = 0;
    if (std::sscanf(line, "%15s", cmd) != 1) continue;
    if (!std::strcmp(cmd, "status")) {
      status();
    } else if (!std::strcmp(cmd, "gps")) {
      // Power bench (collar-energy README): the GPS receiver on or off by hand, to read its current with a meter in the
      // battery lead. Only before provisioning, so it never fights the collar's own schedule.
      char arg[8] = {0};
      if (g_running) {
        std::printf("error: gps on/off only before provisioning\n");
      } else if (std::sscanf(line, "%*s %7s", arg) != 1 || (std::strcmp(arg, "on") && std::strcmp(arg, "off"))) {
        std::printf("error: gps <on|off>\n");
      } else {
        g_hal.gnss_power(arg[1] == 'n');
        std::printf("gps %s\n", arg);
      }
    } else if (!std::strcmp(cmd, "gpstest")) {
      // gpstest [seconds]: GPS on, time to a fix, GPS off (power bench A3). gpstest last: the summary again.
      char arg[8] = {0};
      unsigned long secs = kGpsTestDefaultS;
      const bool has_arg = std::sscanf(line, "%*s %7s", arg) == 1;
      if (has_arg && !std::strcmp(arg, "last")) {
        gpstest_summary();
      } else if (g_running) {
        std::printf("error: gpstest only before provisioning\n");
      } else if (has_arg && (std::sscanf(arg, "%lu", &secs) != 1 || !secs || secs > kGpsTestMaxS)) {
        std::printf("error: gpstest [seconds 1-%u, default %u] | gpstest last\n", unsigned(kGpsTestMaxS),
                    unsigned(kGpsTestDefaultS));
      } else {
        gpstest(uint32_t(secs));
      }
    } else if (!std::strcmp(cmd, "provision")) {
      StoredIdentity s{};
      if (std::sscanf(line, "provision %lu %x %lu %39s", &id, &net, &base, keyhex) != 4 || !id || net > 0xFFFF ||
          !hex_bytes(keyhex, s.key, sizeof(s.key))) {
        std::printf("error: provision <collar id> <net hex> <base id> <32 hex key>\n");
        continue;
      }
      s.magic = kIdentityMagic;
      s.id = uint32_t(id);
      s.net = uint16_t(net);
      s.base_id = uint32_t(base);
      g_hal.nv_save(kNvIdentity, reinterpret_cast<const uint8_t*>(&s), sizeof(s));
      std::printf("ok %lu: restarting\n", id);
      k_msleep(200);
      sys_reboot(SYS_REBOOT_COLD);
#if CONFIG_FC_PULSE_BOARD
    } else if (!std::strcmp(cmd, "cal")) {
      unsigned long vmax = 0, tmo = 0;
      const int n = std::sscanf(line, "cal %lu %lu", &vmax, &tmo);
      if (n == 2) {
        if (vmax * 1000 < kVmaxMinMv || vmax * 1000 > kVmaxMaxMv || tmo < kTimeoutMinMs || tmo > kTimeoutMaxMs) {
          std::printf("error: cal <vmax volts 100-345> <charge timeout ms 1000-10000>\n");
          continue;
        }
        StoredCal c{kCalMagic, uint32_t(vmax * 1000), uint32_t(tmo)};
        if (!g_hal.nv_save(kNvCal, reinterpret_cast<const uint8_t*>(&c), sizeof(c))) {
          std::printf("error: save failed\n");
          continue;
        }
      } else if (n > 0) {
        std::printf("error: cal <vmax volts 100-345> <charge timeout ms 1000-10000>\n");
        continue;
      }
      const StoredCal c = load_cal();
      std::printf("cal: vmax %u V, charge timeout %u ms%s (the collar applies it at the next restart)\n",
                  unsigned(c.vmax_mv / 1000), unsigned(c.charge_timeout_ms ? c.charge_timeout_ms : op::limits::CHARGE_TIMEOUT_MS),
                  c.charge_timeout_ms ? "" : " (default)");
    } else if (!std::strcmp(cmd, "stop") || !std::strcmp(cmd, "x")) {
      g_bench = B_STOP;  // allowed even once provisioned
    } else if (g_running && (!std::strcmp(cmd, "vcap") || !std::strcmp(cmd, "charge") || !std::strcmp(cmd, "pulse") ||
                             !std::strcmp(cmd, "ilock") || !std::strcmp(cmd, "hold") || !std::strcmp(cmd, "run") ||
                             !std::strcmp(cmd, "fire"))) {
      std::printf("error: bench commands only before provisioning\n");
    } else if (!std::strcmp(cmd, "vcap")) {
      const uint8_t pct = g_hal.battery_pct();
      if (pct == op::BATT_UNKNOWN) std::printf("store %u V, HIT %d mV, battery unknown\n", unsigned(g_hal.vcap_mv() / 1000), int(g_hal.hit_mv()));
      else std::printf("store %u V, HIT %d mV, battery %u %%\n", unsigned(g_hal.vcap_mv() / 1000), int(g_hal.hit_mv()), unsigned(pct));
    } else if (!std::strcmp(cmd, "charge") || !std::strcmp(cmd, "pulse") || !std::strcmp(cmd, "ilock") ||
               !std::strcmp(cmd, "hold")) {
      unsigned long v = 0, s = kHoldDefaultS;
      const uint32_t vmax = load_cal().vmax_mv;
      const int n = std::sscanf(line, "%*s %lu %lu", &v, &s);
      if (n < 1 || !v || v * 1000 > vmax || (n == 2 && (cmd[0] != 'h' || !s || s > kHoldMaxS))) {
        if (cmd[0] == 'h') std::printf("error: hold <volts, 1-%u (cal vmax)> [seconds, 1-%u, default %u]\n",
                                       unsigned(vmax / 1000), unsigned(kHoldMaxS), unsigned(kHoldDefaultS));
        else std::printf("error: %s <volts, 1-%u (cal vmax)>\n", cmd, unsigned(vmax / 1000));
        continue;
      }
      g_bench_mv = uint32_t(v * 1000);
      g_bench_s = uint32_t(s);
      g_bench = cmd[0] == 'c' ? B_CHARGE : cmd[0] == 'p' ? B_PULSE : cmd[0] == 'i' ? B_ILOCK : B_HOLD;
    } else if (!std::strcmp(cmd, "run")) {
      g_bench = B_RUN;
    } else if (!std::strcmp(cmd, "fire")) {
      g_hal.fire_edge();
      std::printf("FIRE edge\n");
#endif
    } else {
      std::printf("error: unknown command (status, provision, gps, gpstest; pulse board: vcap, charge, pulse, ilock, hold, run, fire, stop)\n");
    }
  }
}
K_THREAD_DEFINE(g_console, 2048, console_thread, nullptr, nullptr, nullptr, 7, 0, 0);

}  // namespace

int main() {
  if (int rc = g_hal.init()) LOG_WRN("board came up with parts missing (0x%x, first error %d)", g_hal.failed_parts(), rc);
  StoredIdentity s{};
  if (!g_hal.nv_load(kNvIdentity, reinterpret_cast<uint8_t*>(&s), sizeof(s)) || s.magic != kIdentityMagic) {
    LOG_INF("not provisioned: off the air until `provision` on the USB console");
    k_sem_take(&g_provisioned, K_FOREVER);  // provisioning restarts the collar, so this never returns
  }
  op::CollarIdentity id;
  id.id = s.id;
  id.net = s.net;
  id.base_id = s.base_id;
  std::memcpy(id.key, s.key, sizeof(id.key));
  id.species = op::SPECIES_CATTLE;
  // Pulse board v1 (rev B, fab/B): store C6 10 uF + C6B 5 uF, charge target 312 V (hardware/stimulus/STATE.md P12).
  // Not the struct defaults (10 uF / 250 V, the sim's older board): Codex B-I1, 2026-12-11. Measured C replaces
  // cap_nf at provisioning once a board exists. The StimHal is still a stub, so nothing fires yet.
  id.cap_nf = kCapNf;
  const StoredCal cal = load_cal();
  id.vmax_mv = cal.vmax_mv;
  id.charge_timeout_ms = cal.charge_timeout_ms;
  id.motion_mode = 1;  // no IMU on this board: movement from the GPS track (#54)
  watchdog_start();  // only once provisioned: an unprovisioned collar waits on the console indefinitely
  g_collar.boot(&g_hal, id);
  g_running = true;
  LOG_INF("collar %u up, net 0x%04x", unsigned(id.id), id.net);
  for (;;) {
    watchdog_feed();
    uint64_t next = g_collar.wake();
    g_hal.service();
    uint64_t edge = g_hal.next_edge();
    uint64_t until = edge < next ? edge : next;
    uint64_t feed_by = g_hal.now_ms() + kFeedMs;
    g_hal.sleep_until(until < feed_by ? until : feed_by);
    g_hal.service();
  }
  return 0;
}
