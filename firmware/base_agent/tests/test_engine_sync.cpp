// The engine link against a fake engine with the real engine's bookkeeping: batches, a lost reply, an outage, a
// restart in the middle of a backlog, and downlink polling with an ETag.
#include <memory>

#include "helpers.hpp"
#include "test.hpp"

using namespace opb;
using th::Bytes;

namespace {

const uint8_t kId[16] = {0xC3, 1};

StoreLayout layout() {
  StoreLayout l;
  l.ckpt_sectors = 12;
  l.keep_sectors = 16;
  l.routine_sectors = 32;
  return l;
}

struct Base {  // one standalone base: flash, store, agent, engine link (rebuilt to simulate a restart)
  RamFlash& f;
  th::RecordingRadio radio;
  std::unique_ptr<Store> store;
  std::unique_ptr<Agent> agent;
  std::unique_ptr<EngineSync> sync;
  std::vector<char> out = std::vector<char>(64 * 1024), in = std::vector<char>(64 * 1024);
  Base(RamFlash& fl, opb::Transport& e) : f(fl) { restart(e); }
  void restart(opb::Transport& e) {
    sync.reset();
    agent.reset();
    store = std::make_unique<Store>();
    CHECK(store->open(f, layout(), kId));
    agent = std::make_unique<Agent>(*store, radio);
    sync = std::make_unique<EngineSync>(*store, *agent, e, out.data(), out.size(), in.data(), in.size());
    agent->radio_connected(1'800'000'000);
  }
  void hear(const Bytes& msg) {
    Bytes w = th::frame(msg);
    agent->radio_bytes(w.data(), w.size(), 1'800'000'000);
  }
  // Run the link for `ms` of simulated time.
  void run(uint64_t& now, uint64_t ms) {
    const uint64_t end = now + ms;
    while (now < end) {
      const uint64_t next = sync->step(now);
      now = next > now ? (next < end ? next : end) : now + 1;
    }
  }
};

Bytes msg_n(uint32_t i) {
  return i % 9 == 0 ? th::event_msg(1 + i % 40, 1000 + i, uint16_t(i), 1'800'000'000 + i)
                    : th::status_msg(1 + i % 40, 1000 + i, 1'800'000'000 + i);
}

void all_once(th::FakeEngine& e, uint32_t n) {
  CHECK_EQ(e.applied.size(), size_t(n));
  for (auto& [seq, k] : e.times) CHECK_EQ(k, 1);
}

}  // namespace

TEST(sync_uploads_a_backlog_in_batches_and_frees_the_store) {
  RamFlash f(4096, layout().total());
  th::FakeEngine e;
  Base b(f, e);
  for (uint32_t i = 0; i < 1200; ++i) b.hear(msg_n(i));
  CHECK_EQ(b.store->backlog(), 1200u);
  uint64_t now = 0;
  b.run(now, 60'000);
  CHECK_EQ(b.store->backlog(), 0u);
  all_once(e, 1200);
  CHECK(e.bodies.size() >= 3);  // at most 500 a batch
  CHECK(e.applied.begin()->second.find("\"kind\":\"uplink\"") != std::string::npos);
  // A full batch carried the newest events along early (Codex #95).
  CHECK(e.bodies[0].find("\"early\":[{") != std::string::npos);
}

TEST(sync_lost_reply_repeats_the_batch_and_the_engine_keeps_one_copy) {
  RamFlash f(4096, layout().total());
  th::FakeEngine e;
  Base b(f, e);
  for (uint32_t i = 0; i < 40; ++i) b.hear(msg_n(i));
  e.lose_next = 1;  // the engine stores the batch, the reply is lost on the way back
  uint64_t now = 0;
  b.run(now, 1'000);
  CHECK_EQ(e.applied.size(), size_t(40));
  CHECK_EQ(b.store->backlog(), 40u);  // not deleted: no acknowledgement arrived
  b.run(now, 10'000);
  CHECK_EQ(b.store->backlog(), 0u);
  all_once(e, 40);
  CHECK(b.sync->stats().upload_failures >= 1u);
}

TEST(sync_checks_for_a_changed_fence_when_uploads_recover_first) {
  RamFlash f(4096, layout().total());
  th::FakeEngine e;
  Base b(f, e);
  b.radio.take();
  e.mode = th::FakeEngine::DOWN;
  b.sync->step(0);     // GET fails
  b.sync->step(500);   // POST fails
  b.sync->step(1000);  // GET fails again, next GET normally at 3000
  e.mode = th::FakeEngine::UP;
  e.downlinks =
      "{\"blobs\":{\"f2\":[[16,\"0200000011223344\"],[17,\"0200aabbccdd0102\"]]},"
      "\"items\":[{\"collar\":5,\"group\":0,\"tag\":2,\"blob\":\"f2\"}],\"type\":\"downlinks\"}";
  e.etag = "\"v1\"";
  b.sync->step(1500);
  CHECK_EQ(e.gets, 0);
  b.sync->step(1501);
  CHECK_EQ(e.gets, 1);
  auto sent = b.radio.take();
  CHECK(sent.size() == 1 && sent[0][0] == op::USB_DOWNLINK);
  b.sync->step(3000);
  CHECK_EQ(e.gets, 1);  // normal cadence resumes
}

TEST(sync_keeps_poll_backoff_if_only_downlinks_fail) {
  RamFlash f(4096, layout().total());
  th::FakeEngine e;
  Base b(f, e);
  e.mode = th::FakeEngine::DOWN;
  b.sync->step(0);
  e.mode = th::FakeEngine::UP;
  b.sync->step(1);
  b.sync->step(2);
  CHECK_EQ(e.gets, 0);
  b.sync->step(1000);
  CHECK_EQ(e.gets, 1);
}

TEST(sync_outage_keeps_everything_and_catches_up) {
  RamFlash f(4096, layout().total());
  th::FakeEngine e;
  Base b(f, e);
  e.mode = th::FakeEngine::DOWN;
  uint64_t now = 0;
  for (uint32_t i = 0; i < 900; ++i) {
    b.hear(msg_n(i));
    b.run(now, 2'000);  // 30 minutes of no internet, a message every 2 s
  }
  CHECK_EQ(b.store->backlog(), 900u);
  CHECK(e.applied.empty());
  const auto fails = b.sync->stats().upload_failures;
  std::printf("  %u upload attempts in 30 minutes of outage\n", fails);
  CHECK(fails > 30u && fails < 200u);  // backed off to one try in 30 s, not one per message
  e.mode = th::FakeEngine::UP;
  b.run(now, 40'000);
  CHECK_EQ(b.store->backlog(), 0u);
  all_once(e, 900);
}

TEST(sync_restart_in_the_middle_of_a_backlog_loses_and_repeats_nothing) {
  RamFlash f(4096, layout().total());
  th::FakeEngine e;
  Base b(f, e);
  for (uint32_t i = 0; i < 1500; ++i) b.hear(msg_n(i));
  uint64_t now = 0;
  const uint64_t next = b.sync->step(now);  // the downlink poll
  (void)next;
  b.sync->step(now);  // one batch
  CHECK(e.applied.size() > 0 && e.applied.size() < 1500);
  e.lose_next = 1;
  b.sync->step(now);  // a second batch lands; its reply is lost and the base restarts before it hears more
  b.restart(e);
  for (uint32_t i = 1500; i < 1600; ++i) b.hear(msg_n(i));
  b.run(now, 120'000);
  CHECK_EQ(b.store->backlog(), 0u);
  all_once(e, 1600);
  uint32_t prev = 0;
  for (auto& [seq, m] : e.applied) {  // the engine's order matches the store's
    CHECK(seq > prev);
    prev = seq;
  }
}

TEST(sync_downlinks_follow_the_engine_and_skip_unchanged_states) {
  RamFlash f(4096, layout().total());
  th::FakeEngine e;
  e.downlinks =
      "{\"blobs\":{\"f2\":[[16,\"0200000011223344\"],[17,\"0200aabbccdd0102\"]]},"
      "\"items\":[{\"collar\":5,\"group\":0,\"tag\":2,\"blob\":\"f2\"}],\"type\":\"downlinks\"}";
  e.etag = "\"v1\"";
  Base b(f, e);
  b.radio.take();
  uint64_t now = 0;
  b.run(now, 1'000);
  auto out = b.radio.take();
  CHECK(out.size() == 1 && out[0][0] == op::USB_DOWNLINK && out[0][8] == 2);  // two frames
  b.run(now, 60'000);
  CHECK(b.radio.take().empty());
  CHECK(e.not_modified >= 3);  // polled every 15 s, answered "not modified"
  e.downlinks = "{\"blobs\":{},\"items\":[],\"type\":\"downlinks\"}";
  e.etag = "\"v2\"";
  b.run(now, 16'000);
  out = b.radio.take();
  CHECK(out.size() == 1 && out[0][0] == op::USB_CLEAR);
  CHECK_EQ(b.sync->stats().downlink_updates, 2u);
}

// A slow link (a modem can take seconds per request): the engine has the batch at once, its reply comes 2 s later.
struct SlowLink : opb::Transport {
  th::FakeEngine& e;
  int busy_polls, left = 0;
  SlowLink(th::FakeEngine& eng, int polls) : e(eng), busy_polls(polls) {}
  bool start(const char* m, const char* p, const char* inm, const char* b, size_t n, char* r, size_t max) override {
    left = busy_polls;
    return e.start(m, p, inm, b, n, r, max);
  }
  Poll poll(Response& out) override { return left-- > 0 ? BUSY : e.poll(out); }
};

TEST(sync_keeps_confirming_events_while_a_request_is_in_flight) {
  RamFlash f(4096, layout().total());
  th::FakeEngine e;
  SlowLink slow(e, 100);  // 100 checks, 20 ms apart
  Base b(f, slow);
  for (uint32_t i = 0; i < 30; ++i) b.hear(th::status_msg(9, 500 + i, 1'800'000'000 + i));
  uint64_t now = 0;
  int confirmed_in_flight = 0;
  for (uint16_t k = 0; now < 40'000; ++k) {
    const uint64_t next = b.sync->step(now);
    if (b.sync->busy() && k % 10 == 0 && now < 10'000) {  // a collar's event arrives mid-request
      b.radio.take();
      b.hear(th::event_msg(9, 600 + k, k, 1'800'000'100 + k));
      for (auto& m : b.radio.take()) confirmed_in_flight += m[0] == op::USB_EVENT_STORED;
    }
    now = next > now ? next : now + 1;
  }
  CHECK(confirmed_in_flight >= 10);
  CHECK_EQ(b.store->backlog(), 0u);
  CHECK_EQ(e.applied.size(), size_t(30 + confirmed_in_flight));
  for (auto& [seq, k] : e.times) CHECK_EQ(k, 1);
}

TEST(sync_records_heard_during_an_upload_go_up_right_after_it) {
  RamFlash f(4096, layout().total());
  th::FakeEngine e;
  SlowLink slow(e, 50);  // a second in flight
  Base b(f, slow);
  uint64_t now = 0;
  b.run(now, 3'000);  // the first downlink poll and upload are done
  b.hear(th::status_msg(4, 10, 1'800'000'000));
  while (!b.sync->busy()) {
    const uint64_t next = b.sync->step(now);
    if (!b.sync->busy()) now = next > now ? next : now + 1;
  }
  b.hear(th::event_msg(4, 11, 7, 1'800'000'001));  // arrives mid-upload
  b.run(now, 3'000);
  CHECK_EQ(b.store->backlog(), 0u);  // not left for the 15 s heartbeat
  CHECK_EQ(e.applied.size(), size_t(2));
}

TEST(sync_counts_http_bytes_from_success_and_partial_failure) {
  struct MeteredEngine : th::FakeEngine {
    Poll poll(Response& out) override {
      const auto result = th::FakeEngine::poll(out);
      out.http_tx_bytes = 250;
      out.http_rx_bytes = result == DONE ? 200 : 20;
      return result;
    }
  } engine;
  RamFlash flash(4096, layout().total());
  Base base(flash, engine);
  base.sync->step(0);  // Initial downlink poll succeeds.
  CHECK_EQ(base.sync->stats().http_tx_bytes, 250u);
  CHECK_EQ(base.sync->stats().http_rx_bytes, 200u);

  engine.mode = th::FakeEngine::DOWN;
  base.sync->step(1);  // First upload fails after some socket traffic.
  CHECK_EQ(base.sync->stats().upload_failures, 1u);
  CHECK_EQ(base.sync->stats().http_tx_bytes, 500u);
  CHECK_EQ(base.sync->stats().http_rx_bytes, 220u);
}

TEST(sync_update_requires_recent_two_way_success_and_radio) {
  RamFlash f(4096, layout().total());
  th::FakeEngine e;
  Base b(f, e);
  uint64_t now = 0;
  const auto& st = b.sync->stats();
  CHECK(!st.ready_for_update(now, true));
  e.downlinks = "invalid";
  b.run(now, 1000);
  CHECK(st.upload_ok && !st.downlink_ok && st.rejected_states == 1);
  CHECK(!st.ready_for_update(now, true));
  CHECK(e.bodies.back().find("\"downlink_ok\":false") != std::string::npos);
  e.downlinks = "{\"blobs\":{},\"items\":[],\"type\":\"downlinks\"}";
  b.run(now, 16000);
  CHECK(st.ready_for_update(now, true));
  CHECK(!st.ready_for_update(now, false));
  CHECK(!st.ready_for_update(now + 31000, true));
  b.run(now, 16000);
  CHECK_EQ(st.downlink_http, 304);
  CHECK(st.ready_for_update(now, true));
  e.mode = th::FakeEngine::DOWN;
  b.run(now, 16000);
  CHECK(!st.ready_for_update(now, true));
  e.mode = th::FakeEngine::UP;
  b.run(now, 61000);
  CHECK(st.ready_for_update(now, true));
}
