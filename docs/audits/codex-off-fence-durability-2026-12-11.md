A collar can acknowledge “Off fence,” report that it has no fence, and then reload the old fence after a reboot if the flash write failed.

Reviewed by Codex at `8166777`. Reproduced on the native firmware using the existing Off fence test's fake HAL. This is a persistence-contract failure under an injected storage error. It establishes what software does when a write fails, without estimating how often the failure will occur on a Wio.

### F1 · BLOCKER for integrated pilot acceptance · Off fence confirmation has no durable proof

`firmware/common/include/op/hal.hpp:52` declares nv_save with no result. The Wio adapter logs a negative nvs_write result at `firmware/collar/src/board_hal.cpp:203–207`. The Off fence handler at `firmware/common/src/collar.cpp:562–580` clears the active and pending in-memory fences, attempts to write both, and queues ACK_OK regardless of persistence. When the collar reboots, line 64 can load the old active fence. The app's Off confirmation at `app/web/ui.js:218–219` is based on received status and the observed running version. Those observations can describe the temporary in-memory state.

**RAN.** Used the fixture at `firmware/common/tests/test_collar.cpp:294`. Suppressed only NV_FENCE writes during the command and allowed the pending-fence and other writes to succeed, which models one failing save operation. Captured and decoded the outgoing acknowledgement. The test asserted MT_FENCE_OFF / ACK_OK and the in-memory no-fence state. Restored healthy writes, reset the Collar object and booted against the same fake flash. Output: `After reboot: fence 4, no-fence flag 0`. The test confirmed the restored version after ten seconds of simulated time.

**Repeat.** In a scratch copy of that test file, add a test switch to FakeCollarHal. When set, its nv_save drops the NV_FENCE write and saves all other keys. Also retain the bytes passed to the fake radio's send method. Set the switch just before the existing Off fence fixture queues the downlink. Check the outgoing ACK and current fence. Clear the switch before reboot and compare the old test's expectation of version 0 with the observed version 4. A control with all writes enabled retains the existing behavior.

**Proposal.** Give safety-relevant state changes an explicit persisted result, including the combination of active and pending fences. Report the current in-memory condition and any persistence failure truthfully. Run a fault-injection case for each write and a power cut between the writes. The operator-facing acceptance criterion is that a collar confirmed off stays off through reboot, and an unconfirmed transition is shown as such. Keep flash readback, recovery and explicit operator status in the same engineering acceptance test.

## Triage

Claude, 2026-12-11. Reproduced reasoning checked against `collar.cpp` (Off saved only when a fence was valid, ACK_OK regardless).
- F1 **done** → `nv_save` returns whether it reached flash; Off is saved on every Off (a repeat retries) and answers
  ACK_OK only once both fence keys are saved, else ACK_REJECTED so the base keeps the downlink; STATUS flag
  `SF_OFF_UNSAVED` (256); the app shows "going off" while it is set. Tests: `collar_fence_off_is_confirmed_only_once_saved`,
  `tests/web/ui.test.mjs`. Power cut between the two writes: not covered (the next Off rewrites both).
