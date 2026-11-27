// Base radio mode (protocol-spec §9, #41): holds the ranch key, derives collar keys, decrypts uplinks, ACKs events
// and answers inside the 1 s downlink window from per-collar queues the Pi fills over USB (COBS + CRC16).
#pragma once
#include <cstddef>
#include <cstdint>

#include "op/hal.hpp"
#include "op/proto.hpp"

namespace op {

enum UsbType : uint8_t {
  USB_UPLINK = 0x01,          // radio -> Pi: a decrypted uplink
  USB_BASE_STATUS = 0x02,     // radio -> Pi: counters
  USB_DOWNLINK_ACKED = 0x03,  // radio -> Pi: a queued group was acked by the collar
  USB_DOWNLINK = 0x10,        // Pi -> radio: replace one downlink group for a collar
  USB_CLEAR = 0x11,           // Pi -> radio: drop a group
  USB_SET_TIME = 0x12,        // Pi -> radio: network time
};
enum DownlinkGroup : uint8_t { DG_FENCE = 0, DG_CONFIG = 1, DG_OTHER = 2, DG_COUNT = 3 };

constexpr size_t kUsbMaxMsg = 4096;  // a maximum-size fence download is ~2.8 KB
// msg -> COBS(msg + crc16 LE) + 0x00. Returns bytes written to out (needs n + n/254 + 4).
size_t usb_encode(const uint8_t* msg, size_t n, uint8_t* out);

class UsbDeframer {
 public:
  // Feed one byte; returns true when a full, CRC-good message is ready in data()/len().
  bool feed(uint8_t b);
  const uint8_t* data() const { return msg_; }
  size_t len() const { return len_; }
  uint32_t bad() const { return bad_; }

 private:
  uint8_t raw_[kUsbMaxMsg + 16];
  size_t raw_n_ = 0;
  uint8_t msg_[kUsbMaxMsg + 16];
  size_t len_ = 0;
  uint32_t bad_ = 0;
};

class BaseRadio {
 public:
  static constexpr int kMaxCollars = 512;
  static constexpr int kMaxGroupFrames = 64;
  static constexpr int kMaxBurst = 16;

  void init(uint16_t net, uint32_t base_id, const uint8_t ranch_key[16]);
  void set_time(uint32_t time_s) { time_s_ = time_s; }
  // A frame heard on air that ended at now_ms.
  void on_rx(const uint8_t* frame, size_t len, const RxMeta& m, uint64_t now_ms);
  // A frame to transmit now, if one is due. The caller sends it and calls again when the radio is free.
  bool poll_tx(uint64_t now_ms, uint8_t* out, size_t& len);
  uint64_t next_tx_at() const;
  void usb_feed(const uint8_t* bytes, size_t n);
  size_t usb_take(uint8_t* out, size_t max);
  void emit_status();

  uint32_t rx_ok() const { return rx_ok_; }
  uint32_t rx_bad_auth() const { return rx_bad_; }
  uint32_t rx_replay() const { return rx_replay_; }
  uint32_t tx_count() const { return tx_; }

 private:
  struct Frame {
    uint8_t type, len;
    uint8_t p[kMaxPayload];
  };
  struct Group {
    bool active = false;
    uint16_t tag = 0;
    uint8_t n = 0;
    uint8_t next = 0;  // first unsent frame: a long download continues in the next window
    uint64_t last_sent_ms = 0;
    Frame f[kMaxGroupFrames];
  };
  struct Collar {
    bool used = false;
    uint32_t id = 0;
    Aes128 key;
    ReplayGuard guard;
    bool ack_event = false;
    uint16_t ack_seq = 0;
    Group g[DG_COUNT];
    uint64_t burst_at = 0;  // 0 = none scheduled
    // burst progress
    uint8_t burst_left = 0;
    uint8_t burst_group = 0;
  };

  Collar* find(uint32_t id, bool create);
  bool usb_push(const uint8_t* msg, size_t n);  // false: no room, dropped
  void handle_usb(const uint8_t* m, size_t n);
  static bool eligible(const Group& g, uint64_t now);
  bool build_next(Collar& c, uint64_t now, Frame& fr, bool& more);

  uint16_t net_ = 0;
  uint32_t id_ = 0;
  uint8_t ranch_[16] = {0};
  uint32_t fc_ = 1;
  uint32_t time_s_ = 0;
  Collar collars_[kMaxCollars];
  UsbDeframer deframer_;
  uint8_t usb_out_[64 * 1024];
  size_t usb_out_n_ = 0;
  uint32_t rx_ok_ = 0, rx_bad_ = 0, rx_replay_ = 0, tx_ = 0, usb_dropped_ = 0;
};

}  // namespace op
