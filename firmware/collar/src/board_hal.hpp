// The collar core's HAL on the Seeed Wio Tracker L1 under Zephyr (#51, #101; ROADMAP Phase 2).
// Every pin and part comes from Zephyr's own board file (boards/seeed/wio_tracker_l1): SX1262 radio (lora0), NMEA
// GNSS on uart0 (gnss), PWM buzzer (buzzer0), battery divider (vbatt), die temperature (temp), the GPS supply and
// charger status pins (boards/wio_tracker_l1.overlay),
// NVS on the storage partition.
//
// What this board does not have, and what the HAL does instead (stated, not hidden):
// - no pulse stage: the pulse board is separate hardware (hardware/stimulus). The StimHal here never charges, so the
//   core's sequencer latches a fault on the first try and the collar runs audio-only.
// - no IMU: imu_moved() always says "moved", so the GPS is never left off for want of motion. Movement is judged from
//   the GPS track instead (identity motion_mode 1, #54).
// - no solar voltage sense: solar_mv() reports 5000 while the charger says it is charging, as the simulator does.
#pragma once
#include "fix_window.hpp"
#include "track_log.hpp"
#include <zephyr/device.h>
#include <zephyr/drivers/lora.h>
#include <zephyr/drivers/pwm.h>
#include <zephyr/kvss/nvs.h>
#include <zephyr/kernel.h>

#include "op/hal.hpp"
#include "op/proto.hpp"

namespace fc {

class BoardHal final : public op::CollarHal, public op::RadioHal, public op::StimHal {
 public:
  // Brings up every part; returns 0, or the first error (the collar still runs without a part that failed).
  int init();
  // Things the main loop does between core wakes: open and close the receive window on time.
  void service();
  // The earliest time the HAL needs the main loop again (a receive window edge), or UINT64_MAX.
  uint64_t next_edge() const;
  // Sleep until `until_ms` or until a radio frame or a GPS fix arrives.
  void sleep_until(uint64_t until_ms);
  uint32_t failed_parts() const { return failed_; }
  // Base-radio mode (firmware/base_l1): keep the receiver open whenever not sending. Call again after each send.
  void listen_always() { rx_from_ = 0; rx_until_ = UINT64_MAX; }

  // CollarHal
  uint64_t now_ms() override;
  void gnss_power(bool on) override;
  bool gnss_poll(op::GnssFix& fix) override;
  op::RadioHal& radio() override { return *this; }
  op::StimHal& stim() override { return *this; }
  void buzzer(uint16_t hz) override;
  uint8_t battery_pct() override;
  uint16_t solar_mv() override;
  int8_t temp_c() override;
  bool charging() override;
  bool imu_moved() override { return true; }
  bool nv_load(uint8_t key, uint8_t* buf, size_t len) override;
  bool nv_save(uint8_t key, const uint8_t* buf, size_t len) override;
  uint32_t rand32() override;

  // RadioHal
  bool send(const uint8_t* frame, size_t len) override;
  bool busy() override;
  void listen_after_tx(uint32_t delay_ms, uint32_t window_ms) override;
  void extend_rx(uint32_t ms) override;
  bool rx_open() override;
  int recv(uint8_t* buf, size_t max, op::RxMeta& meta) override;

  // StimHal: pulse board v1 on J1 with CONFIG_FC_PULSE_BOARD (board_hal.cpp); without it ARM and FIRE are never
  // driven, V_CAP reads 0 and the sequencer faults on its first charge, so the collar runs audio-only.
  void set_arm(bool on) override;
  void fire_edge() override;
  // Store mV = 133.8 x the VCAP_ADC pin mV (4 x 2.74 MOhm over 82.5 kOhm, R27 since 2026-12-09). STATE.md P13.
  uint32_t vcap_mv() override;
  int32_t hit_mv() override;

  // Called from driver callbacks (other contexts)
  void on_rx(const uint8_t* data, uint16_t size, int16_t rssi, int8_t snr);
  [[noreturn]] void reboot_to_loader();  // the Adafruit UF2 loader's USB drive, as a double-tap on reset
  uint32_t gnss_wire_edges(uint32_t ms) const;  // level changes on the pin the GPS module talks on: 0 = silent
  uint32_t device_id() const;  // the chip's own serial (low half)
  FixWindow fix_window() const;
  void track_begin(bool on);  // bench walk log, before provisioning only
  bool track_row(size_t i, TrackLog::Row& out) const;

  // Bits of failed_
  enum Part : uint32_t { P_LORA = 1, P_GNSS = 2, P_GNSS_PM = 4, P_BUZZER = 8, P_VBATT = 16, P_CHARGER = 32,
                         P_TEMP = 64, P_NVS = 128, P_PULSE = 256 };

 private:
  int radio_mode(bool tx);
  void rx_start();
  void rx_stop();

  struct nvs_fs nvs_ {};
  uint32_t failed_ = 0;
  bool rx_running_ = false;
  bool radio_tx_mode_ = false;
  uint64_t tx_end_ = 0, rx_from_ = 0, rx_until_ = 0;
  bool tx_busy_ = false;
  struct k_poll_signal tx_sig_ {};
  uint8_t tx_buf_[op::kMaxFrame] = {0};
  uint16_t buzz_hz_ = 0;
  uint8_t batt_pct_ = op::BATT_UNKNOWN;
  uint64_t batt_ok_at_ = 0;  // last good reading
  uint64_t batt_at_ = 0;
  uint32_t batt_mv_ = 3700;       // last cell reading (battery_pct), for the ARM wave
  uint32_t last_store_mv_ = 0;     // last V_CAP reading, store volts
  uint32_t arm_period_ns_ = 0;     // ARM period now set, 0 = held low
  bool arm_on_ = false;
  void arm_wave(uint32_t store_mv);
};

}  // namespace fc
