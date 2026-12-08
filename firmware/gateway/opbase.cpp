// The base radio's logic (op::BaseRadio, the same code a base-radio board would run) as a C library for a Linux host.
// With it, an off-the-shelf LoRa gateway (any SX1302/SX1303 gateway running the Semtech UDP packet forwarder) can be
// the ranch base: the gateway only moves bytes on air, this library holds the keys, counters and downlink windows,
// and base/agent/gateway.py connects the two. See firmware/gateway/README.md.
#include <cstring>
#include <memory>

#include "op/base_radio.hpp"
#include "op/crypto.hpp"
#include "op/proto.hpp"

using namespace op;

extern "C" {

void* opbase_new(uint16_t net, uint32_t base_id, const uint8_t ranch_key[16]) {
  auto* b = new BaseRadio();  // ~1 MB of tables; one per process
  b->init(net, base_id, ranch_key);
  return b;
}
void opbase_free(void* h) { delete static_cast<BaseRadio*>(h); }
void opbase_set_time(void* h, uint32_t t) { static_cast<BaseRadio*>(h)->set_time(t); }
void opbase_on_rx(void* h, const uint8_t* frame, uint32_t len, int16_t rssi, float snr, uint64_t now_ms) {
  RxMeta m;
  m.rssi_dbm = rssi;
  m.snr_db_x4 = int8_t(snr * 4);
  static_cast<BaseRadio*>(h)->on_rx(frame, len, m, now_ms);
}
// A frame to send at now_ms, if due. Returns its length (0: nothing). out needs kMaxFrame (64) bytes.
uint32_t opbase_poll_tx(void* h, uint64_t now_ms, uint8_t* out) {
  size_t len = 0;
  return static_cast<BaseRadio*>(h)->poll_tx(now_ms, out, len) ? uint32_t(len) : 0;
}
uint64_t opbase_next_tx_at(void* h) { return static_cast<BaseRadio*>(h)->next_tx_at(); }
void opbase_usb_feed(void* h, const uint8_t* b, uint32_t n) { static_cast<BaseRadio*>(h)->usb_feed(b, n); }
uint32_t opbase_usb_take(void* h, uint8_t* out, uint32_t max) {
  return uint32_t(static_cast<BaseRadio*>(h)->usb_take(out, max));
}
void opbase_stats(void* h, uint32_t out[5]) {
  auto* b = static_cast<BaseRadio*>(h);
  out[0] = b->rx_ok(); out[1] = b->rx_bad_auth(); out[2] = b->rx_replay(); out[3] = b->tx_count(); out[4] = b->frame_counter();
}

// For tests and bench tools: seal a frame as collar `src` would (its key derived from the ranch key).
uint32_t opbase_seal_as_collar(const uint8_t ranch_key[16], uint16_t net, uint32_t src, uint32_t dst, uint8_t type,
                               uint8_t flags, uint32_t fc, const uint8_t* payload, uint32_t len, uint8_t* out) {
  uint8_t k[16];
  derive_collar_key(ranch_key, src, k);
  Aes128 key;
  key.set_key(k);
  FrameHeader h;
  h.type = type; h.flags = flags; h.net = net; h.src = src; h.dst = dst;
  return uint32_t(frame_seal(key, h, fc, DIR_UP, payload, len, out));
}
// And open a downlink as that collar would: returns the payload length, -1 if it doesn't authenticate.
int opbase_open_as_collar(const uint8_t ranch_key[16], uint32_t collar, const uint8_t* frame, uint32_t len,
                          uint32_t fc, uint8_t* payload) {
  uint8_t k[16];
  derive_collar_key(ranch_key, collar, k);
  Aes128 key;
  key.set_key(k);
  return frame_open(key, frame, len, fc, DIR_DOWN, payload);
}

}  // extern "C"
