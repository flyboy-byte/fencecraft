# Requirements — Open Pasture pulse board

> **Partly superseded (2026-12-08):** energy, voltage and the bench-board framing changed (#113, #116). Current requirements:
> the table at the top of `DESIGN.md`. Kept for the risk probes and bring-up tests, which still apply.

Interview restarted 2026-12-09 (owner asked whether the skill was followed; it wasn't). Answered rows say CHOSEN (owner). Cells marked **PROPOSED (Claude)** are defaults for the owner to accept or change.
Scope and reasoning: `SCOPE.md`. Control/trigger rules: `../docs/stimulus-scope.md` §8.

| Requirement | Answer | Notes |
| --- | --- | --- |
| What the board does | ARM + FIRE logic in, one energy-capped pulse out to two electrodes, VCAP sense back | PROPOSED (Claude). Topology: owner's idea, SCR capacitor discharge (#43, OPEN) |
| What rev A is | **The collar's pulse stage (the real circuit), laid out roomy** (95 × 83 mm) for now; a collar-sized layout of the same circuit comes later | CHOSEN (owner, 2026-12-09): "It's a collar board, but I like the roomy framing." So the circuit's requirements are the collar's (outdoors, on an animal); only the size is relaxed for rev A |
| Energy per pulse | OPEN (owner, 2026-12-08: "I don't know" whether 1 J is per pulse or per shock). Rev A carries both by fitting: C6 + C6B = 15 µF, ~0.73 J per pulse at 312 V (#121, 2026-12-10; was 16.8 µF / 0.82 J); C6 alone = 10 µF, ~0.49 J; C6B alone = 5 µF, ~0.24 J | INF from the fitted values; not re-asked |
| Is a breakout board or perfboard enough? | Perfboard for stage 0 (bench proof); PCB for collars | PROPOSED (Claude); owner to confirm stage 0 |
| Size target, and which edge is the hard limit | OPEN | Fits the collar box; est. ~30 × 40 mm (1.2 × 1.6 in), INF |
| Wire edge | Logic + VBAT on one short edge; HV secondary leaves the opposite edge | PROPOSED (Claude): deliberately not the skill's one-edge rule, to keep HV away from logic |
| Antenna / radio / SIM end | None on this board | Keep clear of the collar board's LoRa/GPS antennas |
| Mounting | 2 holes, rounded corners; potted or coated in the collar box | PROPOSED (Claude) |
| Sealing | **Rev A: not coated** (bench, dry indoor air). **The collar: conformal coating in a sealed box** | CHOSEN (owner, 2026-12-09): "we slightly relax the first board we order, it won't be coated, but it's a really good idea". Consequence: rev A's full-voltage bring-up runs on a bare board, knowingly; the spacing was drawn to IPC-2221B B2 (external, **uncoated**), so the layout already assumes no coating (B2 value still to confirm from the standard, known open item) |
| Temperature range | **Every part rated -40 to +85 °C (-40 to 185 °F), rev A included** | CHOSEN (owner, 2026-12-09), after the °F explanation: 185 °F is the standard industrial part rating, not expected weather (a sealed black box in sun ~150-160 °F, INF); the cold end is the real limit. To change on rev A: J1, J3 (JST, -25 °C) and D20 (LED, -30 °C) |
| User-handled parts | Electrode leads, the 5-wire logic/power header | 3D access check for both |
| Power source and rails | **Shares the collar's one Li-ion cell** with the Wio Tracker L1 (MCU, LoRa, GPS), 3.0-4.2 V; logic 3.3 V | Cell sharing CHOSEN (owner, 2026-12-09). Follows from it (PROPOSED, Claude): firmware doesn't charge during a radio transmit; the board's own bulk capacitance keeps the MCU from browning out; check the cell's protection allows 0.8 A peaks |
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
- Touches an animal -> energy ceiling, fail-safe (no hardware rate limit: owner 2026-12-08):
- Outdoors on an animal -> temperature, water, vibration:

## What working means (bring-up tests, decided before layout)
Draft in `SCOPE.md` §6 (T1-T10, multimeter except T10). Copy here once the owner agrees. Changing one later needs a
dated reason in `STATE.md`.

| # | Do | Measure / observe | Pass |
| --- | --- | --- | --- |
| T1 | Unpowered, meter across VBAT-GND and across C | resistance | > 1 kOhm (no short) |
