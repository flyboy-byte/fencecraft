The same Wio status frame can describe a recovered collar or a failed sensor. That ambiguity reaches both the local protection logic and the rancher's alert history.

Codex, main `2a34940`. Cross-room review of Wio power switching, sensor acquisition, shared firmware, native simulator and engine. Findings are proposals. Evidence below is source-path reasoning and paper arithmetic. The Wio and charger have no physical measurements in this review.

### F1 · RISK · A fallback value can retire a real alert

**Addressed 2026-12-12 (Claude, on "act on assessments").** The Wio returns `BATT_UNKNOWN` (255) / `TEMP_UNKNOWN` (-128) when it has no reading (a good battery reading counts for 10 minutes); the core keeps its low-battery and over-temperature state on an unknown; the engine stores unknown as empty and never clears an alert on it. Older firmware never sends either value. Tests: `collar_unknown_reading_keeps_protection`, `test_a_collar_with_no_battery_reading_does_not_clear_its_low_battery_alert`. Pack temperature still needs its own sensor.

**READ.** Compare `firmware/collar/src/board_hal.hpp:93`, `firmware/collar/src/board_hal.cpp:166–193`, `firmware/common/src/collar.cpp:320` and `server/engine/alerts.py:216`. An unavailable battery sensor returns a cached percentage initialized to 100. Failed conversions can keep an older success indefinitely. A failed temperature conversion returns 20 °C. A successful temperature conversion measures MCU die temperature. The core uses these numbers to enter or leave low-battery and overtemperature protection and copies them to STATUS. The server uses ≥20% and <55 °C as recovery evidence for sufficiently old alerts. The simulated battery reading comes straight from simulated state of charge (`firmware/sim/sim.cpp:134`).

**How to check.** Trace a shutdown during a low-battery alert, followed by a provisioned reboot with battery sense unavailable and enough remaining energy for one report. The cache restarts at 100. A newer report is eligible to clear the prior alert. For temperature, even a transient read failure can supply a cool value and make an alert older than ten minutes eligible to clear. These are reachable code paths; occurrence rates and hardware behavior are unknown. Today's Wio has a stub stimulus HAL. This finding concerns the interface on the path to an integrated collar.

**Proposal.** Before using hardware records to learn recovery rates, distinguish valid, stale and unavailable measurements at their source. Follow a previously low, subsequently unreadable sensor all the way through local protection, durable report and alert clearance. Preserve recovery on a genuinely fresh in-range reading. Check older firmware and stored reports explicitly if validity travels on the wire. A separate cell temperature measurement would be needed to infer pack temperature.

### F2 · BUG (source path) · “Left on” can leave the GPS supply off

**READ.** In `firmware/collar/src/board_hal.cpp:80–82,117–125`, initialization requests inactive output, then calls gnss_power(false). The helper sets the physical enable first and runs driver suspend second. If the GPIO write succeeded and suspend returns an unexpected error, the code sets P_GNSS_PM and logs “left on”. The next request for power skips the GPIO write because that bit is set. The Wio overlay assigns the module supply to this pin (`firmware/collar/boards/wio_tracker_l1.overlay:8`). An error while turning *on* has a different outcome. The code also ignores the GPIO setter's own return value.

**Proposal and discriminating check.** Distinguish rail control from driver PM failure. On a tracker-only build, observe the enable line and fresh-fix counter across boot → suspend error → wake, and the converse resume-error sequence. A successful software wake with the rail inactive explains a lost-fix symptom even under open sky. If fallback really holds the receiver on, include its current in the measurement. The native simulator has an ideal boolean power switch, so repeating a seed cannot settle this.

### F3 · RISK · The pasture layout changes the value of the second cell

**INFERRED.** Decision #122 selects mode 0 for simulated ranches. Firmware at `firmware/common/src/collar.cpp:175–207` runs continuous fixes near the line in ordinary tracking, with other rules for warning, homing, safe and escape states. It can still sleep in the interior. For a rectangular paddock with a 10 m zone, its 3-zone near band covers area fraction
`1 - max(0,L-60) × max(0,W-60)/(L×W)`.
At identical 24 ha, 600 × 400 m gives 23.5%, 1200 × 200 m gives 33.5%, and 4000 × 60 m gives essentially 100%. These are geometric exposure examples, not estimates of where cattle spend their day. Put a trough or shade beside the line and time in the band can change without changing its area.

**RAN / INFERRED.** Run `python tools/battery_budget.py`: 46 mAh/day for five-minute routine fixes and one hour near the line. At its assumed incremental receiver current of 25 mA, four additional tracking hours alone cost 100 mAh. A 6000 mAh pack with 80% usable then gives about 33 days at 146 mAh/day versus 104 at 46, holding other loads fixed and assuming no harvest. This sensitivity does not establish either runtime. The BOM panel is 0.6 W while the paper example is 0.5 W. On Wio, solar_mv is a charger-bit proxy returning 0 or 5000 (`board_hal.cpp:184`), so the ranch database cannot reconstruct harvested Wh from that number.

**Proposal.** Use the same unenergized tracker, strap mock-up and panel on two marked walks: interior with periodic fixes, then sustained near-edge tracking. Log GNSS rail duty, time to fresh fix, battery-side current and voltage, charger state and independent panel input. Cover a stationary period and a failed acquisition. Integrate signed battery-side Wh and retain the light and enclosure orientation with each run. For a ranch estimate, weight those measured states by observed dwell near the actual boundary, including water and shade. This buys evidence for the battery, shell and pasture design decisions from a single setup. Keep the owner-selected GNSS policy for this comparison.

### Triage

F1–F3 open for owner review.
