// Hardware abstraction (firmware-spec §2). Boards and the simulator implement these; the app never touches hardware.
#pragma once
#include <cstddef>
#include <cstdint>

#include "op/stim.hpp"

namespace op {

constexpr uint8_t BATT_UNKNOWN = 0xFF;  // battery_pct(): no reading
constexpr int8_t TEMP_UNKNOWN = -128;   // temp_c(): no reading

struct GnssFix {
  bool valid = false;
  uint32_t time_s = 0;  // GPS/network seconds (Unix epoch in the sim)
  int32_t lat_e7 = 0, lon_e7 = 0;
  float hdop = 99;
  uint8_t sats = 0;
  float speed_mps = 0, course_deg = 0;  // Doppler speed and course over ground
  uint64_t at_ms = 0;                   // local clock when the fix arrived
};

struct RxMeta {
  int16_t rssi_dbm = 0;
  int8_t snr_db_x4 = 0;
};

class RadioHal {
 public:
  virtual ~RadioHal() = default;
  virtual bool send(const uint8_t* frame, size_t len) = 0;  // false if busy
  virtual bool busy() = 0;                                  // transmitting
  // Collar: open a receive window `delay_ms` after the current TX ends, for `window_ms`.
  virtual void listen_after_tx(uint32_t delay_ms, uint32_t window_ms) = 0;
  virtual void extend_rx(uint32_t ms) = 0;  // keep the window open for a burst (`more` flag)
  virtual bool rx_open() = 0;  // true from TX start until the receive window ends (pending or open)
  virtual int recv(uint8_t* buf, size_t max, RxMeta& meta) = 0;  // 0 if nothing
};

class CollarHal {
 public:
  virtual ~CollarHal() = default;
  virtual uint64_t now_ms() = 0;
  virtual void gnss_power(bool on) = 0;
  virtual bool gnss_poll(GnssFix& fix) = 0;  // true when a new fix arrived since the last poll
  virtual RadioHal& radio() = 0;
  virtual StimHal& stim() = 0;
  virtual void buzzer(uint16_t hz) = 0;  // 0 = off
  // Codex #90 F1: a reading the board couldn't take is BATT_UNKNOWN / TEMP_UNKNOWN, never a made-up value, so it can't
  // end a low-battery or over-temperature state or clear its alert. They travel on the wire as they are.
  virtual uint8_t battery_pct() = 0;  // 0-100, or BATT_UNKNOWN
  virtual uint16_t solar_mv() = 0;
  virtual int8_t temp_c() = 0;  // or TEMP_UNKNOWN
  virtual bool charging() = 0;
  virtual bool imu_moved() = 0;  // motion since the last call
  virtual bool nv_load(uint8_t key, uint8_t* buf, size_t len) = 0;
  // true once the data is on flash; false if the write failed (Codex #102: a confirmation must not outrun the save)
  virtual bool nv_save(uint8_t key, const uint8_t* buf, size_t len) = 0;
  virtual uint32_t rand32() = 0;
};

}  // namespace op
