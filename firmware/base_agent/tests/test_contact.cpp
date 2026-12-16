// No engine contact: reset a modem that claims to be connected, then restart the board.
#include "base/contact.hpp"
#include "test.hpp"

using opb::ContactWatch;

TEST(contact_resets_a_dead_lte_session_then_restarts_the_board) {
  constexpr uint64_t kMin = 60'000;
  ContactWatch w;
  const uint64_t last = 100 * kMin;
  int resets = 0;
  uint64_t t = last;
  for (;; t += kMin) {
    const auto a = w.step(t, last, true);
    if (a == ContactWatch::RESTART) break;
    if (a == ContactWatch::RESET_MODEM) ++resets;
  }
  CHECK_EQ(t, last + 360 * kMin);
  CHECK_EQ(resets, 11);  // every 30 min up to the restart

  ContactWatch answered;
  for (t = 0; t < 2000 * kMin; t += kMin) CHECK(answered.step(t, t, true) == ContactWatch::NONE);

  ContactWatch no_lte;  // Wi-Fi only, or LTE still attaching: only the restart
  for (t = 0; t < 360 * kMin; t += kMin) CHECK(no_lte.step(t, 0, false) == ContactWatch::NONE);
  CHECK(no_lte.step(t, 0, false) == ContactWatch::RESTART);
}
