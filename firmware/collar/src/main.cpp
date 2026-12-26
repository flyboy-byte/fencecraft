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
volatile bool g_running = false;
volatile bool g_pair_ready = false;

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

// Bench radio walk (`ping on`): two blank boards send each other their GPS position about every 5 s and log what they
// hear, in RAM like `gps log`. It TRANSMITS: LoRa antenna on first. Not the fence protocol: positions go out unencrypted.
struct __attribute__((packed)) PingFrame {
  uint32_t magic, id, seq, t_ms;
  int32_t lat_e7, lon_e7;
  uint8_t fix, sats;
  uint16_t heard;       // frames the sender has heard from the other board
  int16_t heard_rssi;   // and how strong the last one was: the other direction of the link
};
static_assert(sizeof(PingFrame) <= op::kMaxFrame);
constexpr uint32_t kPingMagic = 0x31504346;  // "FCP1"
struct PingRow {
  uint32_t t_ms, seq;
  int32_t lat_e7, lon_e7;  // where the sender was
  int16_t rssi, heard_rssi;
  uint16_t heard;
  int8_t snr;
  uint8_t fix, sats;
};
constexpr size_t kPingRows = 2048;
PingRow g_ping_rows[kPingRows];
size_t g_ping_count = 0;  // all rows ever; the newest kPingRows are kept
K_MUTEX_DEFINE(g_ping_lock);
K_SEM_DEFINE(g_ping_start, 0, 1);
volatile bool g_ping = false;
// `ping wait`: log GPS and listen, silent until the other board is heard. Kept in flash until `ping off`, so a board
// walking on its battery still joins in after losing power.
volatile bool g_ping_wait = false;
constexpr uint8_t kNvPingWait = 0x22;
void save_ping_wait(bool on) {
  const uint8_t v = on;
  g_hal.nv_save(kNvPingWait, &v, 1);
}

void print_ping(const char* tag, const PingRow& r) {
  std::printf("%s,%u,%u,%u,%d,%d,%u,%d,%d,%u,%d\n", tag, unsigned(r.t_ms), unsigned(r.seq), unsigned(r.fix),
              int(r.lat_e7), int(r.lon_e7), unsigned(r.sats), int(r.rssi), int(r.snr), unsigned(r.heard),
              int(r.heard_rssi));
}

void ping_loop() {  // on the main thread, which is otherwise idle until provisioning
  const uint64_t start = g_hal.now_ms();
  uint64_t next = start + 1000;
  uint32_t seq = 0;
  bool talking = !g_ping_wait;
  uint16_t heard = 0;
  int16_t heard_rssi = 0;
  op::GnssFix fix{};
  g_hal.gnss_power(true);
  g_hal.track_begin(true);
  k_mutex_lock(&g_ping_lock, K_FOREVER);
  g_ping_count = 0;
  k_mutex_unlock(&g_ping_lock);
  g_hal.listen_always();
  while (g_ping) {
    const uint64_t now = g_hal.now_ms();
    op::GnssFix f;
    if (g_hal.gnss_poll(f)) fix = f;
    const bool fresh = fix.valid && now - fix.at_ms < 5000;
    if (talking && now >= next) {
      const PingFrame p{kPingMagic, g_hal.device_id(), seq, uint32_t(now - start), fresh ? fix.lat_e7 : 0,
                        fresh ? fix.lon_e7 : 0, uint8_t(fresh), fix.sats, heard, heard_rssi};
      const bool sent = g_hal.send(reinterpret_cast<const uint8_t*>(&p), sizeof(p));
      g_hal.listen_always();
      print_ping(sent ? "tx" : "txfail", {p.t_ms, p.seq, p.lat_e7, p.lon_e7, 0, heard_rssi, heard, 0, p.fix, p.sats});
      ++seq;
      next = now + 4000 + g_hal.rand32() % 2000;  // spread out, so the two don't keep talking over each other
    }
    uint8_t buf[op::kMaxFrame];
    op::RxMeta m;
    while (int n = g_hal.recv(buf, sizeof(buf), m)) {
      PingFrame p;
      if (n != int(sizeof(p))) continue;
      std::memcpy(&p, buf, sizeof(p));
      if (p.magic != kPingMagic || p.id == g_hal.device_id()) continue;
      ++heard;
      if (!talking) {
        talking = true;
        next = now + 1000 + g_hal.rand32() % 1000;
      }
      heard_rssi = m.rssi_dbm;
      const PingRow r{uint32_t(now - start), p.seq, p.lat_e7, p.lon_e7, m.rssi_dbm, p.heard_rssi, p.heard,
                      int8_t(m.snr_db_x4 / 4), p.fix, p.sats};
      k_mutex_lock(&g_ping_lock, K_FOREVER);
      g_ping_rows[g_ping_count++ % kPingRows] = r;
      k_mutex_unlock(&g_ping_lock);
      print_ping("rx", r);
    }
    g_hal.service();
    g_hal.sleep_until(g_hal.now_ms() + 20);
  }
  while (g_hal.busy()) k_msleep(5);
  g_hal.listen_after_tx(0, 0);
  g_hal.service();  // receiver off
  g_hal.gnss_power(false);
  g_hal.track_begin(false);
}

void ping_log() {
  size_t i = 0, sent = 0;
  for (;; ++i) {
    PingRow r;
    k_mutex_lock(&g_ping_lock, K_FOREVER);
    if (i == 0 && g_ping_count > kPingRows) i = g_ping_count - kPingRows;
    const bool more = i < g_ping_count;
    if (more) r = g_ping_rows[i % kPingRows];
    k_mutex_unlock(&g_ping_lock);
    if (!more) break;
    print_ping("log", r);
    ++sent;
    k_msleep(5);  // as `gps log`
  }
  std::printf("ping log end %u rows\n", unsigned(sent));
}

void console_thread(void*, void*, void*) {
  console_getline_init();
  for (;;) {
    char* line = console_getline();
    if (!line) continue;
    char cmd[16] = {0}, keyhex[40] = {0};
    unsigned long id = 0, base = 0;
    unsigned int net = 0;
    if (std::sscanf(line, "%15s", cmd) != 1) continue;
    if (!std::strcmp(cmd, "identify")) {
      std::printf("fc1 collar %s %s %x\n", CONFIG_BOARD, g_pair_ready ? "ready" : "busy", unsigned(g_hal.failed_parts()));
    } else if (!std::strcmp(cmd, "loader")) {
      // Blank boards only: back to the USB drive for the next image, as a double-tap on reset does (0x57, Adafruit UF2).
      if (g_running || !g_pair_ready) {
        std::printf("error: loader only before provisioning\n");
        continue;
      }
      g_hal.reboot_to_loader();
    } else if (!std::strcmp(cmd, "status")) {
      status();
    } else if (!std::strcmp(cmd, "ping")) {
      char arg[8] = {0};
      std::sscanf(line, "%*s %7s", arg);
      if (!std::strcmp(arg, "log")) {
        ping_log();
      } else if (g_running || !g_pair_ready) {
        std::printf("error: ping only before provisioning\n");
      } else if (!std::strcmp(arg, "wait")) {
        if (g_ping) {
          std::printf("error: ping off first\n");
          continue;
        }
        save_ping_wait(true);
        g_ping_wait = g_ping = true;
        k_sem_give(&g_ping_start);
        std::printf("ping wait: silent until the other board is heard\n");
      } else if (!std::strcmp(arg, "on")) {
        if (!g_ping) {
          g_ping_wait = false;
          g_ping = true;
          k_sem_give(&g_ping_start);
        }
        std::printf("ping on: transmitting\n");
      } else if (!std::strcmp(arg, "off")) {
        g_ping = false;
        save_ping_wait(false);
        std::printf("ping off\n");
      } else {
        std::printf("error: ping on|wait|off|log\n");
      }
    } else if (!std::strcmp(cmd, "gps")) {
      // Power bench (collar-energy README): the GPS receiver on or off by hand, to read its current with a meter in the
      // battery lead. Only before provisioning, so it never fights the collar's own schedule.
      char arg[8] = {0};
      if (g_running) {
        std::printf("error: gps on/off only before provisioning\n");
      } else if (std::sscanf(line, "%*s %7s", arg) != 1) {
        const auto w = g_hal.fix_window();
        if (!w.enabled) std::printf("gps off\n");
        else if (w.acquired) std::printf("gps first fix %u ms after on, %u sats, hdop %u.%03u\n",
            unsigned(w.first - w.start), unsigned(w.sats), unsigned(w.hdop / 1000), unsigned(w.hdop % 1000));
        else std::printf("gps on %u s, no fix yet\n", unsigned((g_hal.now_ms() - w.start) / 1000));
      } else if (!std::strcmp(arg, "wire")) {
        std::printf("gps wire: %u level changes in 1.5 s (0 = the module is silent)\n", unsigned(g_hal.gnss_wire_edges(1500)));
      } else if (!std::strcmp(arg, "log")) {
        // time since `gps on`, fix, latitude and longitude x 1e7, satellites, HDOP x 100
        fc::TrackLog::Row r;
        size_t i = 0;
        for (; g_hal.track_row(i, r); ++i) {
          std::printf("%u,%u,%d,%d,%u,%u\n", unsigned(r.t_ms), unsigned(r.valid), int(r.lat_e7), int(r.lon_e7),
                      unsigned(r.sats), unsigned(r.hdop_centi));
          k_msleep(5);  // the USB buffer drops what doesn't fit: let it empty
        }
        std::printf("gps log end %u rows\n", unsigned(i));
      } else if (g_ping) {
        std::printf("error: ping is using the gps\n");
      } else if (std::sscanf(line, "%*s %7s", arg) != 1 || (std::strcmp(arg, "on") && std::strcmp(arg, "off"))) {
        std::printf("error: gps [on|off|log|wire]\n");
      } else {
        g_hal.gnss_power(arg[1] == 'n');
        g_hal.track_begin(arg[1] == 'n');
        std::printf("gps %s\n", arg);
      }
    } else if (!std::strcmp(cmd, "provision")) {
      // Only a blank collar waiting at boot takes an identity: never one starting up or already running, so a stray
      // line on the console can't re-pair a collar on a cow (Codex #181 F1).
      if (!g_pair_ready) {
        std::printf("error: not waiting to be paired (already provisioned or still starting)\n");
        continue;
      }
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
      StoredIdentity check{};
      if (!g_hal.nv_save(kNvIdentity, reinterpret_cast<const uint8_t*>(&s), sizeof(s)) ||
          !g_hal.nv_load(kNvIdentity, reinterpret_cast<uint8_t*>(&check), sizeof(check)) ||
          std::memcmp(&s, &check, sizeof(s)) != 0) {
        std::printf("error: identity readback failed\n");
        continue;
      }
      g_pair_ready = false;  // a repeated line before the restart is refused, not written again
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
      std::printf("error: unknown command (status, provision, gps; pulse board: vcap, charge, pulse, ilock, hold, run, fire, stop)\n");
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
    g_pair_ready = true;
    uint8_t wait = 0;
    if (g_hal.nv_load(kNvPingWait, &wait, 1) && wait == 1) {
      g_ping_wait = g_ping = true;
      k_sem_give(&g_ping_start);
    }
    for (;;) {  // provisioning restarts the collar, so this never ends
      k_sem_take(&g_ping_start, K_FOREVER);
      ping_loop();
    }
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
