// Local coordinates, fence storage, the fence wire blob, chunk assembly and fence evaluation (firmware-spec §4).
#pragma once
#include <cstddef>
#include <cstdint>

#include "op/proto.hpp"

namespace op {

struct Vec2 {
  float x = 0, y = 0;  // metres, east / north
};
inline Vec2 operator-(Vec2 a, Vec2 b) { return {a.x - b.x, a.y - b.y}; }
inline Vec2 operator+(Vec2 a, Vec2 b) { return {a.x + b.x, a.y + b.y}; }
inline Vec2 operator*(Vec2 a, float k) { return {a.x * k, a.y * k}; }
inline float dot(Vec2 a, Vec2 b) { return a.x * b.x + a.y * b.y; }
float length(Vec2 a);

// Equirectangular projection around an origin; spherical earth R = 6371008.8 m. The Python side uses the same.
struct LocalFrame {
  int32_t lat0 = 0, lon0 = 0;
  float k_lat = 0, k_lon = 0;  // metres per 1e-7 degree
  void init(int32_t lat0_e7, int32_t lon0_e7);
  Vec2 to_local(int32_t lat_e7, int32_t lon_e7) const;
};

constexpr int kMaxVerts = 64, kMaxExcl = 8, kMaxPolys = 1 + kMaxExcl;
constexpr size_t kMaxFenceBlob = 15 + kMaxPolys * (1 + 8 + (kMaxVerts - 1) * 4);
constexpr int kMaxChunks = int((kMaxFenceBlob + kChunkData - 1) / kChunkData);

struct Polygon {
  uint8_t n = 0;
  int32_t x_dm[kMaxVerts];
  int32_t y_dm[kMaxVerts];
};

// poly[0] is the inclusion area, poly[1..n_polys-1] are exclusions. With has_outer, poly[n_polys] is a second, larger
// inclusion ring that holds a cow who is through poly[0] (a moving fence: poly[0] guides, the outer ring holds).
struct Fence {
  bool valid = false;
  uint16_t version = 0;
  uint32_t active_from = 0;  // GPS/network seconds
  uint32_t crc = 0;
  int32_t origin_lat = 0, origin_lon = 0;
  uint16_t zone_width_dm = 0;
  uint8_t n_polys = 0;
  bool has_outer = false;  // the outer ring counts toward the kMaxPolys limit
  Polygon poly[kMaxPolys];
  LocalFrame frame;
  float zone_width_m() const { return zone_width_dm / 10.0f; }
};

// Wire blob: active_from u32, origin lat i32, origin lon i32, zone_width_dm u16, n_polys u8, then per polygon:
// n u8, first vertex i32 x, i32 y (dm), then n-1 deltas i16 dx, dy (dm). n_polys bit 7: the last polygon is the outer
// ring (an older collar refuses such a fence and keeps the one it has).
size_t fence_encode(const Fence& f, uint8_t* out, size_t max);
bool fence_decode(const uint8_t* in, size_t len, uint16_t version, Fence& f);

struct FenceEval {
  bool ok = false;
  float margin_m = 0;  // signed distance to the nearest boundary: + inside the allowed area, - outside
  Vec2 outward;        // unit vector in the direction that leaves the allowed area fastest
  bool in_exclusion = false;
};
FenceEval fence_evaluate(const Fence& f, Vec2 p, bool outer = false);  // outer: against the outer ring, if any

// Collects FENCE_CHUNKs for one version and checks FENCE_COMMIT.
class FenceAssembler {
 public:
  void reset();
  void add(const FenceChunk& c);
  // Returns ACK status; on ACK_OK, out holds the decoded fence.
  uint8_t commit(const FenceCommit& c, Fence& out);
  uint16_t version() const { return version_; }

 private:
  uint16_t version_ = 0;
  uint8_t total_ = 0;
  uint64_t got_ = 0;
  size_t len_ = 0;
  uint8_t last_len_ = 0;
  uint8_t buf_[kMaxChunks * kChunkData];
};

}  // namespace op
