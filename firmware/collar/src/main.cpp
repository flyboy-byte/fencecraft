// Fencecraft collar on the Seeed Wio Tracker L1 (Zephyr). The same collar core as the simulator and host tests
// (firmware/common); this file only wires it to the board and gives it an identity.
//
// Identity: written once over the USB console and kept in flash:
//   provision <collar id> <net, hex> <base id> <collar key, 32 hex>
// The key is the collar's own (K_collar, derived by the ranch at provisioning); the ranch key never goes on a collar.
// Until it is provisioned the collar stays off the air. `status` prints what it is doing.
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
    if (!std::strcmp(cmd, "status")) {
      status();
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
    } else {
      std::printf("error: unknown command (status, provision)\n");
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
  id.cap_nf = 15000;
  id.vmax_mv = 312000;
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
