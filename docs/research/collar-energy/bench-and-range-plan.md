# Wio Tracker L1 vs Heltec T096: GPS power, duty cycle and LoRa range (test plan)

2026-12-13 · PROPOSED (Claude) · PLAN "Next" item 2, decisions #136 (comms settled by measuring range and LTE) and
#139 (power decisions wait for measurements).

## The two boards (published figures, not measured)
| | Seeed Wio Tracker L1 | Heltec Mesh Node T096 |
|---|---|---|
| MCU / radio | nRF52840 / SX1262, up to 22 dBm | nRF52840 / SX1262 **plus a PA, up to 28 dBm** |
| GNSS | Quectel L76K, L1 only | Unicore UC6580, **L1 + L5** |
| GNSS current | ~41 mA tracking (Seeed) | 40 mA acquiring and tracking at 3 V, 5 µA backup; hot start 2 s, cold 26 s (Unicore datasheet) |
| GNSS antenna | active patch, in the box | LDS antenna on the board; IPEX if a resistor is moved |
| Battery / solar in | JST 1.0 mm (Seeed datasheet) / 5 V max | SH 1.25 mm / solar connector, input limit not published |
| Screen | none on the Lite | 0.96" TFT: must be off for every power test |
| Our firmware | runs: GPS and radio (2026-12-25) | builds as base radio and as a bench-only collar (no buzzer); both start, and the collar build passed a walk (2026-12-25) |
| Price | $28.90 (Seeed) | $30.90 (Heltec store) |

On paper the two receivers draw about the same, so neither is the ~7.5 mA receiver that closes the solar gap in
`docs/research/collar-energy/options.py` (200 × 200 m paddock: 624 mAh/day of GPS at 41 mA vs ~203 mAh/day from the
P123). What the comparison can still settle: which one really draws less, which one gets back to a fix faster after
sleeping (that sets how much a duty cycle saves), which is more accurate (L5 should help near trees and buildings),
and whether the T096's PA buys range worth its battery.

## Are the power estimates right? (rechecked 2026-12-13)
The arithmetic is right: `options.py` reproduces 624 mAh/day of GPS for a 200 × 200 m paddock at 41 mA, against
203 mAh/day of harvest. But that pair is one scenario built on four unmeasured inputs, and they lean different ways:

| Input | Used | Which way it could be off |
|---|---|---|
| Receiver current | 41 mA (Seeed, L76K with active antenna) | Either way. The T096's UC6580 sheet says 40 mA. Bench A2 settles it in an afternoon |
| Sun | 2.5 equivalent sun-hours a day | **Pessimistic outside winter.** A tilted panel near Amarillo gets ~3.6 kWh/kWp/day in Dec-Feb and ~7.6 in Jun-Aug (profilesolar.com). At 7.6 the same P123 gives ~616 mAh/day, about the whole 4 ha GPS load; at 3.6, ~292. A flat collar roof does worse in winter than a tilted panel |
| Time near the fence | Cows spread evenly over the paddock, so half the day within 30 m of a 4 ha fence | Either way. Cows bunch at water, shade and along fences; only a real GPS track answers it |
| Time to a fix after sleeping | 5 s (hot start) | **Optimistic if the GPS loses its backup supply when switched off.** Then each wake is a cold start (~26-30 s) and the 4 ha case rises from 624 to ~816 mAh/day; the 1 km paddock from 192 to ~387. Bench A3 settles it |

So: not wrong, but a worst-month picture, and one input (fix time) could make it worse. The older figure in
`tools/battery_budget.py` and `hardware/collar/bom.py` (~46 mAh/day, "~100 days with no sun") is the one that is out of
date: it assumes 25 mA and only 1 hour a day near a fence, which the firmware's 3-zone always-on band doesn't allow in
a small paddock. The biggest lever is a design choice, not an estimate: GPS on at 1 Hz whenever a cow is within 3 zone
widths (30 m) of a fence. The bench numbers say how much that choice costs on each board.

## What to buy
| Qty | Item | ~$ | Why |
|---|---|---|---|
| 1 + 1 | Wio Tracker L1, Heltec T096 | 60 | **In hand 2026-12-23** (owner) |
| 1 | **INA219 current sensor breakout** (0.1 Ω shunt; the INA226 is the same idea at 4× finer steps) | ~10 | Logs battery current from the base Pi over I2C, `tools/ina219_log.py`. Counts mA and adds up mAh over hours or days |
| (1) | Nordic Power Profiler Kit II (PPK2), optional | ~97 | Only if a trace needs the shape of a burst or a reliable sleep reading; see below |
| 2 | 3.7 V LiPo, ~2000 mAh. **Plugs differ:** Wio 1.0 mm 2-pin JST (Seeed datasheet; newer batches include a cable to 2 mm), T096 1.25 mm 2-pin | ~20 | One per board. **Check the polarity against each board's silkscreen first;** cheap packs are often reversed, and the two boards may differ |
| 1 | 2-pin pigtails, 1.0 mm and 1.25 mm (packs) | ~7 | Battery-to-INA219 and Fluke jumpers without cutting a pack |
| 2 | Printed radio box (`hardware/collar/mockup`) or clear food boxes + a 1-gallon water jug | ~5 | Boards on a post in the rain; the jug stands in for a cow's neck beside the antenna |

**Core total ~$100** with the INA219 (~$195 with a PPK2).

**INA219 measurement limits.** The usual 0.1 Ω shunt gives 0.1 mA steps. The logger alternates nominal 68 ms averages of
shunt and bus voltage. A short current burst can fall in a bus conversion, so verify radio-event charge separately
before using this setup for burst energy. The logger estimates charge over accepted polling intervals and excludes gaps
longer than two nominal conversion pairs and readings at the configured shunt limit. Use `quality`, `elapsed_s`, and
`covered_s` to compare the coverage of two runs. Unix time aligns notes. Elapsed time drives the charge calculation.
Choose a new output filename for each run. [INA219 datasheet, ADC settings](https://www.ti.com/lit/ds/symlink/ina219.pdf).

Before comparing boards, log a known steady load and compare the INA219 mean and estimated mAh with an independent
meter and elapsed time. Check the two boards with the same shunt and setup. For sleep current, use the Fluke on µA
with GPS off and radio idle. The budgeted 50 µA idle would account for 1.2 mAh/day and is half an INA219 step.

Later, not for this test: a P123 panel ($14) plus the 5.1 V clamp for the solar test; a Grove LIS3DHTR ($4.30) for
the still-gate.

## One firmware for a fair comparison
Our firmware runs on both boards (GPS and radio, 2026-12-25), and the T096 collar build is bench only. **Stock
Meshtastic runs on both** (both are sold as Meshtastic nodes), so the first comparison runs on Meshtastic, set the same on both: screen off, Bluetooth off, same position interval, same radio
settings. GPS current is read as the difference, board with GPS on minus the same board with GPS off, so Meshtastic's
own overhead cancels. Meshtastic's Range Test module logs every packet with RSSI, SNR and position to a CSV. The
phase-1 bench plan already allows stock Meshtastic for checks like this; it never ships (#22).

Our own firmware then repeats the key numbers on the Wio (and on the T096, which our firmware now builds for).

## Software before the boards arrive
1. **Time to first fix on the Wio** (PR #147): `gps on`, then `gps` alone reports milliseconds until the first valid driver callback,
   with satellites and HDOP (collar README, step 5).
2. **`tools/ina219_log.py`** (done): CSV of mA, battery volts and running mAh, a summary line a minute.
3. **`options.py` takes measured inputs** for each board (after the bench): tracking mA, asleep mA, the A3 curve.
4. **T096 port: done for the bench (2026-12-13).** Board file `firmware/boards/heltec` (pins checked against Heltec's
   schematic, not on a board): base radio and a collar without a buzzer, so never on a cow.

## A. Bench, one afternoon per board (INA219 in the battery lead, open sky, same spot)
INA219 between the battery and the board's battery plug, logged from the Pi; USB unplugged (USB powers the board and
hides the battery current). On the Wio, `gps on` can be typed before unplugging; `gps` reads the time to first fix once the USB lead is back.

| # | Test | How | Record, per board |
|---|---|---|---|
| A1 | Asleep, GPS off | GPS disabled, screen off; Fluke on µA in the battery lead | µA; the budget assumes 50 µA |
| A2 | GPS acquiring and tracking | GPS on outdoors, 10 min logged | Average over the first 30 s; steady after 2 min. Repeat at 3.4 V (low battery) |
| A3 | Time to fix after being off | Off for 10 s, 30 s, 2 min, 10 min, 1 h, 4 h; 5 tries each; plus 3 starts after pulling the battery | Seconds to first fix, seconds to HDOP under 2, **mAh used to get there** |
| A4 | Radio cost | One report a minute, the other board listening; 20 dBm on both, then the T096 at 27 dBm | mAs per packet. SF9/500 kHz, then SF8 |
| A5 | GPS under cover | A2 and two A3 points with the board under a lid-sized plastic sheet and beside the water jug | Time to fix and fix rate vs open sky |

A3 matters most. If switching the GPS off also drops its backup supply, every wake is a cold start (~26 s on the
UC6580's sheet, likely similar on the L76K), and a schedule that sleeps the GPS saves little. The curve shows which
board keeps its hot start and where sleeping stops paying. The Wio's firmware switches the L76K's own supply
(`gnss_power`); whether its backup pin stays powered is unknown until this test.

## B. Accuracy and duty cycle
**First measurements, T096, GPS always on (2026-12-25, one site, positions kept private):**
- Still in a box outdoors, 17:31-20:16, 21-35 satellites, a reading about every 5 s over the radio: distance from the
  median position 2.3 m median, 4.8 m at 95 %, 5.4 m at 99 %, 5.7 m at worst; largest step between readings 1.0 m. It
  drifts slowly and doesn't jump. The first 30 minutes alone showed only 3.4 m at worst, so short runs flatter it.
- **Run time, GPS always on:** 23 h 25 min from first battery packet on a 3000 mAh (11.1 Wh) cell, then unplugged by
  the owner, **not run flat**, so a lower bound: average draw under about 128 mA if it was full and all usable (not
  checked). A send about every 5 s, the receiver always listening. No restart; overnight 6,193 of 6,413 packets heard,
  longest silence 20 s. The board sends no battery level in `ping`, so how much was left is unknown.
- Walking beside the owner's phone: 1.8 m median apart, 7.4 m at worst (31 moments); 3.5 m median with 8 satellites or
  fewer, 0.8 m with more. Two receivers compared with each other, not with a surveyed point.
- Not covered: trees, buildings, a collar on an animal, a duty-cycled GPS, the Wio's receiver.

- **24 h side by side** on the same post, both boards logging positions every second: 95 % error radius for each (this
  sets the zone width) and gaps in fixes. Same sky, same day, so the difference is the boards.
- **Duty cycle, calculated:** `options.py` reruns today's schedule, 1 s warm wakes, the still-gate (40 % still,
  assumed) and a ~7.5 mA receiver for the 100 × 400 m, 200 × 200 m and 1 km paddocks, with each board's A1-A3 numbers.
- **One check of the model on our firmware (Wio):** provisioned with a drawn fence, 24 h on a post, INA219
  logging. Once deep inside the paddock (over 500 m from the line), once inside the always-on band. Pass: measured
  mAh/day within ±20 % of the model. Outside that, fix the model before any receiver or panel decision.

## C. Range day (one day on your pasture)
With one of each board, each takes a turn as base: Wio base and T096 collar, then swap. That measures both boards
sending and receiving.

- **Base:** on USB to a laptop at the planned base site; antenna at 2 m (truck roof), then as high as a ladder or pole
  gets (~6 m). Height is the cheapest range there is.
- **Collar:** on a pole at 1.1 m (neck height) in its box, water jug on the side away from the base. At every third
  spot also at 0.5 m: a grazing cow's head is down for hours.
- **Spots:** 0.25, 0.5, 1, 2, 3 and 5 km, your farthest pasture corner, and three shadowed spots (behind a rise, down
  a draw, behind a tank or barn).
- **At each spot:** 2 min each at SF9 and SF8 (500 kHz, 20 dBm), a packet every 5 s; then swap boards and repeat; at
  the far and shadowed spots one more run with the T096 at 27 dBm. Then lock the phone to LTE, hold it at collar height
  and note bars and RSRP (#136).
- Our own firmware's range check runs with one of each: Wio collar, T096 base (`FC_BOARD=heltec_mesh_node_t096
  tools/build_collar.sh base`, radio set for ~20 dBm out).

**Pass:** at every spot cows use, 95 % or more packets through with SNR at least 6 dB above the limit (SF9 -12.5 dB,
SF8 -10 dB). Short of that: a taller base, the T096's PA, a repeater, or the LTE alternative.

**What to expect (calculated, not measured):** SX1262 sensitivity is about -123 dBm at SF9/500 kHz and -121 dBm at SF8,
so SF9 buys ~2.5 dB; the T096 at 27 dBm buys 7 dB on its uplink only. At 20 dBm with simple antennas, a flat-ground
two-ray model gives roughly 1.5 km (base at 2 m, 15 dB lost to the cow and margin) to 4 km (base at 6 m, no losses).
Draws and breaks in panhandle country can cut that sharply, so the shadowed spots matter more than the long shots.
The PA costs current: measure it in A4 before counting the range it buys.

## Choosing a board
The board that wins A2 + A3 (less mAh per useful fix) and B (smaller error radius) is the better collar, unless its
range in C fails a spot the other passes. A T096 win means finishing its collar build (it has no buzzer)
and new pad checks for the pulse board (the pin map is for the Wio). If both draw ~40 mA, #139's real question stays the receiver, and this result goes to
you with the numbers.

## What comes back to the repo
- A and B numbers per board, dated, in `docs/research/collar-energy/README.md`; `options.py` rerun.
- Range table (spot, distance, heights, board, SF, delivery %, RSSI, SNR, LTE) in a new research note; raw CSVs stay
  out of the repo (real locations).

## Safety and rules
No pulse board and no animal. 915 MHz, 500 kHz: the single-channel case `FC_LORA_BW_KHZ` notes for FCC 15.247; the
T096 at 27 dBm stays under that rule's 30 dBm with a stock antenna (not a legal opinion; regulations are parked).
Protected LiPo only, never charged in a closed box in the sun.

Sources: Seeed Wio Tracker L1 wiki; Heltec T096 product page (heltec.org/project/t096); Unicore UC6580 datasheet R1.5;
Seeed's L76K figure via `docs/research/collar-energy/README.md`.
