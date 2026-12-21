// Fencecraft standalone base, the host chip of a two-chip base. It runs the base agent (firmware/base_agent): the
// outbox in the flash partition fc_store_partition, the base radio board (firmware/base_l1 built with
// FC_AGENT_UART=y) on the UART chosen as fencecraft,radio-link, the engine over HTTP through whatever network Zephyr
// has here (a cellular modem's PPP link, Wi-Fi, Ethernet). The clock comes from the engine's replies.
//
// Provision once on the console (kept in settings):  fc provision http://HOST:PORT TOKEN
// With CONFIG_FC_RADIO_TCP (native_sim):            fc radio HOST:PORT
// With a cellular modem, the SIM's network name:    fc apn NAME
// fc status prints the state.
#include <zephyr/device.h>
#if defined(CONFIG_MODEM_CELLULAR)
#include <zephyr/drivers/cellular.h>
#endif
#include <zephyr/drivers/flash.h>
#include <zephyr/drivers/uart.h>
#include <zephyr/kernel.h>
#if defined(CONFIG_NET_L2_PPP)
#include <zephyr/net/net_if.h>  // not on native_sim: it clashes with the host's network headers
#endif
#include <zephyr/random/random.h>
#include <zephyr/settings/settings.h>
#include <zephyr/shell/shell.h>
#include <zephyr/storage/flash_map.h>
#include <zephyr/sys/atomic.h>
#include <zephyr/sys/printk.h>
#include <zephyr/sys/reboot.h>
#include <zephyr/sys/ring_buffer.h>
#include <zephyr/task_wdt/task_wdt.h>

#include <cstdio>
#include <cstring>

#include "base/agent.hpp"
#include "base/engine.hpp"
#include "base/store.hpp"
#include "http_socket.hpp"

namespace {

// ---------------------------------------------------------------- provisioning

char g_url[128], g_token[128], g_radio[64], g_apn[64];
K_SEM_DEFINE(g_provisioned, 0, 1);

int fc_set(const char* key, size_t len, settings_read_cb read_cb, void* cb_arg) {
  char* dst = !std::strcmp(key, "url") ? g_url : !std::strcmp(key, "token") ? g_token
              : !std::strcmp(key, "radio") ? g_radio : !std::strcmp(key, "apn") ? g_apn : nullptr;
  if (!dst) return -ENOENT;
  if (len >= 64 && (dst == g_radio || dst == g_apn)) return -EINVAL;
  if (len >= 128) return -EINVAL;
  const ssize_t n = read_cb(cb_arg, dst, len);
  if (n < 0) return int(n);
  dst[n] = 0;
  return 0;
}
SETTINGS_STATIC_HANDLER_DEFINE(fc, "fc", NULL, fc_set, NULL, NULL);

bool radio_ready() { return !IS_ENABLED(CONFIG_FC_RADIO_TCP) || std::strchr(g_radio, ':'); }

int cmd_provision(const struct shell* sh, size_t, char** argv) {
  opb::HttpTarget t;
  if (!opb::parse_http_url(argv[1], argv[2], t)) {
    shell_error(sh, "usage: fc provision http://HOST:PORT[/prefix] TOKEN");
    return -EINVAL;
  }
  if (settings_save_one("fc/url", argv[1], std::strlen(argv[1])) ||
      settings_save_one("fc/token", argv[2], std::strlen(argv[2]))) {
    shell_error(sh, "couldn't save");
    return -EIO;
  }
  std::snprintf(g_url, sizeof g_url, "%s", argv[1]);
  std::snprintf(g_token, sizeof g_token, "%s", argv[2]);
  shell_print(sh, "ok: engine %s", g_url);
  if (radio_ready()) k_sem_give(&g_provisioned);
  return 0;
}

int cmd_radio(const struct shell* sh, size_t, char** argv) {
  if (!IS_ENABLED(CONFIG_FC_RADIO_TCP) || !std::strchr(argv[1], ':') || std::strlen(argv[1]) >= sizeof g_radio) {
    shell_error(sh, "usage: fc radio HOST:PORT (only with CONFIG_FC_RADIO_TCP)");
    return -EINVAL;
  }
  if (settings_save_one("fc/radio", argv[1], std::strlen(argv[1]))) return -EIO;
  std::snprintf(g_radio, sizeof g_radio, "%s", argv[1]);
  shell_print(sh, "ok: radio %s", g_radio);
  if (g_url[0]) k_sem_give(&g_provisioned);
  return 0;
}

// Goes into a modem command between quotes, so only what an APN may hold: letters, digits, dot, hyphen, underscore.
int cmd_apn(const struct shell* sh, size_t, char** argv) {
  const size_t n = std::strlen(argv[1]);
  bool ok = n > 0 && n < sizeof g_apn;
  for (size_t i = 0; ok && i < n; ++i) {
    const char c = argv[1][i];
    ok = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '.' || c == '-' || c == '_';
  }
  if (!ok) {
    shell_error(sh, "usage: fc apn NAME (from the SIM's provider)");
    return -EINVAL;
  }
  if (settings_save_one("fc/apn", argv[1], n)) {
    shell_error(sh, "couldn't save");
    return -EIO;
  }
  std::snprintf(g_apn, sizeof g_apn, "%s", argv[1]);
  shell_print(sh, "ok: apn %s, used from the next restart", g_apn);
  return 0;
}

// ---------------------------------------------------------------- the clock: from the engine's Date header

atomic_t g_utc_offset = ATOMIC_INIT(0);  // engine time minus uptime, seconds; 0 = not known yet

uint32_t utc_now() {
  const atomic_val_t off = atomic_get(&g_utc_offset);
  return off ? uint32_t(off + k_uptime_seconds()) : 0;
}

// ---------------------------------------------------------------- the outbox in a flash partition

class AreaFlash : public opb::Flash {
 public:
  bool open(uint8_t id) {
    if (flash_area_open(id, &fa_)) return false;
    struct flash_pages_info info;
    if (flash_get_page_info_by_offs(flash_area_get_device(fa_), fa_->fa_off, &info)) return false;
    ss_ = uint32_t(info.size);
    n_ = uint32_t(fa_->fa_size / ss_);
    align_ = uint32_t(flash_area_align(fa_));
    return ss_ >= 512 && n_ > 0 && align_ <= 16;
  }
  uint32_t sector_size() const override { return ss_; }
  uint32_t sector_count() const override { return n_; }
  bool read(uint32_t addr, void* out, size_t n) override { return !flash_area_read(fa_, off_t(addr), out, n); }
  bool program(uint32_t addr, const void* data, size_t n) override {
    if (align_ <= 1) return !flash_area_write(fa_, off_t(addr), data, n);
    // A wider write unit (on-chip flash): whole units, 0xFF where nothing changes (on NOR a 1 leaves a bit as it is).
    const auto* p = static_cast<const uint8_t*>(data);
    for (uint32_t at = addr - addr % align_; at < addr + n; at += align_) {
      uint8_t u[16];
      std::memset(u, 0xFF, sizeof u);
      for (uint32_t i = 0; i < align_; ++i)
        if (at + i >= addr && at + i < addr + n) u[i] = p[at + i - addr];
      if (flash_area_write(fa_, off_t(at), u, align_)) return false;
    }
    return true;
  }
  bool erase(uint32_t sector) override { return !flash_area_erase(fa_, off_t(sector) * ss_, ss_); }

 private:
  const struct flash_area* fa_ = nullptr;
  uint32_t ss_ = 0, n_ = 0, align_ = 1;
};

// ---------------------------------------------------------------- the radio link

K_SEM_DEFINE(g_wake, 0, 1);  // radio bytes arrived

#if DT_HAS_CHOSEN(fencecraft_radio_link)
const struct device* const kRadioUart = DEVICE_DT_GET(DT_CHOSEN(fencecraft_radio_link));
uint8_t g_rx_mem[4096];
struct ring_buf g_rx;

void radio_isr(const struct device* dev, void*) {
  uart_irq_update(dev);
  if (!uart_irq_rx_ready(dev)) return;
  uint8_t b[64];
  int n;
  while ((n = uart_fifo_read(dev, b, sizeof b)) > 0) ring_buf_put(&g_rx, b, uint32_t(n));  // full: the CRC catches it
  k_sem_give(&g_wake);
}
#endif

// A UART (always there: a radio that restarts says so with its first status) or, on native_sim, TCP to the
// simulator (reconnects like a USB cable plugged back in).
class RadioPort : public opb::RadioLink {
 public:
  bool tcp() const { return IS_ENABLED(CONFIG_FC_RADIO_TCP); }
  bool start() {
#if DT_HAS_CHOSEN(fencecraft_radio_link)
    if (!tcp()) {
      if (!device_is_ready(kRadioUart)) return false;
      ring_buf_init(&g_rx, sizeof g_rx_mem, g_rx_mem);
      uart_irq_callback_user_data_set(kRadioUart, radio_isr, nullptr);
      uart_irq_rx_enable(kRadioUart);
      up_ = true;
    }
#endif
    return tcp() || up_;
  }
  // true when a (re)connection just happened: the agent hands the radio its counters.
  bool connect(int64_t now) {
    if (!tcp() || fd_ >= 0 || now < retry_at_) return false;
    char host[64];
    std::snprintf(host, sizeof host, "%s", g_radio);
    char* colon = std::strrchr(host, ':');
    if (!colon) return false;
    *colon = 0;
    fd_ = opb::connect_tcp(host, colon + 1, 2);
    if (fd_ < 0) {
      retry_at_ = now + 2000;
      return false;
    }
    up_ = true;
    return true;
  }
  size_t read(uint8_t* buf, size_t max, int wait_ms) {
#if DT_HAS_CHOSEN(fencecraft_radio_link)
    if (!tcp()) {
      if (!ring_buf_size_get(&g_rx)) k_sem_take(&g_wake, K_MSEC(wait_ms));
      return ring_buf_get(&g_rx, buf, uint32_t(max));
    }
#endif
    if (fd_ < 0) {
      k_msleep(wait_ms > 0 ? wait_ms : 1);
      return 0;
    }
    // Not poll(): on native_sim it returns without letting simulated time (and so the other threads) move on.
    const ssize_t k = recv(fd_, buf, max, MSG_DONTWAIT);
    if (k > 0) return size_t(k);
    if (k == 0 || (errno != EAGAIN && errno != EWOULDBLOCK)) {
      drop();
      return 0;
    }
    k_msleep(wait_ms);
    return 0;
  }
  void write(const uint8_t* b, size_t n) override {
#if DT_HAS_CHOSEN(fencecraft_radio_link)
    if (!tcp()) {
      for (size_t i = 0; i < n; ++i) uart_poll_out(kRadioUart, b[i]);
      return;
    }
#endif
    if (fd_ >= 0 && !opb::send_all(fd_, reinterpret_cast<const char*>(b), n)) drop();
  }
  bool up() const { return up_; }
  bool dropped() {
    const bool d = lost_;
    lost_ = false;
    return d;
  }

 private:
  void drop() {
    close(fd_);
    fd_ = -1;
    up_ = false;
    lost_ = true;
  }
  int fd_ = -1;
  int64_t retry_at_ = 0;
  bool up_ = false, lost_ = false;
};

// ---------------------------------------------------------------- the engine link: one request at a time, on its own
// thread, so the radio is served while a modem takes seconds

K_THREAD_STACK_DEFINE(g_http_stack, 12288);

class ZephyrHttp : public opb::Transport {
 public:
  explicit ZephyrHttp(const opb::HttpTarget& t) : t_(t) {
    k_sem_init(&go_, 0, 1);
    k_thread_create(&th_, g_http_stack, K_THREAD_STACK_SIZEOF(g_http_stack), entry, this, nullptr, nullptr,
                    K_PRIO_PREEMPT(8), 0, K_NO_WAIT);
    k_thread_name_set(&th_, "fc_http");
  }
  bool start(const char* method, const char* path, const char* inm, const char* body, size_t n, char* resp,
             size_t max) override {
    if (atomic_get(&state_) == BUSY) return false;
    std::snprintf(method_, sizeof method_, "%s", method);
    std::snprintf(path_, sizeof path_, "%s", path);
    std::snprintf(inm_, sizeof inm_, "%s", inm ? inm : "");
    body_ = body;
    n_ = n;
    resp_ = resp;
    max_ = max;
    busy_since_ = k_uptime_get();
    atomic_set(&state_, BUSY);
    k_sem_give(&go_);
    return true;
  }
  Poll poll(Response& out) override {
    const atomic_val_t s = atomic_get(&state_);
    if (s == BUSY) return BUSY;
    out = result_;
    return Poll(s);
  }
  // Each socket step times out on its own (20 s), so a request this old is a hung modem or network stack.
  bool stuck(int64_t now) {
    return atomic_get(&state_) == BUSY && now - busy_since_ > CONFIG_FC_HTTP_STUCK_S * 1000LL;
  }

 private:
  static void entry(void* self, void*, void*) {
    auto* h = static_cast<ZephyrHttp*>(self);
    for (;;) {
      k_sem_take(&h->go_, K_FOREVER);
      Response r;
      uint32_t date = 0;
      const bool ok = opb::http_request(h->t_, h->method_, h->path_, h->inm_[0] ? h->inm_ : nullptr, h->body_, h->n_,
                                        h->resp_, h->max_, r, &date, 20);
      if (date) atomic_set(&g_utc_offset, atomic_val_t(date) - atomic_val_t(k_uptime_seconds()));
      h->result_ = r;
      atomic_set(&h->state_, ok ? DONE : FAILED);
    }
  }
  opb::HttpTarget t_;
  struct k_thread th_;
  struct k_sem go_;
  atomic_t state_ = ATOMIC_INIT(DONE);
  int64_t busy_since_ = 0;  // main thread only
  char method_[8] = {0}, path_[64] = {0}, inm_[80] = {0};
  const char* body_ = nullptr;
  size_t n_ = 0, max_ = 0;
  char* resp_ = nullptr;
  Response result_;
};

// ---------------------------------------------------------------- restart on a hang
// The main loop feeds it, and stops feeding when an engine request is stuck. The outbox is in flash, so a restart loses
// nothing. Where the board has a watchdog chip (alias watchdog0) that one also covers a frozen kernel.

int g_wdt = -1;
atomic_t g_hang = ATOMIC_INIT(0);  // fc hang (native_sim, the test): stop the main loop

void hung(int, void*) {
  printk("fencecraft base: hung, restarting\n");
  sys_reboot(SYS_REBOOT_COLD);
}

void watchdog_start() {
#if DT_NODE_HAS_STATUS(DT_ALIAS(watchdog0), okay)
  const struct device* hw = DEVICE_DT_GET(DT_ALIAS(watchdog0));
  if (!device_is_ready(hw)) hw = nullptr;
#else
  const struct device* hw = nullptr;
#endif
  if (task_wdt_init(hw) == 0) g_wdt = task_wdt_add(CONFIG_FC_WATCHDOG_S * 1000, hung, nullptr);
  if (g_wdt < 0) printk("fencecraft base: NO WATCHDOG\n");
}

[[maybe_unused]] int cmd_hang(const struct shell*, size_t, char**) {
  atomic_set(&g_hang, 1);
  return 0;
}

opb::Store g_store;
opb::Store* g_store_ptr = nullptr;
opb::EngineSync* g_sync = nullptr;

int cmd_status(const struct shell* sh, size_t, char**) {
  shell_print(sh, "engine %s, radio %s, clock %s", g_url[0] ? g_url : "(not set)",
              IS_ENABLED(CONFIG_FC_RADIO_TCP) ? (g_radio[0] ? g_radio : "(not set)") : "uart",
              utc_now() ? "from the engine" : "not yet");
  if (g_apn[0]) shell_print(sh, "apn %s", g_apn);
  if (!g_store_ptr || !g_sync) return 0;
  const auto& st = g_sync->stats();
  const opb::Store::Usage u = g_store_ptr->usage();
  shell_print(sh, "backlog %u, dropped %u, uploads %u (%u failed), polls %u (%u failed), downlink items %d, "
              "flash: events %u/%u reports %u/%u sectors",
              g_store_ptr->backlog(), g_store_ptr->dropped(), st.uploads, st.upload_failures, st.polls,
              st.poll_failures, g_store_ptr->item_count(), u.keep_used, u.keep_total, u.routine_used,
              u.routine_total);
  return 0;
}

SHELL_STATIC_SUBCMD_SET_CREATE(fc_cmds,
                               SHELL_CMD_ARG(provision, NULL, "http://HOST:PORT TOKEN", cmd_provision, 3, 0),
                               SHELL_CMD_ARG(apn, NULL, "NAME: the SIM's network name", cmd_apn, 2, 0),
                               SHELL_CMD_ARG(radio, NULL, "HOST:PORT (radio over TCP)", cmd_radio, 2, 0),
                               SHELL_COND_CMD(CONFIG_FC_RADIO_TCP, hang, NULL, "stop the main loop (watchdog test)", cmd_hang),
                               SHELL_CMD(status, NULL, "state of the base", cmd_status), SHELL_SUBCMD_SET_END);
SHELL_CMD_REGISTER(fc, &fc_cmds, "Fencecraft base", NULL);

}  // namespace

int main() {
  if (settings_subsys_init() || settings_load()) printk("fencecraft base: settings unreadable\n");
  opb::HttpTarget target;
  while (!opb::parse_http_url(g_url, g_token, target) || !radio_ready()) {
    printk("fencecraft base: not provisioned. fc provision http://HOST:PORT TOKEN%s\n",
           IS_ENABLED(CONFIG_FC_RADIO_TCP) ? ", fc radio HOST:PORT" : "");
    k_sem_take(&g_provisioned, K_SECONDS(30));
  }

  static AreaFlash flash;
  if (!flash.open(PARTITION_ID(fc_store_partition))) {
    printk("fencecraft base: no usable fc_store_partition\n");
    return 0;
  }
  opb::StoreLayout layout;
  const uint32_t n = flash.sector_count();
  layout.ckpt_sectors = (opb::Store::checkpoint_bytes() + flash.sector_size() - 1) / flash.sector_size();
  layout.keep_sectors = n / 8 < 512 ? n / 8 : 512;
  layout.routine_sectors = n - 2 * layout.ckpt_sectors - layout.keep_sectors;
  if (layout.routine_sectors > 512) layout.routine_sectors = 512;
  uint8_t new_id[16];
  sys_rand_get(new_id, sizeof new_id);
  if (!g_store.open(flash, layout, new_id)) {
    printk("fencecraft base: the store won't open (%u sectors of %u B)\n", n, flash.sector_size());
    return 0;
  }
#if defined(CONFIG_NET_L2_PPP)
#if defined(CONFIG_MODEM_CELLULAR)
  // The driver takes an APN only before it dials. None saved: the build's own (CONFIG_MODEM_CELLULAR_APN).
  if (g_apn[0]) {
    const int err = cellular_set_apn(DEVICE_DT_GET(DT_ALIAS(modem)), g_apn);
    if (err && err != -EALREADY) printk("fencecraft base: the modem refused apn %s (%d)\n", g_apn, err);
  }
#endif
  // A cellular modem: bring its PPP link up; requests fail and back off until it is connected.
  if (struct net_if* ppp = net_if_get_first_by_type(&NET_L2_GET_NAME(PPP))) net_if_up(ppp);
#endif
  static RadioPort radio;
  if (!radio.start()) {
    printk("fencecraft base: radio UART not ready\n");
    return 0;
  }
  static opb::Agent agent(g_store, radio);
  static ZephyrHttp http(target);
  static char out[CONFIG_FC_HTTP_OUT_KB * 1024], in[CONFIG_FC_HTTP_IN_KB * 1024];
  static opb::EngineSync sync(g_store, agent, http, out, sizeof out, in, sizeof in);
  g_store_ptr = &g_store;
  g_sync = &sync;
  const uint8_t* id = g_store.store_id();
  printk("fencecraft base: store %02x%02x%02x%02x..., backlog %u, next seq %u, %d downlink items, engine %s\n", id[0],
         id[1], id[2], id[3], g_store.backlog(), g_store.next_seq(), g_store.item_count(), g_url);
  if (radio.up()) {  // a UART: the radio may have been running for hours; give it its counters now
    agent.radio_connected(utc_now());
    sync.set_radio_connected(true);
  }

  int64_t last_status = k_uptime_get();
  watchdog_start();
  for (;;) {
    while (atomic_get(&g_hang)) k_msleep(100);
    const int64_t now = k_uptime_get();
    if (g_wdt >= 0 && !http.stuck(now)) task_wdt_feed(g_wdt);
    if (radio.connect(now)) {
      printk("fencecraft base: radio connected\n");
      agent.radio_connected(utc_now());
      sync.set_radio_connected(true);
      sync.kick(uint64_t(now));
    }
    const uint64_t next = sync.step(uint64_t(now));
    agent.poll(uint64_t(now), utc_now());
    // At least 1 ms: the engine link's thread runs at a lower priority and must get the CPU.
    int wait = next > uint64_t(now) ? int(next - uint64_t(now)) : 1;
    if (wait < 1) wait = 1;
    if (wait > 50) wait = 50;
    uint8_t buf[512];
    if (const size_t k = radio.read(buf, sizeof buf, wait)) agent.radio_bytes(buf, k, utc_now());
    if (radio.dropped()) {
      printk("fencecraft base: radio disconnected\n");
      sync.set_radio_connected(false);
      sync.kick(uint64_t(now));
    }
    if (CONFIG_FC_STATUS_S && now - last_status >= CONFIG_FC_STATUS_S * 1000LL) {
      last_status = now;
      const auto& st = sync.stats();
      printk("fencecraft base: backlog %u, dropped %u, uploads %u (%u failed), polls %u (%u failed), clock %s\n",
             g_store.backlog(), g_store.dropped(), st.uploads, st.upload_failures, st.polls, st.poll_failures,
             utc_now() ? "set" : "unknown");
      printk("fencecraft base: HTTP bytes tx %llu rx %llu since boot\n",
             static_cast<unsigned long long>(st.http_tx_bytes), static_cast<unsigned long long>(st.http_rx_bytes));
    }
  }
  return 0;
}
