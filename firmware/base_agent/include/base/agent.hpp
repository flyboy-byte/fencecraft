// The base agent's radio side for a standalone base: radio messages in, durable records out, downlinks to the radio.
// A port of base/agent/core.py onto the flash Store; same messages (op::BaseRadio's USB stream, COBS + CRC16), same
// rules. The radio may be op::BaseRadio in the same chip, a base-radio board on a UART (firmware/base_l1, unchanged),
// or the simulator's TCP port: all three speak this stream.
#pragma once
#include <cstddef>
#include <cstdint>

#include "base/store.hpp"
#include "op/base_radio.hpp"

namespace opb {

class RadioLink {
 public:
  virtual ~RadioLink() = default;
  // May drop bytes while the radio is away: everything that matters is sent again by Agent::radio_connected().
  virtual void write(const uint8_t* bytes, size_t n) = 0;
};

class Agent {
 public:
  // As core.py: the radio reports its downlink counter every 256 frames, so the newest one held can be that far
  // behind; counters are reserved 4096 at a time, more given when 1024 are left (F22).
  static constexpr uint32_t kFcMargin = 512, kFcRange = 4096, kFcLow = 1024;
  static constexpr uint32_t kTimeResyncS = 3600;
  static constexpr uint64_t kRetryFullMs = 30000;
  static constexpr uint64_t kPingMs = 20000, kRadioQuietMs = 90000;

  Agent(Store& store, RadioLink& radio) : store_(store), radio_(radio) {}

  // A radio appeared (first start, replug, or it restarted): give back counters and unfinished downlinks.
  void radio_connected(uint32_t utc_s);
  void radio_bytes(const uint8_t* data, size_t n, uint32_t utc_s);
  void poll(uint64_t now_ms, uint32_t utc_s);  // time resync, retries of downlinks the radio had no room for
  // For a radio on a UART, where nothing says it was unplugged or hung. Call it often: it pings a silent radio.
  // false: no readable message for kRadioQuietMs. When it turns true again, call radio_connected().
  bool check_radio(uint64_t now_ms);
  // The engine's full downlink state, staged in the store (Store::begin_downlinks/add_blob/add_item): keeps the
  // delivery marks of what didn't change, persists it, then tells the radio. false: kept the previous state.
  bool apply_downlinks();

  bool take_stored() { bool s = stored_; stored_ = false; return s; }  // new records since the last call: upload
  uint32_t bad_usb_frames() const { return deframer_.bad(); }
  uint32_t unconfirmed_events() const { return unconfirmed_; }  // events not stored, so not confirmed to the radio
  uint32_t downlinks_waiting();
  const uint8_t* base_status(size_t& n) const { n = status_n_; return status_; }

 private:
  void send(const uint8_t* msg, size_t n);
  void send_time(uint32_t utc_s);
  void restore_radio(uint32_t utc_s);  // time, a fresh counter range, collar counters, waiting downlinks
  void send_restore(uint32_t base_fc, bool with_collars, uint32_t ceiling);
  void send_downlink(int item);

  Store& store_;
  RadioLink& radio_;
  op::UsbDeframer deframer_;
  uint32_t time_sent_ = 0;
  uint64_t last_retry_ms_ = 0, heard_ms_ = 0, ping_ms_ = 0;
  bool heard_ = false;
  bool stored_ = false;
  uint32_t unconfirmed_ = 0;
  uint8_t status_[29] = {0};
  size_t status_n_ = 0;
};

}  // namespace opb
