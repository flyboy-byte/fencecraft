// The standalone base's flash store: what it keeps, what it drops, and what survives a power cut at any moment.
#include <cstdio>
#include <map>
#include <memory>
#include <vector>

#include "helpers.hpp"
#include "test.hpp"

using namespace opb;
using th::Bytes;

namespace {

constexpr uint32_t kSS = 4096;
const uint8_t kId[16] = {0xA1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16};

StoreLayout small_layout(uint32_t keep = 6, uint32_t routine = 8) {
  StoreLayout l;
  l.ckpt_sectors = 12;
  l.keep_sectors = keep;
  l.routine_sectors = routine;
  return l;
}

std::vector<std::pair<uint32_t, Bytes>> pending(Store& s) {
  std::vector<std::pair<uint32_t, Bytes>> out;
  s.peek(1 << 30, [&](uint32_t seq, const uint8_t* m, size_t n) {
    out.emplace_back(seq, Bytes(m, m + n));
    return true;
  });
  return out;
}

uint32_t fc_of(Store& s, uint32_t collar) {
  for (int i = 0; i < s.collar_count(); ++i)
    if (s.collar_id(i) == collar) return s.collar_fc(i);
  return 0;
}

}  // namespace

TEST(store_keeps_everything_across_a_restart) {
  const StoreLayout l = small_layout();
  RamFlash f(kSS, l.total());
  auto s = std::make_unique<Store>();
  CHECK(s->open(f, l, kId));
  std::vector<Bytes> sent;
  for (uint32_t i = 0; i < 300; ++i) {
    sent.push_back(i % 7 == 0 ? th::event_msg(10 + i % 3, 100 + i, uint16_t(i), 1000 + i)
                              : th::status_msg(10 + i % 3, 100 + i, 1000 + i));
    CHECK(s->push(sent.back().data(), sent.back().size()));
  }
  CHECK(s->sync());
  CHECK_EQ(s->backlog(), 300u);
  auto before = pending(*s);
  CHECK_EQ(before.size(), size_t(300));
  CHECK(s->delete_through(before[99].first));
  CHECK_EQ(s->backlog(), 200u);

  s = std::make_unique<Store>();  // power off, power on
  const uint8_t other[16] = {9};
  CHECK(s->open(f, l, other));
  CHECK(!std::memcmp(s->store_id(), kId, 16));  // not reformatted
  auto after = pending(*s);
  CHECK_EQ(after.size(), size_t(200));
  CHECK_EQ(s->backlog(), 200u);
  for (size_t i = 0; i < after.size(); ++i) {
    CHECK(after[i].second == sent[100 + i]);
    CHECK(after[i].first > before[99].first);
  }
  CHECK_EQ(fc_of(*s, 10), 100u + 297);
  CHECK_EQ(fc_of(*s, 12), 100u + 299);
  // Sequence numbers go on from where they were.
  Bytes m = th::status_msg(10, 999, 2000);
  CHECK(s->push(m.data(), m.size()));
  CHECK(pending(*s).back().first > after.back().first);
}

TEST(store_full_drops_oldest_reports_and_never_an_event) {
  const StoreLayout l = small_layout(6, 3);
  RamFlash f(kSS, l.total());
  static Store s;
  CHECK(s.open(f, l, kId));
  uint32_t events = 0, reports = 0;
  std::vector<Bytes> ev;
  for (uint32_t i = 0; i < 1000; ++i) {
    Bytes m = i % 10 == 0 ? th::event_msg(7, i, uint16_t(i), 5000 + i) : th::status_msg(7, i, 5000 + i);
    if (i % 10 == 0) ev.push_back(m);
    CHECK(s.push(m.data(), m.size()));
    (i % 10 == 0 ? events : reports) += 1;
  }
  CHECK(s.sync());
  auto p = pending(s);
  uint32_t ev_kept = 0, rep_kept = 0;
  for (auto& [seq, m] : p) (m[9] == op::MT_EVENT ? ev_kept : rep_kept) += 1;
  CHECK_EQ(ev_kept, events);
  CHECK(rep_kept < reports);
  CHECK_EQ(s.dropped() + rep_kept, reports);  // every lost report is counted for the engine
  CHECK(p.back().second == th::status_msg(7, 999, 5999));  // the newest report is there
  // The count survives a restart.
  static Store s2;
  CHECK(s2.open(f, l, kId));
  CHECK_EQ(s2.dropped(), s.dropped());
  CHECK_EQ(s2.backlog(), uint32_t(p.size()));
}

TEST(store_with_no_room_for_an_event_refuses_it_until_the_engine_takes_some) {
  const StoreLayout l = small_layout(2, 4);
  RamFlash f(kSS, l.total());
  static Store s;
  CHECK(s.open(f, l, kId));
  uint32_t i = 0;
  for (; i < 1000; ++i) {
    Bytes m = th::event_msg(3, i, uint16_t(i), 100 + i);
    if (!s.push(m.data(), m.size())) break;
  }
  CHECK(i > 50 && i < 1000);  // refused: the radio won't ACK it and the collar keeps it
  CHECK_EQ(s.dropped(), 0u);
  CHECK(s.sync());
  auto p = pending(s);
  CHECK(s.delete_through(p.back().first));
  Bytes m = th::event_msg(3, i, uint16_t(i), 100 + i);
  CHECK(s.push(m.data(), m.size()));
}

// Random work with the power cut at a random moment, again and again. After every restart: nothing that was stored
// and synced is missing (unless it was a report dropped for room, and counted), nothing torn appears, no sequence
// number is reused, the counters and the downlink state are the newest written, and the store id never changes.
namespace {
void power_cut_fuzz(const StoreLayout& l, uint32_t ack_pct, uint32_t seed, int trials) {
  auto rnd = [&](uint32_t n) { seed = seed * 1664525u + 1013904223u; return (seed >> 8) % n; };
  int restarts = 0, checks_run = 0;
  uint32_t dropped_total = 0;
  for (int trial = 0; trial < trials; ++trial) {
    RamFlash f(kSS, l.total());
    auto s = std::make_unique<Store>();
    CHECK(s->open(f, l, kId));
    std::map<uint32_t, Bytes> written;  // every record whose program completed (RamFlash: then it's durable)
    std::map<uint32_t, uint32_t> fc;    // collar -> newest counter written
    uint32_t reserved = 0, acked_min = 0, max_seq = 0;
    int dl_version = 0;  // the downlink state last committed: collar 1, group 0, tag dl_version
    for (int life = 0; life < 6; ++life) {
      f.cut_power_after(long(rnd(4000)) + 1, seed);
      for (int op = 0; op < 3000 && !f.dead(); ++op) {
        const uint32_t r = rnd(100);
        if (r < 70) {
          const uint32_t collar = 1 + rnd(5), c = fc[collar] + 1;
          Bytes m = r < 60 ? th::status_msg(collar, c, op) : th::event_msg(collar, c, uint16_t(op), op);
          const uint32_t seq = s->next_seq();
          if (s->push(m.data(), m.size())) {
            // A drop on the way writes its count first: the message gets the number after it.
            const uint32_t got = s->next_seq() - 1;
            CHECK(got >= seq);
            written[got] = m;
            fc[collar] = c;
            max_seq = got;
          }
        } else if (r < 70 + ack_pct) {
          auto p = pending(*s);  // the engine took up to a random point
          if (!p.empty()) {
            const uint32_t upto = p[rnd(uint32_t(p.size()))].first;
            if (s->delete_through(upto)) acked_min = upto > acked_min ? upto : acked_min;
          }
        } else if (r < 92) {
          if (s->set_meta(Store::META_RESERVED, reserved + 4096) && s->sync()) reserved += 4096;
        } else if (r < 95) {
          s->begin_downlinks();
          const uint8_t frames[] = {1, op::MT_FENCE_COMMIT, 2, 0xAB, 0xCD};
          DownlinkItem it;
          it.collar = 1;
          it.tag = uint32_t(dl_version + 1);
          it.blob = uint16_t(s->add_blob(frames, sizeof frames));
          s->add_item(it);
          if (s->commit_downlinks()) dl_version += 1;
        } else {
          s->sync();
        }
      }
      // Power back on: a new Store reads what the flash holds.
      f.power_on();
      ++restarts;
      s = std::make_unique<Store>();
      const uint8_t other[16] = {0xEE};
      CHECK(s->open(f, l, other));
      CHECK(!std::memcmp(s->store_id(), kId, 16));
      CHECK(s->acked() >= acked_min);
      auto p = pending(*s);
      uint32_t prev = 0;
      for (auto& [seq, m] : p) {
        CHECK(seq > prev);  // in order, no repeats
        prev = seq;
        auto w = written.find(seq);
        CHECK(w != written.end() && w->second == m);  // nothing torn or invented
      }
      uint32_t missing = 0;
      for (auto& [seq, m] : written)  // nothing written and not yet taken by the engine is missing...
        if (seq > s->acked()) {
          bool found = false;
          for (auto& q : p) found |= q.first == seq;
          if (!found) {
            ++missing;
            CHECK(m[9] == op::MT_STATUS);  // ...but a report dropped for room
          }
          ++checks_run;
        }
      CHECK(missing <= s->dropped());
      for (auto& [collar, c] : fc) CHECK_EQ(fc_of(*s, collar), c);
      CHECK(s->meta(Store::META_RESERVED) >= reserved);
      CHECK(s->next_seq() > max_seq);
      if (dl_version) {
        // The newest committed state, or a newer one whose checkpoint landed just before the cut.
        CHECK(s->item_count() == 1 && s->item(0).tag >= uint32_t(dl_version));
        if (s->item_count() == 1) dl_version = int(s->item(0).tag);
      }
      reserved = s->meta(Store::META_RESERVED);
      // Drop what the old life wrote past its last record: the new store numbers from next_seq().
      for (auto it = written.lower_bound(s->next_seq()); it != written.end();) it = written.erase(it);
    }
    CHECK_EQ(f.set_bit_attempts(), 0u);  // never programmed over bytes that weren't erased
    dropped_total += s->dropped();
  }
  std::printf("  %d restarts after power cuts, %d stored records checked, reports dropped for room: %u\n", restarts,
              checks_run, dropped_total);
}
}  // namespace

TEST(store_survives_power_cuts_anywhere) { power_cut_fuzz(small_layout(6, 10), 15, 12345, 60); }

TEST(store_survives_power_cuts_while_full_and_dropping) { power_cut_fuzz(small_layout(4, 3), 1, 777, 40); }

// Flash wear for a 100-collar herd: reports every 10 minutes, an event an hour per collar, an upload every 15 s.
// Erases per sector per simulated day, to compare with the flash's rated cycles (100,000 is common for NOR; check
// the chosen part). A host simulation, not a measurement.
TEST(store_wear_for_a_hundred_collars) {
  StoreLayout l;
  l.ckpt_sectors = 12;
  l.keep_sectors = 64;
  l.routine_sectors = 192;  // 1 MB in all, about what a 2 MB SPI flash leaves after firmware
  RamFlash f(kSS, l.total());
  static Store s;
  CHECK(s.open(f, l, kId));
  const int days = 3;
  uint32_t t = 0, n = 0;
  for (int step = 0; step < days * 86400 / 15; ++step, t += 15) {
    // 100 collars x 6 reports an hour = one report every 6 s; one event per collar an hour = every 36 s.
    for (; n * 6 < t; ++n) {
      Bytes m = n % 6 == 0 ? th::event_msg(n % 100, n, uint16_t(n), t) : th::status_msg(n % 100, n, t);
      s.push(m.data(), m.size());
    }
    s.sync();
    s.delete_through(s.next_seq() - 1);
  }
  uint32_t ring_max = 0, ckpt_max = 0;
  for (uint32_t i = 0; i < l.total(); ++i)
    (i < 2 * l.ckpt_sectors ? ckpt_max : ring_max) =
        std::max(i < 2 * l.ckpt_sectors ? ckpt_max : ring_max, f.erases(i));
  const double per_day = double(std::max(ring_max, ckpt_max)) / days;
  std::printf("  %u messages in %d days: most-erased ring sector %u, checkpoint sector %u -> %.1f erases/day,"
              " %.0f years to 100k cycles\n", n, days, ring_max, ckpt_max, per_day, 100000.0 / per_day / 365);
  CHECK(per_day < 100000.0 / 365 / 10);  // at least ten years on a 100k-cycle part
  CHECK_EQ(s.dropped(), 0u);
}
