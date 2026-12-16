// Base radio mode: large fences must reach a collar through the USB link and short downlink windows.
#include <cstring>
#include <set>
#include <vector>

#include "op/base_radio.hpp"
#include "op/bytes.hpp"
#include "op/geofence.hpp"
#include "test.hpp"

using namespace op;

TEST(base_max_size_fence_reaches_the_collar_across_windows) {
  static BaseRadio base;
  const uint8_t ranch[16] = {1, 2, 3};
  base.init(5, 1, ranch);
  const uint32_t id = 42;
  // The largest fence download: every chunk full, plus the commit.
  const int frames = kMaxChunks + 1;
  CHECK(frames <= BaseRadio::kMaxGroupFrames);
  std::vector<uint8_t> m = {USB_DOWNLINK, 0, 0, 0, 0, DG_FENCE, 3, 0, uint8_t(frames)};
  put_u32(m.data() + 1, id);
  for (int i = 0; i < frames; ++i) {
    const bool commit = i == frames - 1;
    const uint8_t len = commit ? 8 : uint8_t(4 + kChunkData);
    m.push_back(commit ? MT_FENCE_COMMIT : MT_FENCE_CHUNK);
    m.push_back(len);
    for (int k = 0; k < len; ++k) m.push_back(uint8_t(k == 0 ? i : 0));
  }
  std::vector<uint8_t> wire(m.size() + m.size() / 254 + 8);
  size_t w = usb_encode(m.data(), m.size(), wire.data());
  CHECK(w > 0);
  base.usb_feed(wire.data(), w);

  uint8_t k[16];
  derive_collar_key(ranch, id, k);
  Aes128 key;
  key.set_key(k);
  std::set<int> got;
  uint64_t now = 1000;
  uint32_t up_fc = 16, down_fc = 0;
  for (int window = 0; window < 6; ++window, now += 600000) {
    FrameHeader h;
    h.type = MT_STATUS;
    h.net = 5;
    h.src = id;
    h.dst = 1;
    uint8_t pl[28] = {0}, fr[kMaxFrame];
    size_t n = frame_seal(key, h, ++up_fc, DIR_UP, pl, sizeof pl, fr);
    base.on_rx(fr, n, RxMeta(), now);
    uint64_t t = now + 1020;
    int sent = 0;
    size_t len = 0;
    while (base.poll_tx(t, fr, len)) {
      FrameHeader d;
      CHECK(header_read(fr, len, d));
      uint8_t out[kMaxPayload];
      ReplayGuard g;
      g.accept(down_fc);
      uint32_t fc = down_fc ? g.candidate(d.fc_lo) : d.fc_lo;
      CHECK(frame_open(key, fr, len, fc, DIR_DOWN, out) >= 0);
      down_fc = fc;
      got.insert(out[0]);
      ++sent;
      t += 90;
      if (!(d.flags & F_MORE)) break;
    }
    CHECK(sent <= BaseRadio::kMaxBurst);
  }
  CHECK_EQ(int(got.size()), frames);
}

namespace {
const uint8_t kRanch[16] = {9, 8, 7};

struct Sender {  // a collar's uplink side
  Aes128 key;
  uint32_t id;
  explicit Sender(uint32_t cid) : id(cid) {
    uint8_t k[16];
    derive_collar_key(kRanch, cid, k);
    key.set_key(k);
  }
  size_t frame(uint8_t type, uint8_t flags, uint32_t fc, uint16_t seq, uint8_t* fr) {
    FrameHeader h;
    h.type = type;
    h.flags = flags;
    h.net = 5;
    h.src = id;
    h.dst = 1;
    uint8_t pl[16] = {0};
    put_u16(pl + 6, seq);
    return frame_seal(key, h, fc, DIR_UP, pl, type == MT_EVENT ? 16 : 16, fr);
  }
};

void usb_send(BaseRadio& b, const std::vector<uint8_t>& m) {
  std::vector<uint8_t> w(m.size() + m.size() / 254 + 8);
  size_t n = usb_encode(m.data(), m.size(), w.data());
  b.usb_feed(w.data(), n);
}

void stored(BaseRadio& b, uint32_t id, uint16_t seq) {
  std::vector<uint8_t> m = {USB_EVENT_STORED, 0, 0, 0, 0, 0, 0};
  put_u32(m.data() + 1, id);
  put_u16(m.data() + 5, seq);
  usb_send(b, m);
}

int acks_in_window(BaseRadio& b, uint64_t uplink_end) {
  uint8_t fr[kMaxFrame];
  size_t len = 0;
  int n = 0;
  for (uint64_t t = uplink_end + 1020; t < uplink_end + 1500; t += 10)
    if (b.poll_tx(t, fr, len)) ++n;
  return n;
}
}  // namespace

// Codex audit finding 4: the collar keeps an event until the Pi has stored it.
TEST(base_acks_an_event_only_after_the_pi_stored_it) {
  static BaseRadio base;
  base.init(5, 1, kRanch);
  Sender s(42);
  uint8_t fr[kMaxFrame];
  uint64_t now = 1000;
  base.on_rx(fr, s.frame(MT_EVENT, F_ACK_REQ, 1, 7, fr), RxMeta(), now);
  CHECK_EQ(acks_in_window(base, now), 0);  // no confirmation: no ACK
  now += 10000;
  base.on_rx(fr, s.frame(MT_EVENT, F_ACK_REQ, 2, 7, fr), RxMeta(), now);
  stored(base, 42, 6);  // wrong event
  CHECK_EQ(acks_in_window(base, now), 0);
  now += 10000;
  base.on_rx(fr, s.frame(MT_EVENT, F_ACK_REQ, 3, 7, fr), RxMeta(), now);
  stored(base, 42, 7);
  CHECK_EQ(acks_in_window(base, now), 1);
}

// A slow disk on the Pi: the confirmation misses the window, so the ACK goes out after the collar's next uplink.
TEST(base_sends_a_late_confirmation_in_the_next_window) {
  static BaseRadio base;
  base.init(5, 1, kRanch);
  Sender s(42);
  uint8_t fr[kMaxFrame];
  base.on_rx(fr, s.frame(MT_EVENT, F_ACK_REQ, 1, 7, fr), RxMeta(), 1000);
  CHECK_EQ(acks_in_window(base, 1000), 0);
  stored(base, 42, 7);  // too late for that window
  CHECK_EQ(acks_in_window(base, 3000), 0);
  base.on_rx(fr, s.frame(MT_STATUS, 0, 2, 0, fr), RxMeta(), 20000);
  CHECK_EQ(acks_in_window(base, 20000), 1);
}

// Codex audit finding 5: a restarted radio still hears collars whose counter is past 65535, and with the Pi's saved
// state it rejects a replay and never reuses a downlink counter.
TEST(base_restart_recovers_counters) {
  static BaseRadio base;
  base.init(5, 1, kRanch);
  Sender s(42);
  uint8_t fr[kMaxFrame], old[kMaxFrame];
  size_t old_n = s.frame(MT_STATUS, 0, 70000, 0, old);
  base.on_rx(old, old_n, RxMeta(), 1000);
  CHECK_EQ(base.rx_ok(), 1u);
  // Restart with no saved state: found by searching the high counter word.
  base = BaseRadio();
  base.init(5, 1, kRanch);
  base.on_rx(fr, s.frame(MT_STATUS, 0, 70100, 0, fr), RxMeta(), 2000);
  CHECK_EQ(base.rx_ok(), 1u);
  CHECK_EQ(base.resyncs(), 1u);
  // Restart with the Pi's state: an old frame is a replay.
  base = BaseRadio();
  base.init(5, 1, kRanch);
  std::vector<uint8_t> m = {USB_RESTORE, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0};
  put_u32(m.data() + 1, 5000);
  put_u32(m.data() + 6, 42);
  put_u32(m.data() + 10, 70100);
  usb_send(base, m);
  base.on_rx(old, old_n, RxMeta(), 3000);
  CHECK_EQ(base.rx_ok(), 0u);
  CHECK_EQ(base.rx_replay(), 1u);
  CHECK(base.frame_counter() >= 5000u);
  base.on_rx(fr, s.frame(MT_STATUS, 0, 70101, 0, fr), RxMeta(), 4000);
  CHECK_EQ(base.rx_ok(), 1u);
}

// F22: no downlink at or past the end of the counter range the Pi reserved.
TEST(base_stops_at_its_counter_ceiling) {
  static BaseRadio base;
  base.init(5, 1, kRanch);
  std::vector<uint8_t> m = {USB_RESTORE, 0, 0, 0, 0, 0, 0, 0, 0, 0};
  put_u32(m.data() + 1, 100);
  put_u32(m.data() + 6, 100);  // nothing left
  usb_send(base, m);
  std::vector<uint8_t> d = {USB_DOWNLINK, 42, 0, 0, 0, DG_CONFIG, 3, 0, 1, MT_CONFIG, 1, 0};
  usb_send(base, d);
  Sender s(42);
  uint8_t fr[kMaxFrame], out[kMaxFrame];
  base.on_rx(fr, s.frame(MT_STATUS, 0, 5, 0, fr), RxMeta(), 1000);
  size_t len = 0;
  CHECK(!base.poll_tx(2100, out, len));
  CHECK_EQ(base.tx_count(), 0u);
}

TEST(base_shares_one_copy_of_a_herd_fence_and_fits_an_nrf52840) {
  CHECK(sizeof(BaseRadio) < 120 * 1024);
  static BaseRadio base;
  base.init(5, 1, kRanch);
  std::vector<uint8_t> m = {USB_DOWNLINK, 0, 0, 0, 0, DG_FENCE, 3, 0, 2, MT_FENCE_CHUNK, 4, 1, 2, 3, 4,
                            MT_FENCE_COMMIT, 2, 9, 9};
  for (uint32_t id = 1; id <= 300; ++id) {  // a whole herd on one fence
    put_u32(m.data() + 1, id);
    usb_send(base, m);
  }
  // Nine more distinct contents: one slot holds the herd fence, so seven fit and two are refused.
  uint8_t out[1024];
  base.usb_take(out, sizeof out);
  int full = 0;
  for (int k = 0; k < 9; ++k) {
    m[11] = uint8_t(k + 10);
    put_u32(m.data() + 1, 1000 + uint32_t(k));
    usb_send(base, m);
    size_t n = base.usb_take(out, sizeof out);
    if (n) ++full;
  }
  CHECK_EQ(full, 2);
}

TEST(base_frames_that_fail_authentication_take_no_collar_slot) {
  // Codex audit R2 (2026-12-02): bad tags from many source ids used to fill the table, locking real collars out.
  static BaseRadio b;
  b.init(5, 1, kRanch);
  const uint8_t other[16] = {1, 1, 1};
  uint8_t fr[kMaxFrame];
  for (uint32_t id = 100; id < 100 + uint32_t(BaseRadio::kMaxCollars); ++id) {
    uint8_t k[16];
    derive_collar_key(other, id, k);  // the wrong ranch: never authenticates here
    Sender s(id);
    s.key.set_key(k);
    b.on_rx(fr, s.frame(MT_STATUS, 0, 16, 1, fr), RxMeta(), 1000);
  }
  CHECK_EQ(int(b.rx_ok()), 0);
  Sender real(42);
  b.on_rx(fr, real.frame(MT_STATUS, 0, 16, 1, fr), RxMeta(), 2000);
  CHECK_EQ(int(b.rx_ok()), 1);
}

// Codex #92 F1: the agent sets the time once at connect; uplink and status stamps must keep advancing on the
// radio's own clock, not stay at the connect time.
TEST(base_time_advances_between_syncs) {
  static BaseRadio base;
  const uint8_t ranch[16] = {7};
  base.init(5, 1, ranch);
  uint8_t out[256];
  size_t len = 0;
  base.poll_tx(3'000, out, len);
  while (base.usb_take(out, sizeof out)) {}
  base.set_time(1'700'000'000);
  base.poll_tx(5'000, out, len);   // anchors here
  base.poll_tx(65'000, out, len);  // one minute later on the radio clock
  CHECK(base.utc_now() == 1'700'000'060u);
  base.emit_status();
  UsbDeframer d;
  uint32_t stamp = 0;
  while (size_t n = base.usb_take(out, sizeof out))
    for (size_t i = 0; i < n; ++i)
      if (d.feed(out[i]) && d.data()[0] == USB_BASE_STATUS) stamp = get_u32(d.data() + 1);
  CHECK(stamp == 1'700'000'060u);
}

// A future fixed relay can deliver the same authenticated inner frame after the direct copy.
TEST(base_duplicate_path_does_not_reopen_the_event_ack_window) {
  static BaseRadio base;
  base.init(5, 1, kRanch);
  Sender sender(42);
  uint8_t frame[kMaxFrame];
  const size_t len = sender.frame(MT_EVENT, F_ACK_REQ, 1, 7, frame);

  base.on_rx(frame, len, RxMeta(), 1000);
  base.on_rx(frame, len, RxMeta(), 1250);  // Same counter through a slower path.
  CHECK_EQ(base.rx_ok(), 1u);
  CHECK_EQ(base.rx_replay(), 1u);
  CHECK_EQ(base.next_tx_at(), 0u);  // Persistence has yet to confirm the event.

  stored(base, 42, 7);
  CHECK_EQ(base.next_tx_at(), 2020u);  // The collar listens after the original radio contact.
  CHECK_EQ(acks_in_window(base, 1000), 1);

  base.on_rx(frame, len, RxMeta(), 5000);  // Old alternate-path copy cannot create a second ACK.
  CHECK_EQ(base.next_tx_at(), 0u);

  const size_t retry_len = sender.frame(MT_EVENT, F_ACK_REQ, 2, 7, frame);
  base.on_rx(frame, retry_len, RxMeta(), 6000);  // A genuine retry has a new radio counter.
  CHECK_EQ(base.next_tx_at(), 0u);
  stored(base, 42, 7);
  CHECK_EQ(base.next_tx_at(), 7020u);
  CHECK_EQ(acks_in_window(base, 6000), 1);
}
