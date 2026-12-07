// Codecs, CRC, COBS, AES, CCM, frames, fence blob and evaluation.
#include <cstring>

#include "op/bytes.hpp"
#include "op/crypto.hpp"
#include "op/geofence.hpp"
#include "op/proto.hpp"
#include "test.hpp"

using namespace op;

static std::vector<uint8_t> hex(const char* s) {
  std::vector<uint8_t> v;
  while (s[0] && s[1]) {
    if (s[0] == ' ') { ++s; continue; }
    unsigned b;
    std::sscanf(s, "%2x", &b);
    v.push_back(uint8_t(b));
    s += 2;
  }
  return v;
}

TEST(crc_check_values) {
  const uint8_t* m = reinterpret_cast<const uint8_t*>("123456789");
  CHECK_EQ(crc16(m, 9), 0x29B1);
  CHECK_EQ(crc32(m, 9), 0xCBF43926u);
}

TEST(cobs_roundtrip) {
  const std::vector<std::vector<uint8_t>> cases = {
      {}, {0}, {0, 0}, {1, 2, 3}, {1, 0, 2, 0, 0, 3}, std::vector<uint8_t>(300, 7), std::vector<uint8_t>(254, 1)};
  for (auto c : cases) {
    uint8_t enc[400], dec[400];
    size_t n = cobs_encode(c.data(), c.size(), enc);
    for (size_t i = 0; i < n; ++i) CHECK(enc[i] != 0);
    size_t m = cobs_decode(enc, n, dec, sizeof dec);
    CHECK_EQ(m, c.size());
    if (!c.empty()) CHECK(std::memcmp(dec, c.data(), c.size()) == 0);  // memcmp with a null pointer is UB (O63)
  }
  uint8_t enc[8];
  uint8_t in[] = {0x11, 0x00, 0x22};
  CHECK_EQ(cobs_encode(in, 3, enc), 4u);
  CHECK(enc[0] == 2 && enc[1] == 0x11 && enc[2] == 2 && enc[3] == 0x22);
}

TEST(aes_fips197) {
  auto key = hex("000102030405060708090a0b0c0d0e0f");
  auto pt = hex("00112233445566778899aabbccddeeff");
  auto ct = hex("69c4e0d86a7b0430d8cdb78070b4c55a");
  Aes128 a;
  a.set_key(key.data());
  uint8_t out[16];
  a.encrypt(pt.data(), out);
  CHECK(std::memcmp(out, ct.data(), 16) == 0);
}

TEST(ccm_rfc3610_vectors) {
  auto key = hex("C0C1C2C3C4C5C6C7C8C9CACBCCCDCECF");
  Aes128 a;
  a.set_key(key.data());
  struct V { const char* nonce; int len; const char* expect; } vs[] = {
      {"00000003020100A0A1A2A3A4A5", 31, "588c979a61c663d2f066d0c2c0f989806d5f6b61dac38417e8d12cfdf926e0"},
      {"00000004030201A0A1A2A3A4A5", 32, "72c91a36e135f8cf291ca894085c87e3cc15c439c9e43a3ba091d56e10400916"},
  };
  for (auto& v : vs) {
    auto n = hex(v.nonce);
    uint8_t pkt[32];
    for (int i = 0; i < v.len; ++i) pkt[i] = uint8_t(i);
    size_t ml = size_t(v.len - 8);
    uint8_t ct[32], tag[8];
    ccm_encrypt(a, n.data(), pkt, 8, pkt + 8, ml, ct, tag, 8);
    auto e = hex(v.expect);
    CHECK(std::memcmp(ct, e.data(), ml) == 0);
    CHECK(std::memcmp(tag, e.data() + ml, 8) == 0);
    uint8_t back[32];
    CHECK(ccm_decrypt(a, n.data(), pkt, 8, ct, ml, back, tag, 8));
    CHECK(std::memcmp(back, pkt + 8, ml) == 0);
    tag[0] ^= 1;
    CHECK(!ccm_decrypt(a, n.data(), pkt, 8, ct, ml, back, tag, 8));
  }
  // M = 4 as used on air (cross-checked with Python cryptography AESCCM).
  uint8_t zero[16] = {0}, nonce[13] = {0}, ct[5], tag[4];
  Aes128 z;
  z.set_key(zero);
  ccm_encrypt(z, nonce, reinterpret_cast<const uint8_t*>("hdr"), 3, reinterpret_cast<const uint8_t*>("hello"), 5, ct,
              tag, 4);
  auto e = hex("bd1d9e616f39777c5c");
  CHECK(std::memcmp(ct, e.data(), 5) == 0 && std::memcmp(tag, e.data() + 5, 4) == 0);
}

TEST(frame_seal_open_and_replay) {
  uint8_t ranch[16];
  for (int i = 0; i < 16; ++i) ranch[i] = uint8_t(i * 7);
  uint8_t kc[16];
  derive_collar_key(ranch, 0x12345678, kc);
  Aes128 k;
  k.set_key(kc);
  Status s;
  s.time_s = 1000;
  s.lat_e7 = 340000000;
  s.lon_e7 = -1060000000;
  s.state = 3;
  s.fence_version = 9;
  uint8_t pl[kMaxPayload];
  CHECK_EQ(s.encode(pl), 28u);
  FrameHeader h;
  h.type = MT_STATUS;
  h.net = 0xBEEF;
  h.src = 0x12345678;
  h.dst = 1;
  uint8_t fr[kMaxFrame];
  size_t n = frame_seal(k, h, 0x00020005, DIR_UP, pl, 28, fr);
  CHECK_EQ(n, 46u);
  FrameHeader r;
  CHECK(header_read(fr, n, r));
  CHECK_EQ(r.fc_lo, 5);
  ReplayGuard g;
  g.accept(0x00020001);
  uint32_t fc = g.candidate(r.fc_lo);
  CHECK_EQ(fc, 0x00020005u);
  CHECK(g.fresh(fc));
  uint8_t out[kMaxPayload];
  CHECK_EQ(frame_open(k, fr, n, fc, DIR_UP, out), 28);
  Status d;
  CHECK(d.decode(out, 28));
  CHECK_EQ(d.lon_e7, -1060000000);
  CHECK_EQ(d.fence_version, 9);
  g.accept(fc);
  CHECK(!g.fresh(fc));  // replay
  // Wrong direction or a flipped bit fails auth.
  CHECK_EQ(frame_open(k, fr, n, fc, DIR_DOWN, out), -1);
  fr[20] ^= 0x40;
  CHECK_EQ(frame_open(k, fr, n, fc, DIR_UP, out), -1);
  // Counter wrap of the low 16 bits.
  CHECK_EQ(fc_reconstruct(0x0001FFFF, 0x0002), 0x00020002u);
}

TEST(airtime_status_sf8_bw250) {
  CHECK_EQ(lora_airtime_ms(46, 8, 250000), 83u);  // 82.2 ms, rounded up
  CHECK(lora_airtime_ms(46, 9, 500000) <= 83u);
}

static Fence square_fence(float half_m, uint16_t zone_dm = 100) {
  Fence f;
  f.origin_lat = 340000000;
  f.origin_lon = -1060000000;
  f.zone_width_dm = zone_dm;
  f.n_polys = 1;
  Polygon& p = f.poly[0];
  int32_t h = int32_t(half_m * 10);
  p.n = 4;
  int32_t xs[] = {-h, h, h, -h}, ys[] = {-h, -h, h, h};
  for (int i = 0; i < 4; ++i) { p.x_dm[i] = xs[i]; p.y_dm[i] = ys[i]; }
  f.frame.init(f.origin_lat, f.origin_lon);
  f.valid = true;
  return f;
}

TEST(fence_blob_chunks_commit) {
  Fence f = square_fence(100);
  f.active_from = 5000;
  // add an exclusion
  f.n_polys = 2;
  Polygon& e = f.poly[1];
  e.n = 3;
  e.x_dm[0] = 0; e.y_dm[0] = 0; e.x_dm[1] = 200; e.y_dm[1] = 0; e.x_dm[2] = 0; e.y_dm[2] = 200;
  uint8_t blob[kMaxFenceBlob];
  size_t n = fence_encode(f, blob, sizeof blob);
  CHECK_EQ(n, size_t(15 + (9 + 12) + (9 + 8)));
  uint32_t crc = crc32(blob, n);
  FenceAssembler as;
  uint8_t total = uint8_t((n + kChunkData - 1) / kChunkData);
  for (int i = total - 1; i >= 0; --i) {  // out of order on purpose
    FenceChunk c;
    c.version = 7;
    c.idx = uint8_t(i);
    c.total = total;
    c.len = uint8_t(std::min(kChunkData, n - size_t(i) * kChunkData));
    std::memcpy(c.data, blob + size_t(i) * kChunkData, c.len);
    uint8_t w[64];
    size_t wl = c.encode(w);
    FenceChunk d;
    CHECK(d.decode(w, wl));
    as.add(d);
  }
  Fence out;
  FenceCommit bad{7, crc ^ 1};
  CHECK_EQ(as.commit(bad, out), ACK_BAD_CRC);
  FenceCommit good{7, crc};
  CHECK_EQ(as.commit(good, out), ACK_OK);
  CHECK(out.valid);
  CHECK_EQ(out.version, 7);
  CHECK_EQ(out.active_from, 5000u);
  CHECK_EQ(out.n_polys, 2);
  CHECK_EQ(out.poly[1].x_dm[1], 200);
  // A missing chunk is reported, not guessed.
  FenceAssembler as2;
  FenceChunk c0;
  c0.version = 8; c0.idx = 0; c0.total = 2; c0.len = kChunkData;
  as2.add(c0);
  CHECK_EQ(as2.commit(FenceCommit{8, 0}, out), ACK_MISSING_CHUNKS);
  // A zone width below the hard floor is rejected.
  Fence z = square_fence(50, 20);
  n = fence_encode(z, blob, sizeof blob);
  Fence zo;
  CHECK(!fence_decode(blob, n, 1, zo));
}

TEST(fence_evaluate_margin_and_outward) {
  Fence f = square_fence(100);
  FenceEval e = fence_evaluate(f, {0, 0});
  CHECK(e.ok);
  CHECK_NEAR(e.margin_m, 100, 0.01);
  e = fence_evaluate(f, {95, 0});
  CHECK_NEAR(e.margin_m, 5, 0.01);
  CHECK_NEAR(e.outward.x, 1, 1e-3);
  e = fence_evaluate(f, {110, 0});
  CHECK_NEAR(e.margin_m, -10, 0.01);
  CHECK_NEAR(e.outward.x, 1, 1e-3);
  e = fence_evaluate(f, {0, -97});
  CHECK_NEAR(e.outward.y, -1, 1e-3);
  // Exclusion: a 20 m square centred at (50, 0).
  f.n_polys = 2;
  Polygon& x = f.poly[1];
  x.n = 4;
  int32_t xs[] = {400, 600, 600, 400}, ys[] = {-100, -100, 100, 100};
  for (int i = 0; i < 4; ++i) { x.x_dm[i] = xs[i]; x.y_dm[i] = ys[i]; }
  e = fence_evaluate(f, {35, 0});  // 5 m west of the exclusion
  CHECK_NEAR(e.margin_m, 5, 0.01);
  CHECK_NEAR(e.outward.x, 1, 1e-3);  // toward the exclusion
  e = fence_evaluate(f, {45, 0});    // inside it, 5 m deep
  CHECK(e.in_exclusion);
  CHECK_NEAR(e.margin_m, -5, 0.01);
  CHECK_NEAR(e.outward.x, 1, 1e-3);  // deeper in
}

TEST(local_frame_scale) {
  LocalFrame lf;
  lf.init(340000000, -1060000000);
  Vec2 p = lf.to_local(340000000 + 90000, -1060000000);  // 0.009 deg north
  CHECK_NEAR(p.y, 1000.75, 1.0);
  Vec2 q = lf.to_local(340000000, -1060000000 + 100000);
  CHECK_NEAR(q.x, 1111.95 * 0.829, 2.0);
}
