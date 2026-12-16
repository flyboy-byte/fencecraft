// The agent with op::BaseRadio in the same process, as a single-chip base would run them: a collar's event is ACKed
// on air only after it is in flash; counters and downlinks come back after either side restarts.
#include <memory>

#include "helpers.hpp"
#include "test.hpp"

using namespace opb;
using th::Bytes;

namespace {

constexpr uint16_t kNet = 0x4F50;
constexpr uint32_t kBaseId = 1, kCollar = 77;
const uint8_t kRanch[16] = {0x10, 0x20, 0x30, 0x40, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16};
const uint8_t kId[16] = {0xB2};

StoreLayout layout() {
  StoreLayout l;
  l.ckpt_sectors = 12;
  l.keep_sectors = 8;
  l.routine_sectors = 8;
  return l;
}

// A collar on the air: seals uplinks with its key and opens the base's downlinks.
struct Collar {
  uint32_t id = kCollar, fc = 100, down_last = 0;
  bool down_seen = false;
  op::Aes128 key;
  Collar() {
    uint8_t k[16];
    op::derive_collar_key(kRanch, id, k);
    key.set_key(k);
  }
  size_t seal(uint8_t type, uint8_t flags, const Bytes& payload, uint8_t* out, uint32_t use_fc = 0) {
    op::FrameHeader h;
    h.type = type;
    h.flags = flags;
    h.net = kNet;
    h.src = id;
    h.dst = kBaseId;
    return op::frame_seal(key, h, use_fc ? use_fc : ++fc, op::DIR_UP, payload.data(), payload.size(), out);
  }
  // Every downlink frame the base sends in this window, opened.
  std::vector<std::pair<uint8_t, Bytes>> listen(op::BaseRadio& base, uint64_t at) {
    std::vector<std::pair<uint8_t, Bytes>> got;
    uint8_t fr[op::kMaxFrame];
    size_t len = 0;
    while (base.poll_tx(at, fr, len)) {
      op::FrameHeader h;
      if (!op::header_read(fr, len, h) || h.dst != id) continue;
      op::ReplayGuard g;
      if (down_seen) g.accept(down_last);
      const uint32_t c = g.candidate(h.fc_lo);
      uint8_t pl[op::kMaxPayload];
      const int n = op::frame_open(key, fr, len, c, op::DIR_DOWN, pl);
      if (n < 0) continue;
      down_last = c;
      down_seen = true;
      got.emplace_back(h.type, Bytes(pl, pl + n));
    }
    return got;
  }
};

// Radio -> agent: what op::BaseRadio queued for its USB link.
void pump(op::BaseRadio& base, Agent& agent, uint32_t utc) {
  uint8_t buf[2048];
  while (size_t n = base.usb_take(buf, sizeof buf)) agent.radio_bytes(buf, n, utc);
}

bool acked_event(const std::vector<std::pair<uint8_t, Bytes>>& frames, uint16_t seq) {
  for (auto& [type, p] : frames) {
    op::Ack a;
    if (type == op::MT_ACK && a.decode(p.data(), p.size()) && a.type == op::MT_EVENT && a.status == op::ACK_OK &&
        a.id == seq)
      return true;
  }
  return false;
}

}  // namespace

TEST(agent_acks_an_event_on_air_only_after_it_is_in_flash) {
  RamFlash f(4096, layout().total());
  auto store = std::make_unique<Store>();
  CHECK(store->open(f, layout(), kId));
  auto base = std::make_unique<op::BaseRadio>();
  base->init(kNet, kBaseId, kRanch);
  th::LocalRadio link;
  link.base = base.get();
  Agent agent(*store, link);
  agent.radio_connected(1'800'000'000);
  Collar collar;
  uint8_t fr[op::kMaxFrame];
  uint64_t now = 10'000;

  // 1. Stored: the ACK goes out in the collar's window.
  size_t n = collar.seal(op::MT_EVENT, op::F_ACK_REQ, th::event_payload(5, 1'800'000'000), fr);
  base->on_rx(fr, n, op::RxMeta(), now);
  pump(*base, agent, 1'800'000'000);
  CHECK_EQ(store->backlog(), 1u);
  CHECK(acked_event(collar.listen(*base, now + 1020), 5));

  // 2. The flash dies while storing the next one: no ACK, so the collar keeps the event.
  now += 60'000;
  f.cut_power_after(1, 7);
  n = collar.seal(op::MT_EVENT, op::F_ACK_REQ, th::event_payload(6, 1'800'000'060), fr);
  base->on_rx(fr, n, op::RxMeta(), now);
  pump(*base, agent, 1'800'000'060);
  CHECK(!acked_event(collar.listen(*base, now + 1020), 6));
  CHECK(agent.unconfirmed_events() >= 1u);

  // 3. Power comes back (base and agent restart); the collar sends it again and this time it is ACKed.
  f.power_on();
  store = std::make_unique<Store>();
  CHECK(store->open(f, layout(), kId));
  base = std::make_unique<op::BaseRadio>();
  base->init(kNet, kBaseId, kRanch);
  link.base = base.get();
  Agent agent2(*store, link);
  agent2.radio_connected(1'800'000'100);
  now += 60'000;
  n = collar.seal(op::MT_EVENT, op::F_ACK_REQ | op::F_REPEATED, th::event_payload(6, 1'800'000'060), fr);
  base->on_rx(fr, n, op::RxMeta(), now);
  pump(*base, agent2, 1'800'000'120);
  CHECK(acked_event(collar.listen(*base, now + 1020), 6));
  CHECK_EQ(store->backlog(), 2u);
}

TEST(agent_restart_gives_the_radio_its_counters_back) {
  RamFlash f(4096, layout().total());
  auto store = std::make_unique<Store>();
  CHECK(store->open(f, layout(), kId));
  auto base = std::make_unique<op::BaseRadio>();
  base->init(kNet, kBaseId, kRanch);
  th::LocalRadio link;
  link.base = base.get();
  auto agent = std::make_unique<Agent>(*store, link);
  agent->radio_connected(1'800'000'000);
  Collar collar;
  uint8_t fr[op::kMaxFrame], old[op::kMaxFrame];
  uint64_t now = 5'000;
  size_t old_n = 0;
  uint32_t used_down = 0;
  for (int i = 0; i < 20; ++i, now += 30'000) {
    const size_t n = collar.seal(op::MT_EVENT, op::F_ACK_REQ, th::event_payload(uint16_t(100 + i), 1'800'000'000), fr);
    if (i == 3) {
      std::memcpy(old, fr, n);
      old_n = n;
    }
    base->on_rx(fr, n, op::RxMeta(), now);
    pump(*base, *agent, 1'800'000'000);
    CHECK(acked_event(collar.listen(*base, now + 1020), uint16_t(100 + i)));
  }
  used_down = base->frame_counter();

  // Both restart: the radio lost its RAM, the agent reads the flash.
  store = std::make_unique<Store>();
  CHECK(store->open(f, layout(), kId));
  base = std::make_unique<op::BaseRadio>();
  base->init(kNet, kBaseId, kRanch);
  link.base = base.get();
  agent = std::make_unique<Agent>(*store, link);
  agent->radio_connected(1'800'001'000);
  CHECK(base->frame_counter() > used_down);  // downlink nonces never repeat
  base->on_rx(old, old_n, op::RxMeta(), now);  // a recorded old frame replayed on air
  CHECK_EQ(base->rx_replay(), 1u);
  CHECK_EQ(base->rx_ok(), 0u);
  const size_t n = collar.seal(op::MT_EVENT, op::F_ACK_REQ, th::event_payload(200, 1'800'001'000), fr);
  base->on_rx(fr, n, op::RxMeta(), now);  // the collar's next real frame is accepted without a resync search
  CHECK_EQ(base->rx_ok(), 1u);
  CHECK_EQ(base->resyncs(), 0u);
}

TEST(agent_downlinks_reach_the_collar_and_survive_a_restart) {
  RamFlash f(4096, layout().total());
  auto store = std::make_unique<Store>();
  CHECK(store->open(f, layout(), kId));
  th::RecordingRadio radio;
  auto agent = std::make_unique<Agent>(*store, radio);
  agent->radio_connected(1'800'000'000);
  radio.take();
  const char* state =
      "{\"blobs\":{\"c3\":[[18,\"0300010203040506\"]],\"f9\":[[17,\"0900aabbccdd0102\"]]},"
      "\"items\":[{\"collar\":77,\"group\":0,\"tag\":9,\"blob\":\"f9\"},{\"collar\":77,\"group\":1,\"tag\":3,"
      "\"blob\":\"c3\"},{\"collar\":78,\"group\":0,\"tag\":9,\"blob\":\"f9\",\"attempt\":0}],\"type\":\"downlinks\"}";
  CHECK(parse_downlinks(state, std::strlen(state), *store));
  CHECK(agent->apply_downlinks());
  auto sent = radio.take();
  CHECK_EQ(sent.size(), size_t(3));
  for (auto& m : sent) CHECK_EQ(m[0], uint8_t(op::USB_DOWNLINK));
  CHECK_EQ(agent->downlinks_waiting(), 3u);
  // The same state again: nothing to send.
  CHECK(parse_downlinks(state, std::strlen(state), *store));
  CHECK(agent->apply_downlinks());
  CHECK(radio.take().empty());
  // Collar 77 confirmed its fence.
  Bytes ack = th::frame(th::downlink_acked(77, 0, 9, 0));
  agent->radio_bytes(ack.data(), ack.size(), 1'800'000'010);
  CHECK_EQ(agent->downlinks_waiting(), 2u);

  // A restart: the confirmation is remembered; only the two still waiting go back to the radio.
  store = std::make_unique<Store>();
  CHECK(store->open(f, layout(), kId));
  agent = std::make_unique<Agent>(*store, radio);
  agent->radio_connected(1'800'000'100);
  int downlinks = 0;
  for (auto& m : radio.take()) downlinks += m[0] == op::USB_DOWNLINK;
  CHECK_EQ(downlinks, 2);
  // The engine drops collar 78's item and changes the config: one clear, one new config.
  const char* next =
      "{\"blobs\":{\"c4\":[[18,\"0400010203040506\"]],\"f9\":[[17,\"0900aabbccdd0102\"]]},"
      "\"items\":[{\"collar\":77,\"group\":0,\"tag\":9,\"blob\":\"f9\"},{\"collar\":77,\"group\":1,\"tag\":4,"
      "\"blob\":\"c4\"}],\"type\":\"downlinks\"}";
  CHECK(parse_downlinks(next, std::strlen(next), *store));
  CHECK(agent->apply_downlinks());
  auto out = radio.take();
  CHECK_EQ(out.size(), size_t(2));
  CHECK(out.size() == 2 && out[0][0] == op::USB_CLEAR && op::get_u32(&out[0][1]) == 78u);
  CHECK(out.size() == 2 && out[1][0] == op::USB_DOWNLINK && out[1][5] == op::DG_CONFIG);
  CHECK_EQ(agent->downlinks_waiting(), 1u);  // the fence stayed delivered
}

TEST(agent_reserves_more_downlink_counters_before_the_radio_runs_out) {
  RamFlash f(4096, layout().total());
  static Store store;
  CHECK(store.open(f, layout(), kId));
  th::RecordingRadio radio;
  Agent agent(store, radio);
  agent.radio_connected(1'800'000'000);
  const uint32_t ceiling = store.meta(Store::META_RESERVED);
  radio.take();
  Bytes st = th::frame(th::base_status(ceiling - 1000));
  agent.radio_bytes(st.data(), st.size(), 1'800'000'010);
  CHECK_EQ(store.meta(Store::META_RESERVED), ceiling + Agent::kFcRange);
  auto out = radio.take();
  CHECK(out.size() == 1 && out[0][0] == op::USB_RESTORE && op::get_u32(&out[0][out[0].size() - 4]) == ceiling + 4096);
}

// A two-chip base: the radio board on a UART can restart on its own, with no port reopening to say so. Its first
// status (counter back near zero) is the sign; it gets its counters back without the agent restarting.
TEST(agent_notices_a_radio_that_restarted_on_its_own) {
  RamFlash f(4096, layout().total());
  static Store store;
  CHECK(store.open(f, layout(), kId));
  auto base = std::make_unique<op::BaseRadio>();
  base->init(kNet, kBaseId, kRanch);
  th::LocalRadio link;
  link.base = base.get();
  Agent agent(store, link);
  agent.radio_connected(1'800'000'000);
  Collar collar;
  uint8_t fr[op::kMaxFrame];
  uint64_t now = 5'000;
  for (int i = 0; i < 5; ++i, now += 30'000) {
    const size_t n = collar.seal(op::MT_EVENT, op::F_ACK_REQ, th::event_payload(uint16_t(i), 1'800'000'000), fr);
    base->on_rx(fr, n, op::RxMeta(), now);
    pump(*base, agent, 1'800'000'000);
    CHECK(acked_event(collar.listen(*base, now + 1020), uint16_t(i)));
  }
  base->emit_status();  // the agent learns the radio's counter
  pump(*base, agent, 1'800'000'000);
  const uint32_t used_down = base->frame_counter();

  base = std::make_unique<op::BaseRadio>();  // power blip on the radio board only
  base->init(kNet, kBaseId, kRanch);
  link.base = base.get();
  base->emit_status();  // as base_l1 does at boot
  pump(*base, agent, 1'800'000'500);
  CHECK(base->frame_counter() > used_down);  // its downlink nonces don't repeat
  const size_t n = collar.seal(op::MT_EVENT, op::F_ACK_REQ, th::event_payload(9, 1'800'000'500), fr);
  base->on_rx(fr, n, op::RxMeta(), now);
  pump(*base, agent, 1'800'000'500);
  CHECK(acked_event(collar.listen(*base, now + 1020), 9));
  CHECK_EQ(base->resyncs(), 0u);  // it knew the collar's counter
}

TEST(agent_gives_the_radio_the_time_once_it_has_one) {
  RamFlash f(4096, layout().total());
  static Store store;
  CHECK(store.open(f, layout(), kId));
  th::RecordingRadio radio;
  Agent agent(store, radio);
  agent.radio_connected(0);  // a board with no clock yet
  for (auto& m : radio.take()) CHECK(m[0] != op::USB_SET_TIME);
  agent.poll(1'000, 0);
  CHECK(radio.take().empty());
  agent.poll(2'000, 1'800'000'000);  // the engine's first reply carried the date
  auto out = radio.take();
  CHECK(out.size() == 1 && out[0][0] == op::USB_SET_TIME && op::get_u32(&out[0][1]) == 1'800'000'000u);
  agent.poll(3'000, 1'800'000'060);
  CHECK(radio.take().empty());  // then hourly
}

// A pulled UART says nothing, and so does a quiet herd: only an unanswered ping tells them apart.
TEST(agent_tells_a_quiet_herd_from_an_unplugged_radio) {
  RamFlash f(4096, layout().total());
  static Store store;
  CHECK(store.open(f, layout(), kId));
  auto base = std::make_unique<op::BaseRadio>();
  base->init(kNet, kBaseId, kRanch);
  th::LocalRadio link;
  link.base = base.get();
  Agent agent(store, link);
  agent.radio_connected(1'800'000'000);
  const uint32_t seq = store.next_seq();
  uint64_t t = 0;
  for (; t < 600'000; t += 1000) {  // no collars, radio alive
    CHECK(agent.check_radio(t));
    pump(*base, agent, 1'800'000'000);
  }
  CHECK_EQ(store.next_seq(), seq);  // its answers cost no flash and no data
  uint8_t lost[2048];
  const uint64_t pulled = t;
  while (agent.check_radio(t)) {
    while (base->usb_take(lost, sizeof lost)) {}
    t += 1000;
  }
  CHECK(t - pulled > 60'000 && t - pulled <= Agent::kRadioQuietMs);
  for (int i = 0; i < 30; ++i, t += 1000) {  // plugged back in: the next ping is answered
    agent.check_radio(t);
    pump(*base, agent, 1'800'000'000);
  }
  CHECK(agent.check_radio(t));
}
