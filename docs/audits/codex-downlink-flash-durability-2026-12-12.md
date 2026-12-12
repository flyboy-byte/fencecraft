Five flash-failure paths let the collar apply or confirm changes without durable storage. The proposed fix makes each failure explicit and preserves a scheduled fence until activation can be saved.

# Downlink durability

Baseline `0c9df7c`. Scope is the portable collar's encrypted receive path, config acknowledgement, pending fence commit, activation and transmit counter reservations. Faults are injected through the existing HAL's `nv_save` result. The Wio NVS adapter already reports negative writes as failure.

## Findings

### F1 — BUG — A lasting config is acknowledged when its save fails

**RAN.** With `NV_CONFIG` writes rejected, a valid config requesting sound-only training receives `ACK_OK` and takes effect in RAM. The previous config returns after reboot. The training coordinator can therefore count an acknowledgement that does not survive a reset.

The fix saves a lasting config before applying it and answers `ACK_REJECTED` on failure. Temporary configs retain their intended RAM-only lifetime. The base records a rejected config and requires another delivery request, such as saving the settings again. This change does not add automatic config retries.

### F2 — BLOCKER — A future fence can be confirmed without being saved

**RAN.** Rejecting `NV_FENCE_PENDING` writes still gives `ACK_OK`. A duplicate commit also returns OK because it matches the RAM copy. Reboot loses the new fence, while the base has already received permission to stop delivering it.

The fix saves the assembled fence before installing the pending RAM copy or confirming it. A failed save leaves the assembler available for the next commit or retransmission.

### F3 — BLOCKER — Activation can erase the only saved copy of a confirmed fence

**RAN.** Start with fence 4 active and fence 9 saved as pending. Reject active-slot writes at activation. The baseline switches in RAM and clears the saved pending slot anyway. After reboot it runs fence 4 and has lost fence 9.

The fix preserves the old active fence and the pending copy while the active-slot save fails. Later wakes retry activation. Once storage recovers it switches to fence 9 and survives another reboot. While storage is failing, the newly scheduled fence remains pending rather than being reported as running.

### F4 — BUG — A command can execute without a saved replay watermark

**RAN.** Rejecting `NV_BASE_FC` writes still executes an authenticated config command. Reboot restores an older replay watermark, leaving commands executed during that failure eligible for replay.

The fix discards that downlink before dispatch if its watermark cannot be saved. The in-memory replay guard still advances. A later frame with a fresh counter can retry when storage recovers.

### F5 — BLOCKER — Uplink counter checkpoints can fail while transmissions continue

**RAN.** Rejecting `NV_FC` writes at boot still permits encrypted uplinks. Rejecting a later checkpoint lets transmission cross the unsaved block boundary. A reset can then restore a counter already used under the same collar key. A near-exhausted saved counter also wraps at boot.

The fix requires a successful counter save before initial transmission and before crossing an unsaved checkpoint. It retries the save on later transmit attempts, so recovered storage restores communication. Exhausted counters stop transmission without overwriting the last saved counter. Local fence logic continues while the radio waits for durable counter storage.

## Reproduction and validation

The added `flash_failure` cases run against the original source and fail on all four downlink paths. With the fix, they pass. Each uses actual encrypted downlinks, captures outgoing frames where an acknowledgement is expected, and checks reboot behavior.

```
cmake -S firmware -B /tmp/fc-audit-build -G Ninja
cmake --build /tmp/fc-audit-build --target op_tests
/tmp/fc-audit-build/op_tests flash_failure
/tmp/fc-audit-build/op_tests collar_
```

Additional counter tests reproduce the boot/checkpoint and exhaustion failures, then pass with the fix. The collar checks include temporary-config expiry, Off fence persistence, ordinary activation and replay rejection. Hardware write behavior and brownout timing remain unmeasured. This covers HAL-reported failure, with the existing HAL contract that a successful save is durable.

## Actual Wio target build

**RAN on `578fea8`.** Built `firmware/collar` for `wio_tracker_l1` using the installed Zephyr v4.5.0 workspace,
GNU Arm toolchain, SF9/BW500 and separate output directories, first with `CONFIG_FC_PULSE_BOARD=n`, then `y`.
Both produced `zephyr.uf2`. Neither build reported a warning or error in the project collar/common sources.
The linker emitted its RWX LOAD-segment warning, also present in the existing baseline collar/base build logs.
This verifies compilation for both board configurations; it does not verify pins, flash behavior or operation on hardware.

## Triage

F1–F5 have proposed fixes and regressions in this PR. Firmware deployment and physical characterization are pending.
