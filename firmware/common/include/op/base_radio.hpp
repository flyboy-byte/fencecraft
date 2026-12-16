// Base radio mode (protocol-spec §9, #41): holds the ranch key, derives collar keys, decrypts uplinks, ACKs events
// and answers inside the 1 s downlink window from per-collar queues the Pi fills over USB (COBS + CRC16).
//
// The Pi is the durable side: it confirms each event is stored before the radio ACKs it to the collar, and it keeps
// the counters the radio needs after a restart (USB_RESTORE). Sized to fit an nRF52840 (256 KB RAM).
#pragma once
#include <cstddef>
#include <cstdint>

#include "op/hal.hpp"
#include "op/proto.hpp"

namespace op {

enum UsbType : uint8_t {
  USB_UPLINK = 0x01,          // radio -> Pi: a decrypted uplink
  USB_BASE_STATUS = 0x02,     // radio -> Pi: counters, including the downlink frame counter the Pi must keep
  USB_DOWNLINK_ACKED = 0x03,  // radio -> Pi: a queued group was acked by the collar (status 0xFF: radio full, retry)
  USB_PONG = 0x04,           // radio -> host: answers USB_PING. Never stored or uploaded
  USB_DOWNLINK = 0x10,        // Pi -> radio: replace one downlink group for a collar
  USB_CLEAR = 0x11,           // Pi -> radio: drop a group
  USB_SET_TIME = 0x12,        // Pi -> radio: network time
  USB_EVENT_STORED = 0x13,    // Pi -> radio: collar u32, seq u16. The event is durable: ACK it to the collar
  USB_RESTORE = 0x14,         // Pi -> radio: base fc u32, count u8, then count x (collar u32, last uplink fc u32), ceiling u32
  USB_PING = 0x15,            // host -> radio: are you there? A UART has no unplug signal
};
enum DownlinkGroup : uint8_t { DG_FENCE = 0, DG_CONFIG = 1, DG_OTHER = 2, DG_COUNT = 3 };
constexpr uint8_t DL_STATUS_FULL = 0xFF;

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
  static constexpr int kBlobs = 8;            // distinct downlink contents held at once (a herd shares one fence)
  static constexpr uint32_t kFcReportEvery = 256;  // BASE_STATUS each time the downlink counter passes a multiple
  static constexpr uint32_t kResyncHi = 32;   // unknown collar after a restart: search this many high counter words

  void init(uint16_t net, uint32_t base_id, const uint8_t ranch_key[16]);
  // UTC seconds from the Pi. Held against the radio's own ms clock from the next on_rx/poll_tx, so stamps advance
  // between syncs (Codex #92 F1: the agent sends the time only at connect and then hourly).
  void set_time(uint32_t time_s) { time_s_ = time_s; anchor_pending_ = true; }
  uint32_t utc_now() const { return time_s_ ? time_s_ + uint32_t((now_ - anchor_ms_) / 1000) : 0; }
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
  uint32_t resyncs() const { return resyncs_; }
  uint32_t frame_counter() const { return fc_; }

 private:
  struct Frame {
    uint8_t type, len;
    uint8_t p[kMaxPayload];
  };
  struct Blob {  // one downlink content, shared by every collar queued with it
    uint16_t refs = 0;
    uint8_t n = 0;
    uint32_t crc = 0;
    Frame f[kMaxGroupFrames];
  };
  struct Group {
    bool active = false;
    int8_t blob = -1;
    uint16_t tag = 0;
    uint8_t next = 0;  // first unsent frame: a long download continues in the next window
    uint64_t last_sent_ms = 0;
  };
  struct Collar {
    bool used = false;
    uint32_t id = 0;
    uint8_t key[16];  // expanded per use: 16 B here instead of 176
    ReplayGuard guard;
    bool event_waiting = false;  // forwarded to the Pi, not yet confirmed stored
    uint16_t event_seq = 0;
    bool ack_event = false;
    uint16_t ack_seq = 0;
    uint64_t window_at = 0;  // start of the collar's current downlink window
    Group g[DG_COUNT];
    uint64_t burst_at = 0;  // 0 = none scheduled
    uint8_t burst_left = 0;
    uint8_t burst_group = 0;
  };

  Collar* find(uint32_t id, bool create);
  bool usb_push(const uint8_t* msg, size_t n);  // false: no room, dropped
  void handle_usb(const uint8_t* m, size_t n);
  void drop_group(Group& g);
  void schedule(Collar& c);
  static bool eligible(const Group& g, uint64_t now);
  bool build_next(Collar& c, uint64_t now, Frame& fr, bool& more);

  uint16_t net_ = 0;
  uint32_t id_ = 0;
  uint8_t ranch_[16] = {0};
  uint32_t fc_ = 1;
  uint32_t fc_ceil_ = 0;    // first counter the Pi hasn't reserved (0: none given). No downlink reaches it (F22)
  bool ceil_told_ = false;  // asked the Pi for more
  uint32_t time_s_ = 0;      // UTC at anchor_ms_ (0: never set)
  uint64_t anchor_ms_ = 0;
  bool anchor_pending_ = false;
  void tick(uint64_t now) { now_ = now; if (anchor_pending_) { anchor_ms_ = now; anchor_pending_ = false; } }
  uint64_t now_ = 0;
  Collar collars_[kMaxCollars];
  Blob blobs_[kBlobs];
  UsbDeframer deframer_;
  uint8_t usb_out_[16 * 1024];
  size_t usb_out_n_ = 0;
  uint32_t rx_ok_ = 0, rx_bad_ = 0, rx_replay_ = 0, tx_ = 0, usb_dropped_ = 0, resyncs_ = 0;
};

}  // namespace op
