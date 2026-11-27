// Little-endian byte helpers, CRC16/CRC32 and COBS. Plain C++17, no heap.
#pragma once
#include <cstddef>
#include <cstdint>

namespace op {

inline void put_u8(uint8_t* p, uint8_t v) { p[0] = v; }
inline void put_u16(uint8_t* p, uint16_t v) { p[0] = uint8_t(v); p[1] = uint8_t(v >> 8); }
inline void put_u32(uint8_t* p, uint32_t v) {
  p[0] = uint8_t(v); p[1] = uint8_t(v >> 8); p[2] = uint8_t(v >> 16); p[3] = uint8_t(v >> 24);
}
inline void put_i16(uint8_t* p, int16_t v) { put_u16(p, uint16_t(v)); }
inline void put_i32(uint8_t* p, int32_t v) { put_u32(p, uint32_t(v)); }
inline uint16_t get_u16(const uint8_t* p) { return uint16_t(p[0] | (p[1] << 8)); }
inline uint32_t get_u32(const uint8_t* p) {
  return uint32_t(p[0]) | (uint32_t(p[1]) << 8) | (uint32_t(p[2]) << 16) | (uint32_t(p[3]) << 24);
}
inline int16_t get_i16(const uint8_t* p) { return int16_t(get_u16(p)); }
inline int32_t get_i32(const uint8_t* p) { return int32_t(get_u32(p)); }

// CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF). check("123456789") = 0x29B1.
uint16_t crc16(const uint8_t* data, size_t len, uint16_t crc = 0xFFFF);
// CRC-32/IEEE (zlib). check("123456789") = 0xCBF43926.
uint32_t crc32(const uint8_t* data, size_t len, uint32_t crc = 0);

// COBS encode: out must hold len + len/254 + 1 bytes. Returns bytes written (no trailing 0).
size_t cobs_encode(const uint8_t* in, size_t len, uint8_t* out);
// COBS decode of one frame (without the 0 delimiter). Returns bytes written, or 0 on error.
size_t cobs_decode(const uint8_t* in, size_t len, uint8_t* out, size_t out_max);

}  // namespace op
