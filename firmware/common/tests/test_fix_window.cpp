#include "../../collar/src/fix_window.hpp"
#include "../../collar/src/track_log.hpp"
#include "test.hpp"

TEST(fix_window_delayed_read) {
  fc::FixWindow w;
  w.power(true, 100);
  CHECK(w.receive(110, false, 1, 9000));
  CHECK(w.receive(1800, true, 7, 1300));
  CHECK(w.receive(2050, true, 9, 900));
  CHECK(w.receive(3200, false, 0, 0));
  CHECK(w.acquired);
  CHECK_EQ(w.first - w.start, 1700u);
  CHECK_EQ(w.sats, 7u);
  CHECK_EQ(w.hdop, 1300u);
  uint64_t at = 0;
  CHECK(w.take(at));
  CHECK_EQ(at, 3200u);
  CHECK(!w.take(at));
}

TEST(fix_window_restart_drops_unread_sample) {
  fc::FixWindow w;
  w.power(true, 0);
  CHECK(w.receive(10, true, 8, 1100));
  w.power(false, 20);
  CHECK(!w.receive(30, true, 8, 1100));
  w.power(true, 40);
  CHECK(!w.receive(39, true, 8, 1100));
  uint64_t at = 0;
  CHECK(!w.take(at));
  CHECK(!w.acquired);
  CHECK(w.receive(55, true, 9, 1000));
  CHECK(w.take(at));
  CHECK_EQ(at, 55u);
}

TEST(track_log_keeps_the_newest_rows_through_gps_off) {
  static fc::TrackLog l;
  l.add(0, true, 1, 1, 5, 900);
  CHECK_EQ(l.count, 0u);  // nothing before `gps on`
  l.begin(true, 1000);
  l.add(1000, false, 7, 7, 0, 0);
  l.add(2000, true, 340000000, -1030000000, 9, 1234);  // under 5 s later: skipped
  l.add(6000, true, 340000001, -1030000001, 9, 1234);
  l.begin(false, 7000);
  l.add(20000, true, 1, 1, 9, 900);
  fc::TrackLog::Row r;
  CHECK_EQ(l.count, 2u);
  CHECK(l.get(0, r) && !r.valid && r.lat_e7 == 0);
  CHECK(l.get(1, r) && r.t_ms == 5000 && r.lat_e7 == 340000001 && r.lon_e7 == -1030000001 && r.hdop_centi == 123);
  CHECK(!l.get(2, r));
  l.begin(true, 0);
  for (uint32_t i = 0; i < 3000; ++i) l.add(uint64_t(i) * 5000, true, int32_t(i), 0, 9, 900);
  CHECK_EQ(l.count, 2048u);
  CHECK(l.get(0, r) && r.lat_e7 == 3000 - 2048);
  CHECK(l.get(2047, r) && r.lat_e7 == 2999);
}
