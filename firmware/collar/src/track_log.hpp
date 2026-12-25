#pragma once
#include <cstddef>
#include <cstdint>

namespace fc {
// Bench walks: where the GPS said it was, one row every 5 s, kept in RAM until power is lost or `gps on` starts again.
// Holds the newest 2048 rows (about 2 h 50 min). Rows without a fix are kept too: they are part of the answer.
struct TrackLog {
  static constexpr size_t kRows = 2048;
  static constexpr uint32_t kEveryMs = 5000;
  struct Row {
    uint32_t t_ms;            // since `gps on`
    int32_t lat_e7, lon_e7;   // 0, 0 without a fix
    uint16_t hdop_centi;
    uint8_t sats, valid;
  };
  Row rows[kRows];
  size_t next = 0, count = 0;
  uint64_t start = 0, due = 0;
  bool on = false;

  void begin(bool enable, uint64_t now) {
    on = enable;
    if (enable) next = count = 0, start = due = now;  // `gps off` keeps the rows for reading
  }
  void add(uint64_t now, bool valid, int32_t lat_e7, int32_t lon_e7, uint32_t sats, uint32_t hdop_milli) {
    if (!on || now < due) return;
    due = now + kEveryMs;
    const uint32_t h = hdop_milli / 10;
    rows[next] = {uint32_t(now - start), valid ? lat_e7 : 0, valid ? lon_e7 : 0, uint16_t(h > 65535 ? 65535 : h),
                  uint8_t(sats > 255 ? 255 : sats), uint8_t(valid)};
    next = (next + 1) % kRows;
    if (count < kRows) ++count;
  }
  bool get(size_t i, Row& out) const {  // 0 = oldest kept
    if (i >= count) return false;
    out = rows[(next + kRows - count + i) % kRows];
    return true;
  }
};
}  // namespace fc
