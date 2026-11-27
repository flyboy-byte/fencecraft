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

// Codex audit finding 4: if the Pi isn't draining USB, an event must stay on the collar.
TEST(base_does_not_ack_an_event_it_could_not_queue) {
  static BaseRadio base;
  const uint8_t ranch[16] = {9};
  base.init(5, 1, ranch);
  uint8_t k[16];
  derive_collar_key(ranch, 42, k);
  Aes128 key;
  key.set_key(k);
  int acked = 0, sent = 0;
  uint64_t now = 1000;
  for (uint32_t fc = 1; fc <= 2000; ++fc, now += 5000) {
    FrameHeader h;
    h.type = MT_EVENT;
    h.flags = F_ACK_REQ;
    h.net = 5;
    h.src = 42;
    h.dst = 1;
    uint8_t pl[16] = {0}, fr[kMaxFrame];
    size_t n = frame_seal(key, h, fc, DIR_UP, pl, sizeof pl, fr);
    base.on_rx(fr, n, RxMeta(), now);
    ++sent;
    size_t len = 0;
    if (base.poll_tx(now + 1020, fr, len)) ++acked;
  }
  CHECK(acked > 0);
  CHECK(acked < sent);  // the 64 KB USB buffer filled and ACKs stopped
}
