#pragma once
#include <cstdint>

namespace fc {
// Guard with the same lock as the driver's latest sample. The console can be
// disconnected for the entire acquisition, including a later loss of lock.
struct FixWindow {
  bool enabled = false, pending = false, acquired = false;
  uint64_t start = 0, latest = 0, first = 0;
  uint32_t sats = 0, hdop = 0;

  void power(bool on, uint64_t now) {
    *this = {};
    enabled = on;
    start = now;
  }
  bool receive(uint64_t now, bool valid, uint32_t satellites, uint32_t dilution) {
    if (!enabled || now < start) return false;
    latest = now;
    pending = true;
    if (valid && !acquired) {
      first = now;
      sats = satellites;
      hdop = dilution;
      acquired = true;
    }
    return true;
  }
  bool take(uint64_t& at) {
    if (!pending) return false;
    pending = false;
    at = latest;
    return true;
  }
};
}  // namespace fc
