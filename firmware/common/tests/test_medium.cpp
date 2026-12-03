// The simulated radio medium (firmware/sim/sim.cpp): downlinks meet the same air as uplinks (Codex #66 R2).
#include "../../sim/sim.cpp"
#include "test.hpp"

namespace {

// One downlink to collar 0, whose receive window is open, with collar 1 80 m away from it.
OpSimStats downlink_with(int uplink_from) {
  World w;
  w.n = 2;
  w.P.shadow_db = 0;
  w.hal.resize(2);
  for (int i = 0; i < 2; ++i) {
    w.hal[size_t(i)] = std::make_unique<SimHal>();
    w.hal[size_t(i)]->w = &w;
  }
  w.x = {500, 580};
  w.y = {0, 0};
  w.hal[0]->rx_from = 900;
  w.hal[0]->rx_until = 2000;
  Tx down{};
  down.from = -1;
  down.to = 0;
  down.start = 1000;
  down.end = 1100;
  down.rssi = -100;
  down.len = 16;
  w.air.push_back(down);
  if (uplink_from >= 0) {
    Tx up{};
    up.from = uplink_from;
    up.to = -1;
    up.start = 1050;
    up.end = 1150;
    up.rssi = -200;  // never reaches the base: only its effect on the downlink matters here
    up.len = 16;
    w.air.push_back(up);
  }
  w.resolve(1100);
  return w.st;
}

}  // namespace

TEST(medium_downlink_alone_arrives) { CHECK(downlink_with(-1).down_rx_ok == 1); }

TEST(medium_downlink_under_a_neighbours_uplink_is_lost) {
  const OpSimStats s = downlink_with(1);
  CHECK(s.down_rx_ok == 0 && s.down_lost_collision == 1);
}

TEST(medium_downlink_to_a_sending_collar_is_lost) {
  const OpSimStats s = downlink_with(0);
  CHECK(s.down_rx_ok == 0 && s.down_lost_busy == 1);
}
