// The collar app over a scripted HAL: GPS staleness and SAFE behaviour.
#include <cstring>
#include <map>
#include <vector>

#include "op/bytes.hpp"
#include "op/collar.hpp"
#include "test.hpp"

using namespace op;

namespace {

constexpr int32_t LAT0 = 340000000, LON0 = -1060000000;

struct FakeCollarHal : CollarHal, RadioHal, StimHal {
  uint64_t now = 1000, rx_end = 0, tx_end = 0;
  bool gnss = false, dropout = false, moving = true;
  uint64_t on_at = 0, last_fix = 0;
  float x_m = 0, y_m = 0;
  float speed = 0, course = 0;  // what the fix says she is doing (Doppler)
  std::map<uint8_t, std::vector<uint8_t>> nv;

  uint64_t now_ms() override { return now; }
  void gnss_power(bool on) override {
    if (on && !gnss) on_at = now;
    gnss = on;
  }
  bool gnss_poll(GnssFix& f) override {
    if (!gnss || dropout || now - on_at < 3000 || now - last_fix < 1000) return false;
    last_fix = now;
    f = GnssFix();
    f.valid = true;
    f.time_s = 1000000 + uint32_t(now / 1000);
    f.lat_e7 = LAT0 + int32_t(y_m / 0.0111195f);
    f.lon_e7 = LON0 + int32_t(x_m / (0.0111195f * 0.8290f));
    f.hdop = 0.9f;
    f.sats = 10;
    f.speed_mps = speed;
    f.course_deg = course;
    f.at_ms = now;
    return true;
  }
  RadioHal& radio() override { return *this; }
  StimHal& stim() override { return *this; }
  void buzzer(uint16_t) override {}
  uint8_t batt = 90;
  uint8_t battery_pct() override { return batt; }
  uint16_t solar_mv() override { return 0; }
  int8_t temp = 20;
  int8_t temp_c() override { return temp; }
  bool charging() override { return false; }
  bool imu_moved() override { return moving; }
  bool nv_load(uint8_t k, uint8_t* b, size_t n) override {
    auto it = nv.find(k);
    if (it == nv.end() || it->second.size() < n) return false;
    std::memcpy(b, it->second.data(), n);
    return true;
  }
  int fail_key = -1;  // a flash write to this key fails (#102)
  bool nv_save(uint8_t k, const uint8_t* b, size_t n) override {
    if (int(k) == fail_key) return false;
    nv[k].assign(b, b + n);
    return true;
  }
  uint32_t rand32() override { return 12345; }
  std::vector<std::vector<uint8_t>> sent_frames;
  std::vector<uint64_t> sent;  // when each frame went out
  bool send(const uint8_t* frame, size_t len) override {
    sent_frames.emplace_back(frame, frame + len);
    sent.push_back(now);
    tx_end = now + 100;
    return true;
  }
  bool busy() override { return now < tx_end; }
  void listen_after_tx(uint32_t d, uint32_t w) override { rx_end = tx_end + d + w; }
  void extend_rx(uint32_t) override {}
  bool rx_open() override { return now < rx_end; }
  std::vector<std::vector<uint8_t>> rxq;
  int recv(uint8_t* b, size_t max, RxMeta&) override {
    if (rxq.empty()) return 0;
    auto f = rxq.front();
    rxq.erase(rxq.begin());
    size_t n = f.size() < max ? f.size() : max;
    std::memcpy(b, f.data(), n);
    return int(n);
  }
  uint32_t arm_calls = 0;
  void set_arm(bool on) override { if (on) ++arm_calls; }
  void fire_edge() override {}
  uint32_t vcap_mv() override { return 0; }

  // A square fence of the given half size, active now, stored as a collar would have saved it.
  void store_fence(uint8_t key, float half_m, uint16_t version, uint32_t active_from) {
    static Fence f;
    f = Fence();
    f.origin_lat = LAT0;
    f.origin_lon = LON0;
    f.zone_width_dm = 150;
    f.active_from = active_from;
    f.n_polys = 1;
    const int32_t h = int32_t(half_m * 10);
    const int32_t xs[] = {-h, h, h, -h}, ys[] = {-h, -h, h, h};
    f.poly[0].n = 4;
    for (int i = 0; i < 4; ++i) { f.poly[0].x_dm[i] = xs[i]; f.poly[0].y_dm[i] = ys[i]; }
    f.frame.init(LAT0, LON0);
    f.valid = true;
    std::vector<uint8_t> b(8 + kMaxFenceBlob);
    size_t n = fence_encode(f, b.data() + 8, kMaxFenceBlob);
    put_u16(b.data(), version);
    put_u16(b.data() + 2, uint16_t(n));
    put_u32(b.data() + 4, crc32(b.data() + 8, n));
    b.resize(8 + n);
    nv[key] = b;
  }
};

struct Run {
  FakeCollarHal h;
  Collar c;
  uint64_t next = 0;
  int gps_safe_entries = 0;
  bool was_bad = false;
  uint8_t gnss_mode = 0;
  uint64_t gnss_on_ms = 0;  // how long the receiver was powered during go()
  void boot() {
    CollarIdentity id;
    id.id = 7;
    id.gnss_mode = gnss_mode;
    c.boot(&h, id);
    next = h.now;
  }
  void go(uint32_t seconds) {
    for (uint64_t end = h.now + uint64_t(seconds) * 1000; h.now < end; h.now += 10) {
      if (h.gnss) gnss_on_ms += 10;
      if (h.now < next) continue;
      next = c.wake();
      const bool bad = c.safe_reason() & SAFE_GPS_BAD;
      if (bad && !was_bad) ++gps_safe_entries;
      was_bad = bad;
    }
  }
};

// Exercise the encrypted receive path and decode the collar's actual acknowledgement.
void deliver(Run& r, uint8_t type, const uint8_t* payload, size_t len, uint32_t counter) {
  Aes128 key;
  const uint8_t zero[16] = {0};
  key.set_key(zero);
  FrameHeader h;
  h.type = type;
  h.src = 1;
  h.dst = 7;
  uint8_t frame[kMaxFrame];
  const size_t n = frame_seal(key, h, counter, DIR_DOWN, payload, len, frame);
  r.h.rxq.emplace_back(frame, frame + n);
  r.next = r.h.now;
}

Ack last_ack(const Run& r) {
  Aes128 key;
  const uint8_t zero[16] = {0};
  key.set_key(zero);
  for (auto it = r.h.sent_frames.rbegin(); it != r.h.sent_frames.rend(); ++it) {
    FrameHeader h;
    if (!header_read(it->data(), it->size(), h) || h.type != MT_ACK) continue;
    uint8_t payload[kMaxPayload];
    const int n = frame_open(key, it->data(), it->size(), h.fc_lo, DIR_UP, payload);
    Ack ack;
    if (n >= 0 && ack.decode(payload, size_t(n))) return ack;
  }
  CHECK(false);
  return Ack{0, ACK_REJECTED, 0};
}

void deliver_config(Run& r, uint16_t version, uint32_t counter, bool training = true) {
  Config c;
  c.version = version;
  c.training = training;
  uint8_t payload[Config::kLen];
  c.encode(payload);
  deliver(r, MT_CONFIG, payload, sizeof payload, counter);
}

void deliver_fence(Run& r, uint32_t counter) {
  FakeCollarHal source;
  source.store_fence(NV_FENCE, 200, 9, 1000100);
  const auto& record = source.nv[NV_FENCE];
  const size_t len = record.size() - 8;
  const uint8_t total = uint8_t((len + kChunkData - 1) / kChunkData);
  for (uint8_t i = 0; i < total; ++i) {
    FenceChunk chunk;
    chunk.version = 9;
    chunk.idx = i;
    chunk.total = total;
    const size_t offset = size_t(i) * kChunkData;
    chunk.len = uint8_t(len - offset < kChunkData ? len - offset : kChunkData);
    std::memcpy(chunk.data, record.data() + 8 + offset, chunk.len);
    uint8_t payload[kMaxPayload];
    const size_t n = chunk.encode(payload);
    deliver(r, MT_FENCE_CHUNK, payload, n, counter++);
  }
  FenceCommit commit;
  commit.version = 9;
  commit.crc = get_u32(record.data() + 4);
  uint8_t payload[FenceCommit::kLen];
  commit.encode(payload);
  deliver(r, MT_FENCE_COMMIT, payload, sizeof payload, counter);
}

}  // namespace

// gnss_mode 1 (2026-12-04): a cow grazing 35 m inside a line (in today's 3-zone band, not within 2) keeps the GPS off
// most of the time; one walking at the line at 1 m/s (20 s from the warning zone) gets 1 Hz.
TEST(collar_gnss_by_time_to_the_line) {
  static Run today, standing, walking;
  for (Run* r : {&today, &standing, &walking}) {
    r->h.store_fence(NV_FENCE, 100, 1, 0);
    r->h.x_m = 65;  // 35 m from the east edge; zone 15 m
  }
  standing.gnss_mode = walking.gnss_mode = 1;
  walking.h.speed = 1.0f;
  walking.h.course = 90.0f;  // east, at the edge
  for (Run* r : {&today, &standing, &walking}) {
    r->boot();
    r->go(60);  // first fix, fence and heading settle
    r->gnss_on_ms = 0;
  }
  today.go(300);
  standing.go(300);
  walking.go(300);
  CHECK(today.gnss_on_ms > 290000);     // today's rule: on the whole time
  CHECK(standing.gnss_on_ms < 120000);  // by time to the line: a fix every 10 s or so
  CHECK(walking.gnss_on_ms > 290000);   // heading for the line: 1 Hz
  CHECK_EQ(standing.c.safe_reason(), SAFE_NONE);  // fixes often enough that the GPS isn't "lost"
}

// gnss_mode 2 (2026-12-21): lying 25 m inside a line (mode 1 tracks her the whole time) rests the receiver; it is back on
// within seconds of her getting up, and never rests inside the warning zone.
TEST(collar_gnss_rests_while_she_is_still) {
  static Run mode1, lying, in_zone;
  for (Run* r : {&mode1, &lying, &in_zone}) {
    r->h.store_fence(NV_FENCE, 100, 1, 0);
    r->h.x_m = 75;  // zone 15 m
    r->gnss_mode = 2;
  }
  mode1.gnss_mode = 1;
  in_zone.h.x_m = 90;
  for (Run* r : {&mode1, &lying, &in_zone}) {
    r->boot();
    r->go(60);
    r->h.moving = false;
    r->go(120);  // activity settles
    r->gnss_on_ms = 0;
    r->go(1200);
  }
  CHECK(mode1.gnss_on_ms > 1190000);
  CHECK(lying.gnss_on_ms < 120000);
  CHECK(in_zone.gnss_on_ms > 1190000);
  CHECK_EQ(lying.c.safe_reason(), SAFE_NONE);
  while (lying.h.gnss) lying.go(1);
  lying.h.moving = true;
  lying.go(8);
  CHECK(lying.h.gnss);
  lying.gnss_on_ms = 0;
  lying.go(300);
  CHECK(lying.gnss_on_ms > 295000);
  CHECK_EQ(lying.c.safe_reason(), SAFE_NONE);
  CHECK_EQ(lying.gps_safe_entries, mode1.gps_safe_entries);
}

// Found 2026-12-07 with the firmware on a phone's GPS (firmware/web): the fix that ends SAFE (every boot, every bad-GPS
// spell) was judged for GPS power before the cues ran, while the state still said SAFE, so the receiver went off for
// SAFE's 30 s instead of the fix rule's ~10 s (fix_interval_ms: a 1.5 m/s walker must not reach the near zone between
// fixes). A cow 3 zones in at 2 m/s crossed the line unwarned and went straight to ESCAPED.
static uint64_t off_after_first_good_fix(Run& r, float x_m = 50.0f, float speed = 0.0f) {
  // By default she stands 50 m from the edge (zone 15 m: just outside the 3-zone band, so the GPS may sleep ~10 s).
  r.h.x_m = x_m;
  r.h.speed = speed;
  r.h.course = 90.0f;  // toward the east edge, held still so the gap is measured from one place
  r.h.moving = false;
  while (!r.h.gnss) r.go(1);
  while (r.h.gnss) r.go(1);  // first good fix taken, receiver off
  uint64_t off_at = r.h.now;
  while (!r.h.gnss) r.go(1);
  return r.h.now - off_at;
}

TEST(collar_first_fix_after_boot_keeps_the_fix_rule) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 1, 0);
  r.boot();
  CHECK(off_after_first_good_fix(r) <= 11000);
  CHECK(r.c.state() == CueState::IDLE);
}

TEST(collar_first_fix_after_a_gps_dropout_keeps_the_fix_rule) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 1, 0);
  r.h.x_m = 80;  // within 3 zones: 1 Hz, so a dropout is GPS loss
  r.boot();
  r.go(60);
  r.h.dropout = true;
  r.go(180);
  CHECK(r.c.safe_reason() & SAFE_GPS_BAD);
  r.h.dropout = false;
  CHECK(off_after_first_good_fix(r) <= 11000);
  CHECK_EQ(r.c.safe_reason(), SAFE_NONE);
}

// Owner 2026-12-07: the fix schedule assumed a cow walks at most 1.5 m/s; a trotting one (~3 m/s) reached the line
// between fixes. The sleep now uses her own speed from the fix when it is faster.
TEST(collar_fix_gap_follows_her_speed) {
  static Run slow, fast;
  slow.h.store_fence(NV_FENCE, 100, 1, 0);
  fast.h.store_fence(NV_FENCE, 100, 1, 0);
  slow.boot();
  fast.boot();
  const uint64_t gap_slow = off_after_first_good_fix(slow, 25.0f, 0.0f);  // 75 m from the edge: 30 m of room
  const uint64_t gap_fast = off_after_first_good_fix(fast, 25.0f, 3.0f);
  CHECK(gap_slow >= 19000 && gap_slow <= 21000);  // 30 m at 1.5 m/s
  CHECK(gap_fast >= 9000 && gap_fast <= 11000);   // 30 m at 3 m/s
}

// Found by reading the sim's GPS_LOST count: SAFE changed which staleness limit applied, so it flapped.
TEST(collar_gps_dropout_near_fence_is_one_safe_period) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 1, 0);
  r.h.x_m = 80;  // within 3 zones of the edge: 1 Hz
  r.boot();
  r.go(60);
  CHECK_EQ(r.c.safe_reason(), SAFE_NONE);
  r.gps_safe_entries = 0;
  r.h.dropout = true;
  r.go(180);
  CHECK(r.c.safe_reason() & SAFE_GPS_BAD);
  CHECK_EQ(r.gps_safe_entries, 1);
  r.h.dropout = false;
  r.go(60);
  CHECK_EQ(r.c.safe_reason(), SAFE_NONE);
}

TEST(collar_long_fix_interval_is_not_gps_loss) {
  static Run r;
  r.h.store_fence(NV_FENCE, 2000, 1, 0);  // deep inside: periodic fixes
  r.h.moving = false;
  r.boot();
  r.go(60);
  r.gps_safe_entries = 0;
  r.go(2 * 3600);
  CHECK_EQ(r.gps_safe_entries, 0);
}

TEST(collar_fence_switch_with_receiver_off_is_not_gps_loss) {
  static Run r;
  r.h.store_fence(NV_FENCE, 2000, 1, 0);
  r.h.store_fence(NV_FENCE_PENDING, 20, 2, 1000000 + 400);  // the new edge is right next to the animal
  r.boot();
  r.go(60);
  r.gps_safe_entries = 0;
  r.go(600);
  CHECK_EQ(r.c.fence_version(), 2);
  CHECK_EQ(r.gps_safe_entries, 0);
}

// Found by the simulator: 2057 low-battery events in a week from a reading that hovers at the threshold.
TEST(collar_low_battery_does_not_flap) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 1, 0);
  r.h.x_m = 80;  // near the edge, so the collar wakes every second
  r.boot();
  r.go(60);
  r.h.batt = 9;
  r.go(5);
  CHECK(r.c.safe_reason() & SAFE_LOW_BATT);
  const int depth = r.c.event_queue_depth();
  for (int i = 0; i < 20; ++i) {
    r.h.batt = i % 2 ? 9 : 10;
    r.go(2);
    CHECK(r.c.safe_reason() & SAFE_LOW_BATT);
  }
  CHECK_EQ(int(r.c.event_queue_depth()), depth);
  r.h.batt = 13;
  r.go(60);  // in SAFE it only wakes every 30 s
  CHECK(!(r.c.safe_reason() & SAFE_LOW_BATT));
}

// Codex #90 F1: a reading the board couldn't take never ends low battery or over-temperature.
TEST(collar_unknown_reading_keeps_protection) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 1, 0);
  r.h.x_m = 80;
  r.boot();
  r.go(60);
  r.h.batt = 9;
  r.h.temp = 70;
  r.go(5);
  CHECK(r.c.safe_reason() & SAFE_LOW_BATT);
  CHECK(r.c.safe_reason() & SAFE_OVERTEMP);
  r.h.batt = BATT_UNKNOWN;
  r.h.temp = TEMP_UNKNOWN;
  r.go(120);
  CHECK(r.c.safe_reason() & SAFE_LOW_BATT);
  CHECK(r.c.safe_reason() & SAFE_OVERTEMP);
  r.h.batt = 50;
  r.h.temp = 25;
  r.go(60);
  CHECK(!(r.c.safe_reason() & (SAFE_LOW_BATT | SAFE_OVERTEMP)));
}

// Codex audit finding 3: a reboot across the activation time still switches to the staged fence.
TEST(collar_reboot_after_activation_time_switches_fence) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 1, 0);
  r.h.store_fence(NV_FENCE_PENDING, 80, 2, 1000000 + 300);
  r.h.now = 600000;  // powered up well after the switch time
  r.boot();
  CHECK_EQ(r.c.fence_version(), 1);  // no clock yet
  r.go(30);
  CHECK_EQ(r.c.fence_version(), 2);
  CHECK(!r.c.fence_pending());
}

// #106 Off fence: the owner drops her fence (trailer, barn, vet). She goes quiet in the no-fence safe state, it stays
// dropped through a reboot, and a new fence puts her back on.
TEST(collar_fence_off_drops_the_fence_and_survives_a_reboot) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 4, 0);
  r.h.store_fence(NV_FENCE_PENDING, 80, 5, 1000000 + 100000);
  r.boot();
  r.go(10);
  CHECK_EQ(r.c.fence_version(), 4);
  CHECK(r.c.fence_pending());
  Aes128 key;
  const uint8_t zero[16] = {0};
  key.set_key(zero);
  uint8_t pl[2], fr[kMaxFrame];
  put_u16(pl, 0);
  FrameHeader h;
  h.type = MT_FENCE_OFF;
  h.net = 0;
  h.src = 1;
  h.dst = 7;
  size_t n = frame_seal(key, h, 200, DIR_DOWN, pl, sizeof pl, fr);
  r.h.rxq.push_back(std::vector<uint8_t>(fr, fr + n));
  r.go(5);
  CHECK_EQ(r.c.fence_version(), 0);
  CHECK(!r.c.fence_pending());
  CHECK(r.c.safe_reason() & SAFE_NO_FENCE);
  r.c = Collar();
  r.boot();
  r.go(10);
  CHECK_EQ(r.c.fence_version(), 0);  // still off after a reset
  CHECK(r.c.safe_reason() & SAFE_NO_FENCE);
}

// Codex #102: Off is confirmed only once it is on flash. A failed save keeps the collar off in memory, flags it in
// STATUS, and the base's next Off saves it; a reboot after that stays off.
TEST(collar_fence_off_is_confirmed_only_once_saved) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 4, 0);
  r.boot();
  r.go(10);
  CHECK_EQ(r.c.fence_version(), 4);
  Aes128 key;
  const uint8_t zero[16] = {0};
  key.set_key(zero);
  auto off = [&](uint32_t fc) {
    uint8_t pl[2], fr[kMaxFrame];
    put_u16(pl, 0);
    FrameHeader h;
    h.type = MT_FENCE_OFF;
    h.net = 0;
    h.src = 1;
    h.dst = 7;
    size_t n = frame_seal(key, h, fc, DIR_DOWN, pl, sizeof pl, fr);
    r.h.rxq.push_back(std::vector<uint8_t>(fr, fr + n));
  };
  r.h.fail_key = NV_FENCE;
  off(200);
  r.go(5);
  CHECK_EQ(r.c.fence_version(), 0);  // off in memory at once
  CHECK(r.c.status_flags(r.h.now) & SF_OFF_UNSAVED);
  r.h.fail_key = -1;
  off(201);  // the base sends it again: this time it saves
  r.go(5);
  CHECK(!(r.c.status_flags(r.h.now) & SF_OFF_UNSAVED));
  r.c = Collar();
  r.boot();
  r.go(10);
  CHECK_EQ(r.c.fence_version(), 0);  // still off after a reboot
}

// Codex audit finding 5: a rebooted collar must not accept a replayed old downlink.
TEST(collar_reboot_rejects_replayed_downlink) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 1, 0);
  r.boot();
  r.go(10);
  Aes128 key;
  const uint8_t zero[16] = {0};  // the test collar's key
  key.set_key(zero);
  auto config_frame = [&](uint16_t version, uint32_t fc) {
    Config c;
    c.version = version;
    uint8_t pl[Config::kLen], fr[kMaxFrame];
    c.encode(pl);
    FrameHeader h;
    h.type = MT_CONFIG;
    h.net = 0;
    h.src = 1;
    h.dst = 7;
    size_t n = frame_seal(key, h, fc, DIR_DOWN, pl, sizeof pl, fr);
    return std::vector<uint8_t>(fr, fr + n);
  };
  auto old = config_frame(2, 100);
  r.h.rxq.push_back(old);
  r.h.rxq.push_back(config_frame(3, 101));
  r.go(5);
  CHECK_EQ(r.c.config().version, 3);
  r.c = Collar();
  r.boot();
  r.go(5);
  r.h.rxq.push_back(old);
  r.go(5);
  CHECK_EQ(r.c.config().version, 3);
}

// F11: the STATUS says when the rolling 24 h pulse cap is used up, and stops saying it once it frees.
TEST(collar_reports_a_spent_pulse_budget) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 1, 0);
  PulseHistory hist;
  for (int i = 0; i < limits::PULSE_MAX_PER_DAY; ++i) hist.add(1000000 + 60 * uint32_t(i));
  r.h.nv_save(NV_PULSES, reinterpret_cast<const uint8_t*>(&hist), sizeof hist);
  r.boot();
  r.go(10);
  CHECK(r.c.status_flags(r.h.now) & SF_PULSE_SPENT);
  r.h.now += uint64_t(limits::PULSE_WINDOW_S) * 1000;  // a day on: the oldest have aged out
  r.go(10);
  CHECK(!(r.c.status_flags(r.h.now) & SF_PULSE_SPENT));
}

// A move-mode setting ends by itself: the collar never depends on a "back to normal" getting through.
TEST(collar_temporary_config_expires) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 1, 0);
  r.boot();
  r.go(10);
  Aes128 key;
  const uint8_t zero[16] = {0};
  key.set_key(zero);
  Config c;
  c.version = 9;
  c.report_interval_min = 2;
  c.ttl_q = 1;
  uint8_t pl[Config::kLen], fr[kMaxFrame];
  c.encode(pl);
  FrameHeader h;
  h.type = MT_CONFIG;
  h.net = 0;
  h.src = 1;
  h.dst = 7;
  size_t n = frame_seal(key, h, 200, DIR_DOWN, pl, sizeof pl, fr);
  r.h.rxq.push_back(std::vector<uint8_t>(fr, fr + n));
  r.go(5);
  CHECK_EQ(int(r.c.config().report_interval_min), 2);
  r.go(1000);
  CHECK_EQ(int(r.c.config().report_interval_min), 10);
}

// Found by the reboot scenario: a reset used to lose every alert not yet ACKed.
TEST(collar_unsent_alerts_survive_a_reset) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 1, 0);
  r.boot();
  r.go(30);  // BOOT and FENCE events queue; nothing ever ACKs them here
  const int before = r.c.event_queue_depth();
  CHECK(before >= 1);
  r.c = Collar();
  r.boot();
  CHECK_EQ(int(r.c.event_queue_depth()), before + 1);  // the old ones plus this boot's
}

// O34 (2026-12-05): events queued before the first fix used to keep time 0, and the base stamped them when it heard
// them. The first fix now dates the ones not yet on the air from their uptime.
TEST(collar_dates_events_queued_before_the_first_fix) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 1, 0);
  r.h.dropout = true;  // no fix for a while: BOOT goes on the air undated
  r.boot();
  r.go(20);
  r.h.batt = 9;  // LOW_BATT queues while there is still no clock
  r.go(5);
  const uint64_t low_at_s = r.h.now / 1000;
  r.go(20);  // still no fix: 20 s pass before the clock arrives
  r.h.dropout = false;
  r.go(10);
  const EventQueue& q = r.c.events();
  int dated = 0;
  for (uint8_t k = 0; k < q.n; ++k) {
    const Event& e = q.e[(q.head + k) % EventQueue::kCap];
    if (e.code == EV_LOW_BATT) {
      CHECK(e.time_s != 0);
      CHECK(e.time_s + 6 >= 1000000 + uint32_t(low_at_s) && e.time_s <= 1000000 + uint32_t(low_at_s));
      ++dated;  // dated to when it happened (within the 5 s it was queued in), not to the fix 30 s later
    }
    if (k == 0 && e.code == EV_BOOT) CHECK_EQ(e.time_s, 0u);  // on the air before the fix: a resend must match
  }
  CHECK_EQ(dated, 1);
}

// Found on the live demo (2026-11-28): after a reboot the first STATUS says SAFE (no fix yet), and the base showed
// "Check collar" for a whole report interval. The collar now reports again within a minute once SAFE clears.
TEST(collar_reports_soon_after_leaving_safe) {
  Run r;
  r.h.store_fence(NV_FENCE, 200, 1, 0);
  r.h.dropout = true;  // no fix at boot
  r.boot();
  r.go(120);
  CHECK(r.c.state() == CueState::SAFE);
  CHECK(!r.h.sent.empty());  // the boot STATUS (and BOOT event) went out while SAFE
  const size_t before = r.h.sent.size();
  r.h.dropout = false;
  uint64_t ok_at = 0;  // the GNSS may be off until its next scheduled try: find when SAFE clears
  for (int i = 0; i < 900 && !ok_at; ++i) {
    r.go(1);
    if (r.c.state() != CueState::SAFE) ok_at = r.h.now;
  }
  CHECK(ok_at != 0);
  r.go(90);
  bool soon = false;
  for (size_t i = before; i < r.h.sent.size(); ++i)
    if (r.h.sent[i] >= ok_at && r.h.sent[i] < ok_at + 75000) soon = true;
  CHECK(soon);
}

// A moving fence (has_outer): through the moving line she is not escaped; the outer ring holds her, and she goes back
// to the moving line once 5 m inside it. Through the outer ring is a real escape.
TEST(collar_moving_fence_holds_her_on_the_outer_ring) {
  static Run r;
  static Fence f;
  f = Fence();
  f.origin_lat = LAT0;
  f.origin_lon = LON0;
  f.zone_width_dm = 150;
  f.n_polys = 1;
  f.has_outer = true;
  const int32_t half[] = {500, 3000};  // moving ring 50 m, outer ring 300 m (dm)
  for (int k = 0; k < 2; ++k) {
    const int32_t h = half[k], xs[] = {-h, h, h, -h}, ys[] = {-h, -h, h, h};
    f.poly[k].n = 4;
    for (int i = 0; i < 4; ++i) { f.poly[k].x_dm[i] = xs[i]; f.poly[k].y_dm[i] = ys[i]; }
  }
  f.frame.init(LAT0, LON0);
  f.valid = true;
  std::vector<uint8_t> b(8 + kMaxFenceBlob);
  const size_t n = fence_encode(f, b.data() + 8, kMaxFenceBlob);
  static Fence back;
  CHECK(fence_decode(b.data() + 8, n, 1, back));
  CHECK(back.has_outer);
  CHECK_EQ(back.n_polys, 1);
  put_u16(b.data(), 1);
  put_u16(b.data() + 2, uint16_t(n));
  put_u32(b.data() + 4, crc32(b.data() + 8, n));
  b.resize(8 + n);
  r.h.nv[NV_FENCE] = b;
  r.boot();
  r.go(60);
  CHECK(!r.c.on_outer());

  r.h.x_m = 140;  // 90 m past the moving ring, well inside the outer one
  r.go(120);
  CHECK(r.c.on_outer());
  CHECK(r.c.state() == CueState::IDLE);
  CHECK(r.c.last_eval().margin_m > 100);
  CHECK_EQ(r.c.pulses_total(), 0u);

  r.h.x_m = 0;  // walked back in
  r.go(120);
  CHECK(!r.c.on_outer());

  r.h.x_m = 140;
  r.go(120);
  r.h.x_m = 400;  // and out through the outer ring
  r.go(120);
  CHECK(r.c.state() == CueState::ESCAPED);
}

// Persistent commands must survive reboot before ACK_OK can release the base's copy.
TEST(collar_config_flash_failure_is_rejected_and_retry_survives_reboot) {
  static Run r;
  r.boot();
  r.go(10);
  r.h.fail_key = NV_CONFIG;
  deliver_config(r, 9, 100);
  r.go(5);
  CHECK_EQ(last_ack(r).status, ACK_REJECTED);
  CHECK_EQ(r.c.config().version, Config().version);
  r.h.fail_key = -1;
  deliver_config(r, 9, 101);
  r.go(5);
  CHECK_EQ(last_ack(r).status, ACK_OK);
  r.c = Collar();
  r.boot();
  CHECK_EQ(r.c.config().version, 9);
  CHECK(r.c.config().training);
}

TEST(collar_pending_fence_flash_failure_is_rejected_and_retry_survives_reboot) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 4, 0);
  r.boot();
  r.go(10);
  r.h.fail_key = NV_FENCE_PENDING;
  deliver_fence(r, 100);
  r.go(5);
  CHECK_EQ(last_ack(r).status, ACK_REJECTED);
  CHECK(!r.c.fence_pending());
  r.h.fail_key = -1;
  deliver_fence(r, 200);
  r.go(5);
  CHECK_EQ(last_ack(r).status, ACK_OK);
  CHECK(r.c.fence_pending());
  r.c = Collar();
  r.boot();
  r.go(110);
  CHECK_EQ(r.c.fence_version(), 9);
}

TEST(collar_activation_flash_failure_keeps_the_stored_pending_fence) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 4, 0);
  r.h.store_fence(NV_FENCE_PENDING, 200, 9, 1000015);
  r.boot();
  r.h.fail_key = NV_FENCE;
  r.go(30);
  CHECK_EQ(r.c.fence_version(), 4);
  CHECK(r.c.fence_pending());
  r.c = Collar();
  r.boot();
  r.go(5);
  CHECK(r.c.fence_pending());
  r.h.fail_key = -1;
  r.go(5);
  CHECK_EQ(r.c.fence_version(), 9);
  CHECK(!r.c.fence_pending());
  r.c = Collar();
  r.boot();
  r.go(5);
  CHECK_EQ(r.c.fence_version(), 9);
}

TEST(collar_counter_flash_failure_does_not_apply_a_replayable_command) {
  static Run r;
  r.boot();
  r.go(10);
  deliver_config(r, 2, 100, false);
  r.go(5);
  r.h.fail_key = NV_BASE_FC;
  deliver_config(r, 3, 101);
  r.go(5);
  CHECK_EQ(r.c.config().version, 2);
  r.h.fail_key = -1;
  deliver_config(r, 4, 102, false);
  r.go(5);
  CHECK_EQ(r.c.config().version, 4);
  r.c = Collar();
  r.boot();
  deliver_config(r, 3, 101);
  r.go(5);
  CHECK_EQ(r.c.config().version, 4);
}

TEST(collar_uplink_counter_flash_failure_stops_unreserved_transmissions) {
  static Run r;
  r.h.fail_key = NV_FC;
  r.boot();
  r.go(60);
  CHECK(r.h.sent_frames.empty());
  r.h.fail_key = -1;
  r.next = r.h.now;
  r.go(30);
  CHECK(!r.h.sent_frames.empty());
  CHECK(r.h.nv.count(NV_FC));

  // Repeated ACKs use up the remainder of the current counter block.
  r.h.fail_key = NV_FC;
  for (uint32_t i = 0; i < 24; ++i) {
    deliver_config(r, uint16_t(10 + i), 100 + i);
    r.go(2);
  }
  const size_t stopped = r.h.sent_frames.size();
  const uint32_t next_counter = r.c.frame_counter();
  CHECK_EQ(next_counter % 16, 0u);
  r.next = r.h.now;
  r.go(30);
  CHECK_EQ(r.h.sent_frames.size(), stopped);

  r.h.fail_key = -1;
  r.next = r.h.now;
  r.go(30);
  CHECK(r.h.sent_frames.size() > stopped);
  if (r.h.nv.count(NV_FC)) CHECK_EQ(get_u32(r.h.nv[NV_FC].data()), next_counter);
  const uint32_t after_recovery = r.c.frame_counter();
  r.c = Collar();
  r.boot();
  CHECK(r.c.frame_counter() > after_recovery);
}

TEST(collar_exhausted_uplink_counter_never_wraps) {
  static Run r;
  uint8_t saved[4];
  put_u32(saved, 0xFFFFFFF0u);
  r.h.nv_save(NV_FC, saved, sizeof saved);
  r.boot();
  r.go(60);
  CHECK(r.h.sent_frames.empty());
  CHECK_EQ(get_u32(r.h.nv[NV_FC].data()), 0xFFFFFFF0u);
}


TEST(collar_unknown_battery_keeps_existing_pulse_battery_guard) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 1, 0);
  r.h.batt = limits::BATT_PULSE_MIN_PCT - 1;
  r.h.speed = 0.4f;
  r.h.course = 90;
  r.boot();
  for (int i = 0; i < 30; ++i) {
    r.h.x_m = 75.0f + i * 0.4f;
    r.go(1);
  }
  CHECK_EQ(r.h.arm_calls, 0u);
  CHECK(r.c.status_flags(r.h.now) & SF_LOW_BATT);
  r.h.batt = BATT_UNKNOWN;
  for (int i = 30; i < 60; ++i) {
    r.h.x_m = 75.0f + i * 0.4f;
    r.go(1);
  }
  CHECK_EQ(r.h.arm_calls, 0u);  // a missing reading is not battery recovery
  CHECK(r.c.status_flags(r.h.now) & SF_LOW_BATT);
  r.h.batt = 50;
  r.go(5);
  CHECK(!(r.c.status_flags(r.h.now) & SF_LOW_BATT));
}

TEST(collar_valid_battery_recovery_restores_pulse_permission) {
  static Run r;
  r.h.store_fence(NV_FENCE, 100, 1, 0);
  r.h.batt = limits::BATT_PULSE_MIN_PCT - 1;
  r.h.speed = 0.4f;
  r.h.course = 90;
  r.boot();
  for (int i = 0; i < 60; ++i) {
    if (i == 30) r.h.batt = 50;
    r.h.x_m = 75.0f + i * 0.4f;
    r.go(1);
    if (i == 29) CHECK_EQ(r.h.arm_calls, 0u);
  }
  CHECK(r.h.arm_calls > 0);
  CHECK(!(r.c.status_flags(r.h.now) & SF_LOW_BATT));
}
