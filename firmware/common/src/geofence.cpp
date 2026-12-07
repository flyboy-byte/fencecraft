#include "op/geofence.hpp"

#include <cmath>
#include <cstring>

#include "op/bytes.hpp"
#include "op/limits.hpp"

namespace op {

float length(Vec2 a) { return std::sqrt(a.x * a.x + a.y * a.y); }

void LocalFrame::init(int32_t lat0_e7, int32_t lon0_e7) {
  lat0 = lat0_e7;
  lon0 = lon0_e7;
  const double m_per_deg = 6371008.8 * 3.14159265358979323846 / 180.0;
  k_lat = float(m_per_deg * 1e-7);
  k_lon = float(m_per_deg * 1e-7 * std::cos(double(lat0_e7) * 1e-7 * 3.14159265358979323846 / 180.0));
}

Vec2 LocalFrame::to_local(int32_t lat_e7, int32_t lon_e7) const {
  return {float(lon_e7 - lon0) * k_lon, float(lat_e7 - lat0) * k_lat};
}

size_t fence_encode(const Fence& f, uint8_t* out, size_t max) {
  size_t need = 15;
  const int total = f.n_polys + (f.has_outer ? 1 : 0);
  for (int p = 0; p < total; ++p) need += 9 + size_t(f.poly[p].n - 1) * 4;
  if (need > max) return 0;
  put_u32(out, f.active_from);
  put_i32(out + 4, f.origin_lat);
  put_i32(out + 8, f.origin_lon);
  put_u16(out + 12, f.zone_width_dm);
  out[14] = uint8_t(total | (f.has_outer ? 0x80 : 0));
  size_t o = 15;
  for (int p = 0; p < total; ++p) {
    const Polygon& g = f.poly[p];
    out[o++] = g.n;
    put_i32(out + o, g.x_dm[0]);
    put_i32(out + o + 4, g.y_dm[0]);
    o += 8;
    for (int i = 1; i < g.n; ++i) {
      int32_t dx = g.x_dm[i] - g.x_dm[i - 1], dy = g.y_dm[i] - g.y_dm[i - 1];
      if (dx < -32768 || dx > 32767 || dy < -32768 || dy > 32767) return 0;
      put_i16(out + o, int16_t(dx));
      put_i16(out + o + 2, int16_t(dy));
      o += 4;
    }
  }
  return o;
}

bool fence_decode(const uint8_t* in, size_t len, uint16_t version, Fence& f) {
  f.valid = false;
  if (len < 15) return false;
  f.version = version;
  f.active_from = get_u32(in);
  f.origin_lat = get_i32(in + 4);
  f.origin_lon = get_i32(in + 8);
  f.zone_width_dm = get_u16(in + 12);
  f.has_outer = (in[14] & 0x80) != 0;
  const int total = in[14] & 0x7F;
  if (total < (f.has_outer ? 2 : 1) || total > kMaxPolys) return false;
  f.n_polys = uint8_t(total - (f.has_outer ? 1 : 0));
  if (f.zone_width_dm < limits::ZONE_MIN_DM || f.zone_width_dm > limits::ZONE_MAX_DM) return false;
  size_t o = 15;
  for (int p = 0; p < total; ++p) {
    if (o + 9 > len) return false;
    Polygon& g = f.poly[p];
    g.n = in[o++];
    if (g.n < 3 || g.n > kMaxVerts) return false;
    if (o + 8 + size_t(g.n - 1) * 4 > len) return false;
    g.x_dm[0] = get_i32(in + o);
    g.y_dm[0] = get_i32(in + o + 4);
    o += 8;
    for (int i = 1; i < g.n; ++i) {
      g.x_dm[i] = g.x_dm[i - 1] + get_i16(in + o);
      g.y_dm[i] = g.y_dm[i - 1] + get_i16(in + o + 2);
      o += 4;
    }
  }
  if (o != len) return false;
  f.frame.init(f.origin_lat, f.origin_lon);
  f.valid = true;
  return true;
}

namespace {

struct PolyDist {
  bool inside;
  float dist;
  Vec2 nearest;
  Vec2 edge_normal;  // unit normal of the nearest edge, pointing to the polygon's outside
};

PolyDist poly_distance(const Polygon& g, Vec2 p) {
  PolyDist r{false, 1e30f, {}, {}};
  float area2 = 0;  // orientation, to orient edge normals outward
  for (int i = 0, j = g.n - 1; i < g.n; j = i++) area2 += (g.x_dm[j] * 0.1f) * (g.y_dm[i] * 0.1f) - (g.x_dm[i] * 0.1f) * (g.y_dm[j] * 0.1f);
  for (int i = 0, j = g.n - 1; i < g.n; j = i++) {
    Vec2 a{g.x_dm[j] * 0.1f, g.y_dm[j] * 0.1f}, b{g.x_dm[i] * 0.1f, g.y_dm[i] * 0.1f};
    if (((a.y > p.y) != (b.y > p.y)) && (p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x)) r.inside = !r.inside;
    Vec2 ab = b - a;
    float l2 = dot(ab, ab);
    float t = l2 > 0 ? dot(p - a, ab) / l2 : 0;
    t = t < 0 ? 0 : (t > 1 ? 1 : t);
    Vec2 q = a + ab * t;
    float d = length(p - q);
    if (d < r.dist) {
      r.dist = d;
      r.nearest = q;
      float l = std::sqrt(l2);
      // For CCW polygons (area2 > 0) the outward normal of edge a->b is (dy, -dx).
      Vec2 n = l > 0 ? Vec2{ab.y / l, -ab.x / l} : Vec2{1, 0};
      if (area2 < 0) n = n * -1.0f;
      r.edge_normal = n;
    }
  }
  return r;
}

Vec2 unit_or(Vec2 v, Vec2 fallback) {
  float l = length(v);
  return l > 1e-3f ? v * (1.0f / l) : fallback;
}

}  // namespace

FenceEval fence_evaluate(const Fence& f, Vec2 p, bool outer) {
  FenceEval e;
  if (!f.valid) return e;
  e.ok = true;
  // Inclusion: + inside. Outward = toward and through the boundary.
  PolyDist in = poly_distance(f.poly[outer && f.has_outer ? f.n_polys : 0], p);
  e.margin_m = in.inside ? in.dist : -in.dist;
  e.outward = in.inside ? unit_or(in.nearest - p, in.edge_normal) : unit_or(p - in.nearest, in.edge_normal);
  for (int k = 1; k < f.n_polys; ++k) {
    PolyDist ex = poly_distance(f.poly[k], p);
    float m = ex.inside ? -ex.dist : ex.dist;
    if (m < e.margin_m) {
      e.margin_m = m;
      // Toward the exclusion's interior is "outward" for the allowed area.
      e.outward = ex.inside ? unit_or(p - ex.nearest, ex.edge_normal * -1.0f)
                            : unit_or(ex.nearest - p, ex.edge_normal * -1.0f);
      e.in_exclusion = ex.inside;
    }
  }
  return e;
}

void FenceAssembler::reset() {
  version_ = 0;
  total_ = 0;
  got_ = 0;
  len_ = 0;
}

void FenceAssembler::add(const FenceChunk& c) {
  if (c.total == 0 || c.total > kMaxChunks || c.idx >= c.total) return;
  if (c.version != version_ || c.total != total_) {
    reset();
    version_ = c.version;
    total_ = c.total;
  }
  if (c.idx + 1 < c.total && c.len != kChunkData) return;  // only the last chunk may be short
  std::memcpy(buf_ + size_t(c.idx) * kChunkData, c.data, c.len);
  if (c.idx + 1 == c.total) last_len_ = c.len;
  got_ |= (uint64_t(1) << c.idx);
}

uint8_t FenceAssembler::commit(const FenceCommit& c, Fence& out) {
  if (c.version != version_ || total_ == 0) return ACK_MISSING_CHUNKS;
  uint64_t all = (total_ == 64) ? ~uint64_t(0) : ((uint64_t(1) << total_) - 1);
  if ((got_ & all) != all) return ACK_MISSING_CHUNKS;
  len_ = size_t(total_ - 1) * kChunkData + last_len_;
  if (crc32(buf_, len_) != c.crc) return ACK_BAD_CRC;
  if (!fence_decode(buf_, len_, c.version, out)) return ACK_REJECTED;
  out.crc = c.crc;
  return ACK_OK;
}

}  // namespace op
