// What a base nobody visits does when the engine stops answering on any link. Portable, so the host tests cover it.
// The outbox is in flash: neither step loses a stored record. The times are PROPOSED (Claude, 2026-12-16).
#pragma once
#include <cstdint>

namespace opb {

class ContactWatch {
 public:
  enum Action { NONE, RESET_MODEM, RESTART };
  static constexpr uint64_t kModemMs = 30 * 60'000, kRestartMs = 6 * 3600'000;

  // last_answer_ms: the last HTTP answer of any kind, 0 since boot. A server that answers with errors is contact:
  // restarting the base would not fix it. cell_up: LTE says it is connected (else its own retry loop is at work).
  Action step(uint64_t now_ms, uint64_t last_answer_ms, bool cell_up) {
    if (now_ms >= last_answer_ms + kRestartMs) return RESTART;
    const uint64_t since = last_answer_ms > modem_ms_ ? last_answer_ms : modem_ms_;
    if (!cell_up || now_ms < since + kModemMs) return NONE;
    modem_ms_ = now_ms;
    return RESET_MODEM;
  }

 private:
  uint64_t modem_ms_ = 0;
};

}  // namespace opb
