# Requirements — Open Pasture pulse board

> **Partly superseded (2026-12-08):** energy, voltage and the bench-board framing changed (#113, #116). Current requirements:
> the table at the top of `DESIGN.md`. Kept for the risk probes and bring-up tests, which still apply.

Not answered by the owner yet. Cells marked **PROPOSED (Claude)** are defaults for the owner to accept or change.
Scope and reasoning: `SCOPE.md`. Control/trigger rules: `../docs/stimulus-scope.md` §8.

| Requirement | Answer | Notes |
| --- | --- | --- |
| What the board does | ARM + FIRE logic in, one energy-capped pulse out to two electrodes, VCAP sense back | PROPOSED (Claude). Topology: owner's idea, SCR capacitor discharge (#43, OPEN) |
| Is a breakout board or perfboard enough? | Perfboard for stage 0 (bench proof); PCB for collars | PROPOSED (Claude); owner to confirm stage 0 |
| Size target, and which edge is the hard limit | OPEN | Fits the collar box; est. ~30 × 40 mm (1.2 × 1.6 in), INF |
| Wire edge | Logic + VBAT on one short edge; HV secondary leaves the opposite edge | PROPOSED (Claude): deliberately not the skill's one-edge rule, to keep HV away from logic |
| Antenna / radio / SIM end | None on this board | Keep clear of the collar board's LoRa/GPS antennas |
| Mounting | 2 holes, rounded corners; potted or coated in the collar box | PROPOSED (Claude) |
| Temperature range | -40 to +85 °C on every part | Outdoor, TX/NM sun on a black box |
| User-handled parts | Electrode leads, the 5-wire logic/power header | 3D access check for both |
| Power source and rails | Collar cell, 3.0-4.2 V; no regulator needed; logic levels 3.3 V | PROPOSED (Claude) |
| Programming method | None (no MCU) | |
| Assembly | JLC places SMD top side; owner hand-fits transformer, HV cap, header, leads | Per owner profile |
| Quantity, first batch | 5 | Budget mode |
| Ships to others? | Not now (personal/friends) | Regs parked (decision #17) |

## Risk probes asked
Functions this board has, and the probes they trigger (`reference/intent-capture.md`). Answers empty until the owner
answers; proposals are in `SCOPE.md` §3.
- Draws from a lithium cell -> idle current, brown-out behaviour:
- Converts power (boost to a few hundred V) -> input range, off for sleep, hot loop:
- High voltage on board -> spacing, coating/potting, bleed:
- Switches a load (SCR + transformer) -> peak current, snubber, SCR turn-off:
- Touches an animal -> energy ceiling, rate limit, fail-safe:
- Outdoors on an animal -> temperature, water, vibration:

## What working means (bring-up tests, decided before layout)
Draft in `SCOPE.md` §6 (T1-T10, multimeter except T10). Copy here once the owner agrees. Changing one later needs a
dated reason in `STATE.md`.

| # | Do | Measure / observe | Pass |
| --- | --- | --- | --- |
| T1 | Unpowered, meter across VBAT-GND and across C | resistance | > 1 kOhm (no short) |
