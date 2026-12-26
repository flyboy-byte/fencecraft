#include "board_hal.hpp"

#include <cstring>

#include <zephyr/drivers/adc.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/drivers/gnss.h>
#include <soc.h>
#include <zephyr/drivers/sensor.h>
#include <zephyr/drivers/flash.h>
#include <zephyr/logging/log.h>
#include <zephyr/pm/device.h>
#include <zephyr/random/random.h>
#include <zephyr/storage/flash_map.h>

LOG_MODULE_REGISTER(board_hal, LOG_LEVEL_INF);

namespace fc {
namespace {

const struct device* const kLora = DEVICE_DT_GET(DT_ALIAS(lora0));
const struct device* const kGnss = DEVICE_DT_GET(DT_ALIAS(gnss));
const struct device* const kVbatt = DEVICE_DT_GET(DT_NODELABEL(vbatt));
const struct device* const kTemp = DEVICE_DT_GET(DT_NODELABEL(temp));
const struct pwm_dt_spec kBuzzer = PWM_DT_SPEC_GET(DT_ALIAS(buzzer0));
const struct gpio_dt_spec kGnssEnable = GPIO_DT_SPEC_GET(DT_PATH(zephyr_user), gnss_enable_gpios);
// A rail the GNSS switch hangs off, if the board has one (the T096's Vext): switched with it.
const struct gpio_dt_spec kGnssRail = GPIO_DT_SPEC_GET_OR(DT_PATH(zephyr_user), gnss_rail_gpios, {});
const struct gpio_dt_spec kGnssReset = GPIO_DT_SPEC_GET_OR(DT_PATH(zephyr_user), gnss_reset_gpios, {});
// A board without a charger status line (the base on a Heltec T096) reads as not charging.
const struct gpio_dt_spec kCharging = GPIO_DT_SPEC_GET_OR(DT_PATH(zephyr_user), charging_gpios, {});

#if CONFIG_FC_PULSE_BOARD
// Pulse board v1 (hardware/stimulus): pads in boards/wio_tracker_l1.overlay, INFERRED until checked on a Wio.
const struct pwm_dt_spec kArm = PWM_DT_SPEC_GET(DT_NODELABEL(arm_pwm));
const struct gpio_dt_spec kFire = GPIO_DT_SPEC_GET(DT_PATH(zephyr_user), fire_gpios);
const struct adc_dt_spec kVcap = ADC_DT_SPEC_GET_BY_NAME(DT_PATH(zephyr_user), vcap);
const struct adc_dt_spec kHit = ADC_DT_SPEC_GET_BY_NAME(DT_PATH(zephyr_user), hit);
// ARM follows op::arm_schedule (the charger sim's f_sched), re-set from each V_CAP reading while it runs: ~45 kHz at
// 0 V to ~500 kHz near 300 V. Was a fixed 40 kHz until 2026-12-11, which settles near ~265 V and misses the charge
// deadlines (Codex CP1). 0 % duty is a held low: disarmed.
constexpr uint32_t kVcapRatioX10 = 1338;   // store / VCAP_ADC pin, x10
constexpr uint32_t kVcapUnreadable = 1000000;  // 1000 V: an ADC that can't read latches the sequencer's over-voltage fault

int32_t adc_mv(const struct adc_dt_spec& ch) {
  int16_t raw = 0;
  struct adc_sequence seq = {};
  seq.buffer = &raw;
  seq.buffer_size = sizeof raw;
  if (adc_sequence_init_dt(&ch, &seq) || adc_read_dt(&ch, &seq)) return -1;
  int32_t mv = raw < 0 ? 0 : raw;
  if (adc_raw_to_millivolts_dt(&ch, &mv)) return -1;
  return mv;
}
#endif

BoardHal* g_hal = nullptr;
K_SEM_DEFINE(g_wake, 0, 1);

struct RxFrame {
  uint8_t len;
  int8_t snr;
  int16_t rssi;
  uint8_t data[op::kMaxFrame];
};
K_MSGQ_DEFINE(g_rxq, sizeof(RxFrame), 8, 4);

// The newest GNSS data, written by the driver's callback.
struct k_spinlock g_fix_lock;
struct gnss_data g_fix;
FixWindow g_window;
TrackLog g_track;

void gnss_cb(const struct device*, const struct gnss_data* d) {
  const uint64_t at = k_uptime_get();
  k_spinlock_key_t k = k_spin_lock(&g_fix_lock);
  const bool accepted = g_window.receive(at, d->info.fix_status != GNSS_FIX_STATUS_NO_FIX,
                                         d->info.satellites_cnt, d->info.hdop);
  if (accepted) g_fix = *d;
  if (accepted) g_track.add(at, d->info.fix_status != GNSS_FIX_STATUS_NO_FIX, int32_t(d->nav_data.latitude / 100),
                            int32_t(d->nav_data.longitude / 100), d->info.satellites_cnt, d->info.hdop);
  k_spin_unlock(&g_fix_lock, k);
  if (accepted) k_sem_give(&g_wake);
}
GNSS_DATA_CALLBACK_DEFINE(DEVICE_DT_GET(DT_ALIAS(gnss)), gnss_cb);

void lora_cb(const struct device*, uint8_t* data, uint16_t size, int16_t rssi, int8_t snr, void*) {
  if (g_hal) g_hal->on_rx(data, size, rssi, snr);
}

// Days since 1970-01-01 for a civil date (Howard Hinnant's algorithm).
int64_t days_from_civil(int64_t y, unsigned m, unsigned d) {
  y -= m <= 2;
  const int64_t era = (y >= 0 ? y : y - 399) / 400;
  const unsigned yoe = unsigned(y - era * 400);
  const unsigned doy = (153 * (m + (m > 2 ? -3 : 9)) + 2) / 5 + d - 1;
  const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
  return era * 146097 + int64_t(doe) - 719468;
}

}  // namespace

int BoardHal::init() {
  g_hal = this;
  k_poll_signal_init(&tx_sig_);
  int first = 0;
  auto fail = [&](Part p, int rc, const char* what) {
    failed_ |= p;
    if (!first) first = rc ? rc : -ENODEV;
    LOG_ERR("%s: %d", what, rc);
  };
  if (!device_is_ready(kLora)) fail(P_LORA, -ENODEV, "radio not ready");
  else if (int rc = radio_mode(true)) fail(P_LORA, rc, "radio config");
  if (!device_is_ready(kGnss)) fail(P_GNSS, -ENODEV, "gnss not ready");
  if (!gpio_is_ready_dt(&kGnssEnable) || gpio_pin_configure_dt(&kGnssEnable, GPIO_OUTPUT_INACTIVE) ||
      (kGnssRail.port && (!gpio_is_ready_dt(&kGnssRail) || gpio_pin_configure_dt(&kGnssRail, GPIO_OUTPUT_INACTIVE))))
    fail(P_GNSS_PM, -ENODEV, "gnss power switch");
  if (kGnssReset.port && !(failed_ & P_GNSS_PM)) {
    if (!gpio_is_ready_dt(&kGnssReset) || gpio_pin_configure_dt(&kGnssReset, GPIO_OUTPUT_INACTIVE)) {
      fail(P_GNSS, -ENODEV, "gnss reset pin");
    } else {
      gpio_pin_set_dt(&kGnssEnable, 1);
      gpio_pin_set_dt(&kGnssReset, 1);
      k_msleep(100);
      gpio_pin_set_dt(&kGnssReset, 0);
      k_msleep(10);
    }
  }
  gnss_power(false);  // the core turns it on when it wants a fix
  if (!pwm_is_ready_dt(&kBuzzer)) fail(P_BUZZER, -ENODEV, "buzzer not ready");
  if (!device_is_ready(kVbatt)) fail(P_VBATT, -ENODEV, "battery sense not ready");
  if (kCharging.port && (!gpio_is_ready_dt(&kCharging) || gpio_pin_configure_dt(&kCharging, GPIO_INPUT)))
    fail(P_CHARGER, -ENODEV, "charger status pin");
  if (!device_is_ready(kTemp)) fail(P_TEMP, -ENODEV, "temperature not ready");
#if CONFIG_FC_PULSE_BOARD
  // ARM off and FIRE low before anything else can run.
  if (!pwm_is_ready_dt(&kArm) || pwm_set_dt(&kArm, 25000, 0)) fail(P_PULSE, -ENODEV, "pulse ARM not ready");
  if (!gpio_is_ready_dt(&kFire) || gpio_pin_configure_dt(&kFire, GPIO_OUTPUT_INACTIVE))
    fail(P_PULSE, -ENODEV, "pulse FIRE not ready");
  if (!adc_is_ready_dt(&kVcap) || adc_channel_setup_dt(&kVcap) || adc_channel_setup_dt(&kHit))
    fail(P_PULSE, -ENODEV, "pulse ADC not ready");
#endif

  nvs_.flash_device = PARTITION_DEVICE(storage_partition);
  nvs_.offset = PARTITION_OFFSET(storage_partition);
  struct flash_pages_info page;
  if (!device_is_ready(nvs_.flash_device)) {
    fail(P_NVS, -ENODEV, "flash not ready");
  } else if (int rc = flash_get_page_info_by_offs(nvs_.flash_device, nvs_.offset, &page)) {
    fail(P_NVS, rc, "flash page info");
  } else {
    nvs_.sector_size = uint16_t(page.size);
    nvs_.sector_count = uint16_t(PARTITION_SIZE(storage_partition) / page.size);
    if (int rc = nvs_mount(&nvs_)) fail(P_NVS, rc, "nvs mount");
  }
  return first;
}

uint64_t BoardHal::now_ms() { return uint64_t(k_uptime_get()); }

void BoardHal::sleep_until(uint64_t until_ms) {
  uint64_t now = now_ms();
  if (until_ms <= now) return;
  k_sem_take(&g_wake, K_MSEC(until_ms - now));
}

FixWindow BoardHal::fix_window() const {
  k_spinlock_key_t k = k_spin_lock(&g_fix_lock);
  const auto copy = g_window;
  k_spin_unlock(&g_fix_lock, k);
  return copy;
}

// ---- GNSS ----
namespace {
void gnss_supply(bool on) {
  if (kGnssRail.port) gpio_pin_set_dt(&kGnssRail, on ? 1 : 0);
  gpio_pin_set_dt(&kGnssEnable, on ? 1 : 0);
}
}  // namespace

void BoardHal::gnss_power(bool on) {
  k_spinlock_key_t k = k_spin_lock(&g_fix_lock);
  g_window.power(on, now_ms());
  k_spin_unlock(&g_fix_lock, k);
  if (!(failed_ & P_GNSS_PM)) gnss_supply(on);  // the module's own supply
  if (failed_ & P_GNSS) return;
  int rc = pm_device_action_run(kGnss, on ? PM_DEVICE_ACTION_RESUME : PM_DEVICE_ACTION_SUSPEND);
  if (rc && rc != -EALREADY && !(failed_ & P_GNSS_PM)) {
    // Codex #90 F2: on a failed suspend the rail was already switched off above, and once P_GNSS_PM is set it is never
    // written again, so "left on" really left it off for good (no fixes, collar in SAFE). Switch it on before giving up.
    gnss_supply(true);  // the rail only: the window still follows what the core asked for
    failed_ |= P_GNSS_PM;  // it stays powered: costs battery, never a missed fix
    LOG_WRN("gnss power control: %d (left on)", rc);
  }
}

void BoardHal::reboot_to_loader() {
  NRF_POWER->GPREGRET = 0x57;  // the loader reads this; sys_reboot()'s argument is ignored on Nordic parts
  NVIC_SystemReset();
  for (;;) {
  }
}

uint32_t BoardHal::gnss_wire_edges(uint32_t ms) const {
  // The pin the GPS module's UART receives on, from the peripheral itself, so any board works.
  const uint32_t psel = NRF_UARTE0->PSEL.RXD;
  if (psel & 0x80000000u) return 0;
  NRF_GPIO_Type* const p = (psel & 0x20) ? NRF_P1 : NRF_P0;
  const uint32_t bit = 1u << (psel & 0x1F);
  uint32_t edges = 0, was = p->IN & bit;
  for (const uint64_t end = uint64_t(k_uptime_get()) + ms; uint64_t(k_uptime_get()) < end;) {
    const uint32_t is = p->IN & bit;
    if (is != was) ++edges, was = is;
  }
  return edges;
}

uint32_t BoardHal::device_id() const { return NRF_FICR->DEVICEID[0]; }

void BoardHal::track_begin(bool on) {
  k_spinlock_key_t k = k_spin_lock(&g_fix_lock);
  g_track.begin(on, uint64_t(k_uptime_get()));
  k_spin_unlock(&g_fix_lock, k);
}

bool BoardHal::track_row(size_t i, TrackLog::Row& out) const {
  k_spinlock_key_t k = k_spin_lock(&g_fix_lock);
  const bool ok = g_track.get(i, out);
  k_spin_unlock(&g_fix_lock, k);
  return ok;
}

bool BoardHal::gnss_poll(op::GnssFix& fix) {
  struct gnss_data d;
  uint64_t at;
  k_spinlock_key_t k = k_spin_lock(&g_fix_lock);
  const bool pending = g_window.take(at);
  if (pending) d = g_fix;
  k_spin_unlock(&g_fix_lock, k);
  if (!pending) return false;
  fix = op::GnssFix{};
  fix.valid = d.info.fix_status != GNSS_FIX_STATUS_NO_FIX;
  fix.lat_e7 = int32_t(d.nav_data.latitude / 100);   // nanodegrees -> 1e-7 degrees
  fix.lon_e7 = int32_t(d.nav_data.longitude / 100);
  fix.hdop = float(d.info.hdop) / 1000.0f;
  fix.sats = uint8_t(d.info.satellites_cnt > 255 ? 255 : d.info.satellites_cnt);
  fix.speed_mps = float(d.nav_data.speed) / 1000.0f;
  fix.course_deg = float(d.nav_data.bearing) / 1000.0f;
  if (d.utc.month >= 1 && d.utc.month <= 12 && d.utc.month_day >= 1) {
    int64_t days = days_from_civil(2000 + d.utc.century_year, d.utc.month, d.utc.month_day);
    fix.time_s = uint32_t(days * 86400 + d.utc.hour * 3600 + d.utc.minute * 60 + d.utc.millisecond / 1000);
  }
  fix.at_ms = at;
  return true;
}

// ---- buzzer, battery, charger, temperature ----
void BoardHal::buzzer(uint16_t hz) {
  if (hz == buzz_hz_ || (failed_ & P_BUZZER)) return;
  buzz_hz_ = hz;
  if (hz == 0) {
    pwm_set_pulse_dt(&kBuzzer, 0);
  } else {
    uint32_t period = uint32_t(1000000000ull / hz);
    pwm_set_dt(&kBuzzer, period, period / 2);
  }
}

uint8_t BoardHal::battery_pct() {
  uint64_t now = now_ms();
  if (failed_ & P_VBATT) return op::BATT_UNKNOWN;
  // A good reading counts for 10 minutes; after that a failing sensor says unknown, not its old value (Codex #90 F1).
  if (batt_at_ && now - batt_at_ < 60000) return batt_ok_at_ && now - batt_ok_at_ < 600000 ? batt_pct_ : op::BATT_UNKNOWN;
  batt_at_ = now;
  struct sensor_value v;
  if (sensor_sample_fetch(kVbatt) || sensor_channel_get(kVbatt, SENSOR_CHAN_VOLTAGE, &v))
    return batt_ok_at_ && now - batt_ok_at_ < 600000 ? batt_pct_ : op::BATT_UNKNOWN;
  batt_ok_at_ = now;
  int mv = v.val1 * 1000 + v.val2 / 1000;
  if (mv > 2000) batt_mv_ = uint32_t(mv);  // the ARM wave's on-time follows the cell (op::arm_schedule)
  // Linear between 3.30 V (empty) and 4.15 V (full): a placeholder until the cell is measured (bench T3).
  int pct = (mv - 3300) * 100 / (4150 - 3300);
  batt_pct_ = uint8_t(pct < 0 ? 0 : pct > 100 ? 100 : pct);
  return batt_pct_;
}

bool BoardHal::charging() {
  if (failed_ & P_CHARGER) return false;
  return kCharging.port && gpio_pin_get_dt(&kCharging) == 1;  // active low on the board: 1 here means charging
}

uint16_t BoardHal::solar_mv() { return charging() ? 5000 : 0; }

int8_t BoardHal::temp_c() {
  if (failed_ & P_TEMP) return op::TEMP_UNKNOWN;  // never a made-up 20 °C (Codex #90 F1)
  struct sensor_value v;
  if (sensor_sample_fetch(kTemp) || sensor_channel_get(kTemp, SENSOR_CHAN_DIE_TEMP, &v)) return op::TEMP_UNKNOWN;
  return int8_t(v.val1);
}

// ---- flash ----
bool BoardHal::nv_load(uint8_t key, uint8_t* buf, size_t len) {
  if (failed_ & P_NVS) return false;
  ssize_t rc = nvs_read(&nvs_, key, buf, len);
  return rc >= ssize_t(len);
}

bool BoardHal::nv_save(uint8_t key, const uint8_t* buf, size_t len) {
  if (failed_ & P_NVS) return false;
  ssize_t rc = nvs_write(&nvs_, key, buf, len);  // bytes written, or 0 when flash already holds the same data
  if (rc < 0) LOG_ERR("nvs write %u: %d", key, int(rc));
  return rc >= 0;
}

uint32_t BoardHal::rand32() { return sys_rand32_get(); }

// ---- radio ----
int BoardHal::radio_mode(bool tx) {
  struct lora_modem_config c {};
  c.frequency = CONFIG_FC_LORA_FREQ_HZ;
  // Spreading factor and bandwidth are build settings (Kconfig FC_LORA_SF, FC_LORA_BW_KHZ; default SF9/BW500, the
  // FCC 500 kHz case); CR 4/5, preamble 8, private sync word as in the protocol spec. Collar and base must match.
  static_assert(CONFIG_FC_LORA_BW_KHZ == 125 || CONFIG_FC_LORA_BW_KHZ == 250 || CONFIG_FC_LORA_BW_KHZ == 500,
                "FC_LORA_BW_KHZ must be 125, 250 or 500");
  c.bandwidth = CONFIG_FC_LORA_BW_KHZ == 500 ? BW_500_KHZ : CONFIG_FC_LORA_BW_KHZ == 250 ? BW_250_KHZ : BW_125_KHZ;
  c.datarate = static_cast<enum lora_datarate>(CONFIG_FC_LORA_SF);
  c.coding_rate = CR_4_5;
  c.preamble_len = 8;
  c.tx_power = CONFIG_FC_LORA_TX_DBM;
  c.public_network = false;
  c.tx = tx;
  int rc = lora_config(kLora, &c);
  if (!rc) radio_tx_mode_ = tx;
  return rc;
}

bool BoardHal::send(const uint8_t* frame, size_t len) {
  if (failed_ & P_LORA || len > sizeof(tx_buf_) || busy()) return false;
  rx_stop();
  if (!radio_tx_mode_ && radio_mode(true)) return false;
  std::memcpy(tx_buf_, frame, len);
  k_poll_signal_reset(&tx_sig_);
  if (lora_send_async(kLora, tx_buf_, uint32_t(len), &tx_sig_)) return false;
  tx_busy_ = true;
  tx_end_ = now_ms() + op::lora_airtime_ms(len, CONFIG_FC_LORA_SF, CONFIG_FC_LORA_BW_KHZ * 1000u);  // when the frame leaves the air
  rx_from_ = rx_until_ = tx_end_;                              // until listen_after_tx says otherwise
  return true;
}

bool BoardHal::busy() {
  if (!tx_busy_) return false;
  unsigned int signaled = 0;
  int result = 0;
  k_poll_signal_check(&tx_sig_, &signaled, &result);
  if (signaled) tx_busy_ = false;
  return tx_busy_;
}

void BoardHal::listen_after_tx(uint32_t delay_ms, uint32_t window_ms) {
  rx_from_ = tx_end_ + delay_ms;
  rx_until_ = rx_from_ + window_ms;
}

void BoardHal::extend_rx(uint32_t ms) {
  uint64_t until = now_ms() + ms;
  if (until > rx_until_) rx_until_ = until;
}

bool BoardHal::rx_open() { return now_ms() < rx_until_; }

void BoardHal::rx_start() {
  if (rx_running_ || (failed_ & P_LORA)) return;
  if (radio_tx_mode_ && radio_mode(false)) return;
  if (lora_recv_async(kLora, lora_cb, nullptr) == 0) rx_running_ = true;
}

void BoardHal::rx_stop() {
  if (!rx_running_) return;
  lora_recv_async(kLora, nullptr, nullptr);
  rx_running_ = false;
}

void BoardHal::service() {
  uint64_t now = now_ms();
  bool want = !busy() && now >= rx_from_ && now < rx_until_;
  if (want) rx_start();
  else rx_stop();
}

uint64_t BoardHal::next_edge() const {
  uint64_t now = uint64_t(k_uptime_get());
  if (now < rx_from_) return rx_from_;
  if (now < rx_until_) return rx_until_;
  return UINT64_MAX;
}

void BoardHal::on_rx(const uint8_t* data, uint16_t size, int16_t rssi, int8_t snr) {
  RxFrame f{};
  f.len = uint8_t(size > sizeof(f.data) ? sizeof(f.data) : size);
  f.rssi = rssi;
  f.snr = snr;
  std::memcpy(f.data, data, f.len);
  k_msgq_put(&g_rxq, &f, K_NO_WAIT);  // full: the frame is dropped, as a busy radio would
  k_sem_give(&g_wake);
}

int BoardHal::recv(uint8_t* buf, size_t max, op::RxMeta& meta) {
  RxFrame f;
  if (k_msgq_get(&g_rxq, &f, K_NO_WAIT)) return 0;
  size_t n = f.len < max ? f.len : max;
  std::memcpy(buf, f.data, n);
  meta.rssi_dbm = f.rssi;
  meta.snr_db_x4 = int8_t(f.snr * 4);
  return int(n);
}

// ---- pulse board ----
#if CONFIG_FC_PULSE_BOARD
void BoardHal::arm_wave(uint32_t store_mv) {
  const op::ArmWave w = op::arm_schedule(store_mv, batt_mv_);
  // Re-set only on a change over ~2 %: each pwm_set_dt restarts the period.
  if (w.period_ns * 50 > arm_period_ns_ * 49 && w.period_ns * 50 < arm_period_ns_ * 51) return;
  arm_period_ns_ = w.period_ns;
  pwm_set_dt(&kArm, w.period_ns, w.high_ns);
}

void BoardHal::set_arm(bool on) {
  if (failed_ & P_PULSE) on = false;
  arm_on_ = on;
  if (!on) { arm_period_ns_ = 0; pwm_set_dt(&kArm, 25000, 0); return; }
  arm_wave(last_store_mv_);
}

void BoardHal::fire_edge() {
  if (failed_ & P_PULSE) return;
  // One rising edge; FIRE is AC-coupled on the board, so the 1 ms high (as the bench drive) gives one gate pulse.
  gpio_pin_set_dt(&kFire, 1);
  k_busy_wait(1000);
  gpio_pin_set_dt(&kFire, 0);
}

uint32_t BoardHal::vcap_mv() {
  const int32_t pin = (failed_ & P_PULSE) ? -1 : adc_mv(kVcap);
  if (pin < 0) return kVcapUnreadable;
  last_store_mv_ = uint32_t(pin) * kVcapRatioX10 / 10;
  if (arm_on_) arm_wave(last_store_mv_);
  return last_store_mv_;
}

int32_t BoardHal::hit_mv() {
  return (failed_ & P_PULSE) ? -1 : adc_mv(kHit);
}
#else
void BoardHal::set_arm(bool) {}
void BoardHal::fire_edge() {}
uint32_t BoardHal::vcap_mv() { return 0; }
int32_t BoardHal::hit_mv() { return -1; }
#endif

}  // namespace fc
