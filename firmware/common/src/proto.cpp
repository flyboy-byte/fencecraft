#include "op/proto.hpp"

#include <cmath>
#include <cstring>

#include "op/bytes.hpp"

namespace op {

void header_write(const FrameHeader& h, uint8_t out[kHdrLen]) {
  out[0] = uint8_t((h.version << 4) | (h.flags & 0x0F));
  out[1] = h.type;
  put_u16(out + 2, h.net);
  put_u32(out + 4, h.src);
  put_u32(out + 8, h.dst);
  put_u16(out + 12, h.fc_lo);
}

bool header_read(const uint8_t* buf, size_t len, FrameHeader& h) {
  if (len < kHdrLen + kTagLen || len > kMaxFrame) return false;
  h.version = uint8_t(buf[0] >> 4);
  h.flags = uint8_t(buf[0] & 0x0F);
  h.type = buf[1];
  h.net = get_u16(buf + 2);
  h.src = get_u32(buf + 4);
  h.dst = get_u32(buf + 8);
  h.fc_lo = get_u16(buf + 12);
  return h.version == kProtoVersion;
}

void make_nonce(uint16_t net, uint32_t src, uint32_t fc, uint8_t dir, uint8_t nonce[13]) {
  put_u16(nonce, net);
  put_u32(nonce + 2, src);
  put_u32(nonce + 6, fc);
  nonce[10] = dir;
  nonce[11] = nonce[12] = 0;
}

size_t frame_seal(const Aes128& key, FrameHeader h, uint32_t fc, uint8_t dir, const uint8_t* payload, size_t len,
                  uint8_t out[kMaxFrame]) {
  if (len > kMaxPayload) return 0;
  h.fc_lo = uint16_t(fc);
  header_write(h, out);
  uint8_t nonce[13];
  make_nonce(h.net, h.src, fc, dir, nonce);
  ccm_encrypt(key, nonce, out, kHdrLen, payload, len, out + kHdrLen, out + kHdrLen + len, kTagLen);
  return kHdrLen + len + kTagLen;
}

int frame_open(const Aes128& key, const uint8_t* frame, size_t len, uint32_t fc, uint8_t dir,
               uint8_t payload[kMaxPayload]) {
  FrameHeader h;
  if (!header_read(frame, len, h)) return -1;
  size_t plen = len - kHdrLen - kTagLen;
  uint8_t nonce[13];
  make_nonce(h.net, h.src, fc, dir, nonce);
  if (!ccm_decrypt(key, nonce, frame, kHdrLen, frame + kHdrLen, plen, payload, frame + kHdrLen + plen, kTagLen))
    return -1;
  return int(plen);
}

uint32_t fc_reconstruct(uint32_t last, uint16_t lo) {
  uint32_t c = (last & 0xFFFF0000u) | lo;
  if (c <= last) c += 0x10000u;
  return c;
}

size_t Status::encode(uint8_t* o) const {
  put_u32(o, time_s); put_i32(o + 4, lat_e7); put_i32(o + 8, lon_e7);
  o[12] = hdop_x10; o[13] = sats; o[14] = batt_pct; o[15] = uint8_t(temp_c);
  put_u16(o + 16, solar_mv); o[18] = state; o[19] = zone; put_u16(o + 20, fence_version);
  o[22] = audio_today; o[23] = pulse_today; o[24] = speed_dms; o[25] = evq_depth; put_u16(o + 26, flags);
  return kLen;
}
bool Status::decode(const uint8_t* i, size_t len) {
  if (len != kLen) return false;
  time_s = get_u32(i); lat_e7 = get_i32(i + 4); lon_e7 = get_i32(i + 8);
  hdop_x10 = i[12]; sats = i[13]; batt_pct = i[14]; temp_c = int8_t(i[15]);
  solar_mv = get_u16(i + 16); state = i[18]; zone = i[19]; fence_version = get_u16(i + 20);
  audio_today = i[22]; pulse_today = i[23]; speed_dms = i[24]; evq_depth = i[25]; flags = get_u16(i + 26);
  return true;
}

size_t Event::encode(uint8_t* o) const {
  put_u32(o, time_s); o[4] = code; o[5] = value; put_u16(o + 6, seq); put_i32(o + 8, lat_e7); put_i32(o + 12, lon_e7);
  return kLen;
}
bool Event::decode(const uint8_t* i, size_t len) {
  if (len != kLen) return false;
  time_s = get_u32(i); code = i[4]; value = i[5]; seq = get_u16(i + 6); lat_e7 = get_i32(i + 8);
  lon_e7 = get_i32(i + 12);
  return true;
}

size_t Ack::encode(uint8_t* o) const { o[0] = type; o[1] = status; put_u16(o + 2, id); return kLen; }
bool Ack::decode(const uint8_t* i, size_t len) {
  if (len != kLen) return false;
  type = i[0]; status = i[1]; id = get_u16(i + 2);
  return true;
}

size_t FenceChunk::encode(uint8_t* o) const {
  put_u16(o, version); o[2] = idx; o[3] = total;
  std::memcpy(o + 4, data, len);
  return 4u + len;
}
bool FenceChunk::decode(const uint8_t* i, size_t n) {
  if (n < 5 || n > 4 + kChunkData) return false;
  version = get_u16(i); idx = i[2]; total = i[3]; len = uint8_t(n - 4);
  std::memcpy(data, i + 4, len);
  return total > 0 && idx < total;
}

size_t FenceCommit::encode(uint8_t* o) const { put_u16(o, version); put_u16(o + 2, 0); put_u32(o + 4, crc); return kLen; }
bool FenceCommit::decode(const uint8_t* i, size_t len) {
  if (len != kLen) return false;
  version = get_u16(i); crc = get_u32(i + 4);
  return true;
}

size_t Config::encode(uint8_t* o) const {
  put_u16(o, version); o[2] = audio_scale_s; o[3] = level; o[4] = training; o[5] = report_interval_min;
  o[6] = fix_interval_min; o[7] = reserved;
  return kLen;
}
bool Config::decode(const uint8_t* i, size_t len) {
  if (len != kLen) return false;
  version = get_u16(i); audio_scale_s = i[2]; level = i[3]; training = i[4]; report_interval_min = i[5];
  fix_interval_min = i[6]; reserved = i[7];
  return true;
}

size_t TimeBeacon::encode(uint8_t* o) const { put_u32(o, time_s); put_u32(o + 4, base_status); return kLen; }
bool TimeBeacon::decode(const uint8_t* i, size_t len) {
  if (len != kLen) return false;
  time_s = get_u32(i); base_status = get_u32(i + 4);
  return true;
}

uint32_t lora_airtime_ms(size_t pl, uint8_t sf, uint32_t bw_hz, uint8_t cr_denom, uint8_t preamble) {
  double tsym = double(1u << sf) / double(bw_hz) * 1000.0;
  int de = (tsym > 16.0) ? 1 : 0;  // low data rate optimise
  int cr = cr_denom - 4;
  double num = 8.0 * double(pl) - 4.0 * sf + 28 + 16 /*crc*/ - 0 /*explicit header*/;
  double n = 8 + std::fmax(std::ceil(num / (4.0 * (sf - 2 * de))) * (cr + 4), 0.0);
  double t = (preamble + 4.25) * tsym + n * tsym;
  return uint32_t(std::ceil(t));
}

}  // namespace op
