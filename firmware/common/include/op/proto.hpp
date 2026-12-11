// Radio frames and message codecs (firmware/docs/protocol-spec.md). All little-endian.
#pragma once
#include <cstddef>
#include <cstdint>

#include "op/crypto.hpp"

namespace op {

constexpr uint8_t kProtoVersion = 1;
constexpr size_t kHdrLen = 14, kTagLen = 4, kMaxFrame = 64, kMaxPayload = kMaxFrame - kHdrLen - kTagLen;
constexpr uint32_t kBroadcast = 0xFFFFFFFFu;

enum FrameFlag : uint8_t { F_ACK_REQ = 1, F_IS_ACK = 2, F_REPEATED = 4, F_MORE = 8 };
enum Dir : uint8_t { DIR_UP = 0, DIR_DOWN = 1 };

enum MsgType : uint8_t {
  MT_STATUS = 0x01, MT_ACTIVITY = 0x02, MT_EVENT = 0x03, MT_ACK = 0x04,
  MT_FENCE_CHUNK = 0x10, MT_FENCE_COMMIT = 0x11, MT_CONFIG = 0x12, MT_TIME_BEACON = 0x13,
  MT_LOG_REQUEST = 0x14, MT_LOG_CHUNK = 0x15,
  // Off fence (#106): drop the active and pending fence. Payload: u16 tag (0). The collar goes to its no-fence safe
  // state (no sound, no pulse, keeps reporting) until it is sent a fence again. Can only make a collar quieter.
  MT_FENCE_OFF = 0x16,
};

struct FrameHeader {
  uint8_t version = kProtoVersion;
  uint8_t flags = 0;
  uint8_t type = 0;
  uint16_t net = 0;
  uint32_t src = 0, dst = 0;
  uint16_t fc_lo = 0;
};

void header_write(const FrameHeader& h, uint8_t out[kHdrLen]);
bool header_read(const uint8_t* buf, size_t len, FrameHeader& h);
void make_nonce(uint16_t net, uint32_t src, uint32_t fc, uint8_t dir, uint8_t nonce[13]);
// Builds header + encrypted payload + tag. Returns frame length, 0 if payload too long.
size_t frame_seal(const Aes128& key, FrameHeader h, uint32_t fc, uint8_t dir, const uint8_t* payload, size_t len,
                  uint8_t out[kMaxFrame]);
// Decrypts a frame whose header was read. Returns payload length, or -1 if auth fails.
int frame_open(const Aes128& key, const uint8_t* frame, size_t len, uint32_t fc, uint8_t dir,
               uint8_t payload[kMaxPayload]);
// Full 32-bit counter from the low 16 bits, given the last accepted counter.
uint32_t fc_reconstruct(uint32_t last, uint16_t lo);

// Replay guard: counters must strictly increase per source.
struct ReplayGuard {
  bool seen = false;
  uint32_t last = 0;
  uint32_t candidate(uint16_t lo) const { return seen ? fc_reconstruct(last, lo) : lo; }
  bool fresh(uint32_t fc) const { return !seen || (fc > last && fc - last < 0x8000u); }
  void accept(uint32_t fc) { seen = true; last = fc; }
};

// ---- payloads ----
enum StatusFlag : uint16_t {
  SF_GPS_VALID = 1, SF_INSIDE = 2, SF_TRAINING = 4, SF_STIM_FAULT = 8, SF_FENCE_PENDING = 16,
  SF_CHARGING = 32, SF_LOW_BATT = 64,
  SF_PULSE_SPENT = 128,  // the rolling 24 h pulse cap is used up: audio only until it frees (F11)
  SF_OFF_UNSAVED = 256,  // Off fence is in memory but its flash write failed: a reboot would bring the fence back (#102)
};
struct Status {  // 28 bytes
  uint32_t time_s = 0;
  int32_t lat_e7 = 0, lon_e7 = 0;
  uint8_t hdop_x10 = 0, sats = 0, batt_pct = 0;
  int8_t temp_c = 0;
  uint16_t solar_mv = 0;
  uint8_t state = 0, zone = 0;
  uint16_t fence_version = 0;
  uint8_t audio_today = 0, pulse_today = 0, speed_dms = 0, evq_depth = 0;
  uint16_t flags = 0;
  static constexpr size_t kLen = 28;
  size_t encode(uint8_t* out) const;
  bool decode(const uint8_t* in, size_t len);
};

enum EventCode : uint8_t {
  EV_ESCAPE = 1, EV_RETURN = 2, EV_PULSE = 3, EV_WARN = 4, EV_FAULT = 5, EV_LOW_BATT = 6, EV_COLLAR_OFF = 7,
  EV_GPS_LOST = 8, EV_OUTSIDE_ON_ACTIVATION = 9, EV_OVERTEMP = 10, EV_MISFIRE = 11, EV_BOOT = 12, EV_FENCE_ACTIVE = 13,
  EV_BEHIND = 14,  // through the moving line, now held by the outer ring
};
struct Event {  // 16 bytes
  uint32_t time_s = 0;
  uint8_t code = 0, value = 0;
  uint16_t seq = 0;
  int32_t lat_e7 = 0, lon_e7 = 0;
  static constexpr size_t kLen = 16;
  size_t encode(uint8_t* out) const;
  bool decode(const uint8_t* in, size_t len);
};

enum AckStatus : uint8_t { ACK_OK = 0, ACK_BAD_CRC = 1, ACK_REJECTED = 2, ACK_MISSING_CHUNKS = 3 };
struct Ack {  // 4 bytes: which message type is acked, status, id (event seq / fence version / config version)
  uint8_t type = 0, status = 0;
  uint16_t id = 0;
  static constexpr size_t kLen = 4;
  size_t encode(uint8_t* out) const;
  bool decode(const uint8_t* in, size_t len);
};

constexpr size_t kChunkData = 40;
struct FenceChunk {
  uint16_t version = 0;
  uint8_t idx = 0, total = 0;
  uint8_t len = 0;
  uint8_t data[kChunkData] = {0};
  size_t encode(uint8_t* out) const;
  bool decode(const uint8_t* in, size_t len);
};

struct FenceCommit {  // 8 bytes
  uint16_t version = 0;
  uint32_t crc = 0;
  static constexpr size_t kLen = 8;
  size_t encode(uint8_t* out) const;
  bool decode(const uint8_t* in, size_t len);
};

struct Config {  // 8 bytes. Rejected whole if any field is outside the hard limits (limits.hpp).
  uint16_t version = 0;
  uint8_t audio_scale_s = 10;
  uint8_t level = 1;
  uint8_t training = 0;
  uint8_t report_interval_min = 10;
  uint8_t fix_interval_min = 5;
  // 0: a lasting setting. Otherwise it lasts this many quarter hours: the collar keeps it in RAM only and goes back
  // to its stored setting when the time is up or it reboots, so a lost "back to normal" can't drain the battery.
  uint8_t ttl_q = 0;
  static constexpr size_t kLen = 8;
  size_t encode(uint8_t* out) const;
  bool decode(const uint8_t* in, size_t len);
};

struct TimeBeacon {
  uint32_t time_s = 0, base_status = 0;
  static constexpr size_t kLen = 8;
  size_t encode(uint8_t* out) const;
  bool decode(const uint8_t* in, size_t len);
};

// LoRa time on air in ms (Semtech AN1200.13), explicit header, CRC on.
uint32_t lora_airtime_ms(size_t payload_len, uint8_t sf, uint32_t bw_hz, uint8_t cr_denom = 5, uint8_t preamble = 8);

}  // namespace op
