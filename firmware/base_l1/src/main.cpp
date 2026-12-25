// Fencecraft base radio on a Seeed Wio Tracker L1 (Zephyr): the cheapest ranch base, a ~$29 board on USB to a Pi or
// any computer running the base agent (`op-base-agent --radio /dev/ttyACM0`). The logic is op::BaseRadio, the same
// code the simulator and the gateway base run (firmware/common/src/base_radio.cpp); this file only moves bytes:
// radio frames to and from it, and its USB stream (COBS + CRC16) to and from the agent.
//
// Identity, once, as one text line on the USB port before the board is provisioned (it then restarts and the port is
// binary from then on):
//   provision <net, hex> <base id> <ranch key, 32 hex>
// The ranch key lives here and on the ranch's server, never on a collar.
//
// Built (tools/build_collar.sh base), never run on a board: no board in hand.
#include <cstdlib>
#include <cstdio>
#include <cstring>

#include <zephyr/drivers/uart.h>
#include <zephyr/drivers/watchdog.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/reboot.h>
#include <zephyr/sys/ring_buffer.h>

#include "board_hal.hpp"
#include "op/base_radio.hpp"

namespace {

constexpr uint8_t kNvBaseIdentity = 0x21;
constexpr uint32_t kBaseMagic = 0x46434241;  // "FCBA"
constexpr uint32_t kWatchdogMs = 60000;
constexpr uint32_t kLoopMs = 5;  // the USB port has no wake signal into sleep_until: poll it this often

struct StoredBase {
  uint32_t magic;
  uint16_t net;
  uint32_t base_id;
  uint8_t ranch_key[16];
};

// The agent link: USB by default; a hardware UART on a two-chip base (boards/agent_uart.overlay).
#if DT_HAS_CHOSEN(fencecraft_agent_link)
const struct device* const kUsb = DEVICE_DT_GET(DT_CHOSEN(fencecraft_agent_link));
#else
const struct device* const kUsb = DEVICE_DT_GET(DT_CHOSEN(zephyr_console));
#endif
const struct device* const kWdt = DEVICE_DT_GET(DT_ALIAS(watchdog0));
int g_wdt = -1;

uint8_t g_rx_mem[2048];
struct ring_buf g_rx;

void usb_isr(const struct device* dev, void*) {
  uart_irq_update(dev);
  if (!uart_irq_rx_ready(dev)) return;  // only receive is enabled; TX goes by uart_poll_out
  uint8_t b[64];
  int n;
  while ((n = uart_fifo_read(dev, b, sizeof(b))) > 0)
    ring_buf_put(&g_rx, b, uint32_t(n));  // full: dropped; the deframer's CRC catches the gap
}

void usb_write(const uint8_t* p, size_t n) {
  for (size_t i = 0; i < n; ++i) uart_poll_out(kUsb, p[i]);
}

fc::BoardHal g_hal;
op::BaseRadio g_base;

bool hex_bytes(const char* s, uint8_t* out, size_t n) {
  if (std::strlen(s) != n * 2) return false;
  for (size_t i = 0; i < n; ++i) {
    char b[3] = {s[2 * i], s[2 * i + 1], 0};
    char* end = nullptr;
    out[i] = uint8_t(std::strtoul(b, &end, 16));
    if (*end) return false;
  }
  return true;
}

// Unprovisioned: read text lines until a good `provision`, store it, restart.
[[noreturn]] void provision_loop() {
  char line[96];
  size_t n = 0;
  const char* hello = "fencecraft base: not provisioned. provision <net hex> <base id> <ranch key 32 hex>\r\n";
  usb_write(reinterpret_cast<const uint8_t*>(hello), std::strlen(hello));
  for (;;) {
    uint8_t c;
    if (!ring_buf_get(&g_rx, &c, 1)) {
      k_msleep(20);
      continue;
    }
    if (c != '\n' && c != '\r') {
      if (n < sizeof(line) - 1) line[n++] = char(c);
      continue;
    }
    line[n] = 0;
    n = 0;
    StoredBase s{};
    char keyhex[40] = {0};
    unsigned int net = 0;
    unsigned long base = 0;
    if (!std::strcmp(line, "identify")) {
      char reply[96];
      std::snprintf(reply, sizeof(reply), "fc1 base %s ready %x\r\n", CONFIG_BOARD, unsigned(g_hal.failed_parts()));
      usb_write(reinterpret_cast<const uint8_t*>(reply), std::strlen(reply));
      continue;
    }
    if (!std::strcmp(line, "loader")) g_hal.reboot_to_loader();  // back to the USB drive for the next image (Adafruit UF2)
    if (std::strncmp(line, "provision ", 10) != 0) continue;
    // No sscanf with %lu on minimal libc: split by hand.
    char* p = line + 10;
    net = unsigned(std::strtoul(p, &p, 16));
    base = std::strtoul(p, &p, 10);
    while (*p == ' ') ++p;
    std::strncpy(keyhex, p, sizeof(keyhex) - 1);
    if (!net || net > 0xFFFF || !base || !hex_bytes(keyhex, s.ranch_key, sizeof(s.ranch_key))) {
      const char* e = "error: provision <net hex> <base id> <ranch key 32 hex>\r\n";
      usb_write(reinterpret_cast<const uint8_t*>(e), std::strlen(e));
      continue;
    }
    s.magic = kBaseMagic;
    s.net = uint16_t(net);
    s.base_id = uint32_t(base);
    StoredBase check{};
    if (!g_hal.nv_save(kNvBaseIdentity, reinterpret_cast<const uint8_t*>(&s), sizeof(s)) ||
        !g_hal.nv_load(kNvBaseIdentity, reinterpret_cast<uint8_t*>(&check), sizeof(check)) ||
        std::memcmp(&s, &check, sizeof(s)) != 0) {
      const char* error = "error: identity readback failed\r\n";
      usb_write(reinterpret_cast<const uint8_t*>(error), std::strlen(error));
      continue;
    }
    const char* ok = "ok: restarting as a base radio (binary from now on)\r\n";
    usb_write(reinterpret_cast<const uint8_t*>(ok), std::strlen(ok));
    k_msleep(200);
    sys_reboot(SYS_REBOOT_COLD);
  }
}

void watchdog_start() {
  if (!device_is_ready(kWdt)) return;
  struct wdt_timeout_cfg cfg {};
  cfg.window.max = kWatchdogMs;
  cfg.flags = WDT_FLAG_RESET_SOC;
  g_wdt = wdt_install_timeout(kWdt, &cfg);
  if (g_wdt < 0 || wdt_setup(kWdt, WDT_OPT_PAUSE_HALTED_BY_DBG)) g_wdt = -1;
}

}  // namespace

int main() {
  g_hal.init();           // a part that failed is in failed_parts(); only the radio matters here
  g_hal.gnss_power(false);  // a base has no use for its GPS
  ring_buf_init(&g_rx, sizeof(g_rx_mem), g_rx_mem);
  uart_irq_callback_user_data_set(kUsb, usb_isr, nullptr);
  uart_irq_rx_enable(kUsb);

  StoredBase s{};
  if (!g_hal.nv_load(kNvBaseIdentity, reinterpret_cast<uint8_t*>(&s), sizeof(s)) || s.magic != kBaseMagic)
    provision_loop();

  g_base.init(s.net, s.base_id, s.ranch_key);
  g_base.emit_status();  // the agent learns the radio is here and restores counters (USB_RESTORE)
  g_hal.listen_always();
  watchdog_start();

  static uint8_t in[256], out[1024], frame[op::kMaxFrame];
  for (;;) {
    if (g_wdt >= 0) wdt_feed(kWdt, g_wdt);
    uint64_t now = g_hal.now_ms();
    // Agent -> radio: downlinks, clears, time, "event stored", counter restores.
    if (uint32_t n = ring_buf_get(&g_rx, in, sizeof(in))) g_base.usb_feed(in, n);
    // Air -> radio.
    op::RxMeta m;
    while (int n = g_hal.recv(frame, sizeof(frame), m)) g_base.on_rx(frame, size_t(n), m, now);
    // Radio -> air, inside the collar's window.
    size_t len = 0;
    if (!g_hal.busy() && g_base.poll_tx(now, frame, len) && len) {
      g_hal.send(frame, len);
      g_hal.listen_always();  // back to receiving as soon as the frame has left
    }
    // Radio -> agent.
    while (size_t n = g_base.usb_take(out, sizeof(out))) usb_write(out, n);
    g_hal.service();
    uint64_t next = g_base.next_tx_at();
    uint64_t until = g_hal.now_ms() + kLoopMs;
    if (next && next < until) until = next;
    g_hal.sleep_until(until);
  }
  return 0;
}
