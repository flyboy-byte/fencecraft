#include "../../collar/src/fix_window.hpp"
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
