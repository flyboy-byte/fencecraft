# Lessons — Open Pasture pulse board

Every mistake caught on this board, with when and what caught it. At bring-up and after each order, propose the ones
that would help any board as a line for the `pcb-design` skill (see its "Lessons back to the skill" section).
Sent 2026-12-10: every general lesson below up to that date (stock, driver, shunt loop, KiCad 10 rules, fab zip,
FAIL-exit-0, idealised sim, divider, clamp current, prune, pin names, clones, scripted edits, GND islands, release letter).

| Date | Stage | What went wrong or nearly did | What caught it | General? | Sent to skill |
| --- | --- | --- | --- | --- | --- |
| 2026-12-08 | Parts | v0's charger (LT3750) was picked from a stock snapshot on 2026-11-26; live stock 12 days later: 3 | Live stock check at sprint planning | Yes: check live stock at the parts stage and again before release, not only when picking | Yes, 2026-12-10 (toolbox pcb-design) |
| 2026-12-08 | Schematic | FIRE driver (emitter follower fed from the FIRE edge through 10 nF) decays in ~100 µs and sags under load: 9 Marx opto LEDs got ~10 mA for tens of µs (MOC3052 needs 12.5 mA at -40 °C for >= 100 µs); SCR gate ~31 mA cold vs 2 × 24 mA. Hidden because marx_trigger.py drove the optos from ideal 5 V sources and system.py's SCR fired on gate voltage with no gate junction | Reading the rendered datasheet temperature and pulse-width curves against the real driver, part by part | Yes: check every trigger path's current at the cold, low-battery corner from the real driver with the load's junction modelled; a sim that drives a stage from an ideal source says nothing about the stage that drives it | Yes, 2026-12-10 (toolbox pcb-design) |

## 2026-12-08: the delivery shunt was bypassed in the netlist (A and F)
`gen_sch.py` put the output transformer's S2 and electrode 2 both on net E2, with the 0.1 Ω shunt hanging off E2 through
a 0 Ω link. The pulse current would never flow through the shunt, so HIT (pulse delivered) would always read 0 and every
pulse would log as a misfire. The system sim wired it correctly (load to ground, secondary end through the shunt), so
every sim passed while the netlist was wrong. Caught by tracing the secondary current loop by hand before layout.
Lesson: the self-check tests connectivity, not current paths; trace each high-current loop pad to pad against the sim
netlist before layout.

## 2026-12-09: board A layout
- KiCad 10 reports a net's class as `HV,Default`, so DRC rules written `A.NetClass == 'HV'` never fired; the first DRC
  was clean for the wrong reason. Caught by moving an LV part onto the HV trunk in a copy and seeing no violation. Use
  `A.hasNetclass('HV')`, and test every custom rule with a deliberate violation. General: yes (skill, custom DRC rules).
- Net classes set through the Python API live in the project file, not the `.kicad_pcb`: `kicad-cli` DRC saw none until
  the generator wrote `stimulus_a.kicad_pro`. General: yes.
- The shipped `finish_routes.py` uses one 0.25 mm clearance for every net; it threaded an LV trace 0.6 mm from a 330 V
  pad. Added `CLEAR_BY_NET` (project copy) so HV/MV copper keeps its class gap. General: yes (skill script).
- easyeda.com refused requests (403) mid-run; the pcbparts parts server's `jlc_get_pinout(footprint=true)` gave the same
  EasyEDA pads and pin names. General: yes.

## Round 1 (2026-12-09)
- **A fab zip is not byte-stable by default.** KiCad stamps dates in Gerber/drill/job files and zipfile stamps times, so
  the hash in `last_run.json` never matched a rerun. Caught by the round-1 audit (CL1). Fixed: dates stripped, fixed
  zip timestamps (`gen/fab_a.py`).
- **Freerouting differs run to run.** One run in four left a connection open. The generator now retries up to 4 times
  and keeps the first with 0 errors and 0 unconnected, then removes router vias and stubs that DRC calls dangling.
- **KiCad's fab-layer plot is unreadable for 0805 parts** (names inside pads). The assembly drawing is drawn from board
  data instead (`gen/assembly_a.py`).
- **`A.NetClass == 'Default'` is not "low voltage" in KiCad 10.** Every class also carries Default, so the LV test matched
  HV and MV copper too, and the later MV3-LV rule (0.6 mm) overrode HV-MV3 and MV1-MV3 (1.25 mm). DRC stayed clean, so
  nothing showed. Caught 2026-12-09 when round 2 (F5) asked for an HV-MV3 case in `checks/rules_fire.py` and it didn't
  fire. Fix: LV = none of the named classes. Write a fire case for every rule, not a sample.
- **A courtyard exemption covers whatever crosses the courtyard.** `intersectsCourtyard` exempted any track passing
  through Q4 or T1, not only the part's own copper. Now limited to the part's own nets; a fire case proves a foreign
  track still fails (round 2 F5).
- ~~**A pcbnew object made in a helper can vanish.**~~ Wrong guess (2026-12-09): keeping a reference didn't stop the
  flaky foreign-track case. **The real cause: KiCad's DRC reports only the first error on each track** unless run
  with `--all-track-errors`, and which error is "first" varies between runs. A mutation that breaks two rules passed or
  failed by chance. Now every DRC call in `checks/` passes the flag; 6 of 6 runs pass under a clean environment.
- **A test track that touches copper joins that net.** The first HV-HV rules-fire case laid an SW track across C6B's
  HV pad; the saved copy put it on net HV, so DRC had nothing to report and the case "failed" for a reason that had
  nothing to do with the rule. Place mutation copper on a stretch with no other copper, and check the net after saving.
  (Round 3, 2026-12-09.)
- **A script that prints FAIL and exits 0 passes the runner.** `sim/marx_system.py` did; `run_all.py` now treats a last
  line starting FAIL as a fail (round 3 GP3-04).
- **A sim that idealises the block in question proves nothing about it.** `sim/system.py` modelled the ARM charge pump as
  an ideal 4.5 V source, and its OV-cut and interlock passes rested on that. The real pump (two Schottkys off a 3.3 V
  wave) gives ~1-1.5 V, below the comparator's supply minimum and far below the reference's bias. Four layout audits
  never saw it; the first part-by-part datasheet pass did (2026-12-09). Model the real circuit where the doubt is.

- **2026-12-09 — DRC's "dangling" list can name pieces of a real route.** `drc_prune()` in `gen/gen_board_a.py` removed what
  KiCad called dangling, three passes in a row; the third cascade ate 5 pieces of the ARM route and left J1 unconnected on
  all 4 routing attempts. Caught by the generator's own unconnected count; found by re-running the steps one by one with
  a DRC after each. Fix: undo a prune pass that raises the unconnected count. Lesson: any clean-up that deletes copper
  checks connectivity after itself.
- **2026-12-09 — fix the model, then the design.** The system sim's 4.5 V ideal pump hid three bugs (P1-P3). Its
  replacement is a Thevenin fit to the real pump deck (`sim/pump_thevenin.cir`), checked at four loads.
- **2026-12-09 — pin names made of symbols vanish.** `norm()` in `checks/jlc_rotation.py` strips everything but letters and
  digits, so an LED whose EasyEDA pins are "+" and "-" fell back to pad-number pairing and got a 180° turn: reversed on
  the board. Caught by comparing the new part's correction with the old part's (the old one paired by its cathode band).
  Any part swap: diff `checks/jlc_rotation.json` before and after, and explain every change.
- **2026-12-09 — clones can number the same lands the other way.** CJT's GH-compatible header numbers pin 1 where JST's
  footprint has pin 6. Pairing by number gave a 180° turn with the mounting tabs 3.45 mm off; the offset limit caught it.


## 2026-12-09: a sim divider 0.4 % off the board hid inside a "pass" until the scale changed
- **What happened:** the system sim's VCAP divider top was 11 MΩ; the board's is 4 × 2.74 = 10.96 MΩ. With R27 100k the
  sim's stop (2.81 V) landed at 311.9 V; after R27 became 82.5k the new stop (2.331 V) landed at 313.1 V. The F SPLIT rail
  tops out just under that, so ARM never stopped, the interlock (rightly) held FIRE off, and T3 failed with no pulse.
- **Caught by:** `run_all.py` (the advisory F SPLIT check flipped from pass to fail on a value-only change).
- **Lesson:** build the sim's sense divider from the same values as the generator, not a rounded number. And a charge
  target within a volt or two of where a rail tops out fails as "never fires", not as a fault: keep the target
  well under the charger's ceiling (the same point as STATE.md P12).

- **2026-12-09 — A reverse clamp across a discharge store is a power part.** D4 (US1M, 1 A) was chosen as "the store
  can't go negative" and its voltage rating checked, never its current. In a capacitor discharge into an inductive load
  the clamp carries the whole freewheel current from the moment the store reaches 0 V: 262 A peak, and with an open
  load the full store energy for ~24 ms. Caught by the engineering audit (E7-1), probing D4's current in the sim.
- **Lesson:** for every diode, ask what current it carries in each state, not only what voltage it blocks; and probe
  each part's current in the sim, not just the nodes the design is about.

## 2026-12-10: inline comments added by sed/string edits swallowed code (3 times in one session)
Appending `# comment` inside a line that continued (a dict line with more entries, a list closed by `],`) dropped C3,
then D5/D6/C3, then a comma. Caught by the placer ("no place for C3") and a SyntaxError. Fix: put comments on their own
line, and run `python3 -c "import ast; ast.parse(...)"` after every scripted edit to a generator.

## 2026-12-10: a GND pin can be routed and still be cut off (v1 H7-H13)
- What happened: DRC reported a GND zone island as 'unconnected' while every GND pad looked routed. The router had joined R29's and U5's GND pins to a small F.Cu pour island with no via. A via on every GND pin (H8) and a via at R29 (H9) both crowded the FIRE corner and opened other nets.
- What caught it: listing each GND pour island with no via, and the pads and tracks touching it.
- What worked: one via where there was room (U5), and a fixed track from R29 to it; then routing the two nets that kept failing (CHGF, TRIG) first, locked. A post-route via search found no spot (the island was 2 mm tall, the board's via floor 0.6 mm).
- Rule: a stub or via check must see fixed routes as well as pads (H12 put GND stubs on DG and VCAP_ADC when a group moved); for shorts 0.25 mm is enough, DRC holds the HV/MV gaps.

- 2026-12-10: `release.py` burned a letter on release, so the first v1 release would have forced "C" for any later fix
  although nothing was built; and the release's own `fab/` files counted as design changes. Caught by: the owner
  ("Why couldn't we keep pushing updates to the same version"). Fix: a letter is used once ORDERED; an unordered release
  is replaced; `fab/` is ignored as a design change. Tested by re-releasing B (55c60b9 → dcd34dc).

## 2026-12-10: porting this board's lessons into the pcb-design skill found three more
- **`kicadtext.py` read one footprint from a KiCad 10 board.** Its pattern expected two-space indents; KiCad 10 writes
  tabs. `drift.py` still caught changes (it compares hashes) but its list of what moved came out empty. Fixed here and in
  the skill (97 of 97 footprints on v1). General: yes (sent to skill).
- **`release.py` missed an audit round on the first line of AUDIT.md** (never hit here: this file starts with a header).
  Fixed. General: yes (sent to skill).
- **A test via saved from Python takes the net of the copper it lands on.** The skill's new general `rules_fire.py`
  checks the net after saving; on v1 an HV via at the CAPKEEP centre came back as GF2 (class MV2). So this board's
  `HV-under-caps` case fires through the rule's MV2 term, not its HV term. Open: move that case's via to clear copper
  (any spot it lands on another net fails the check). Also open: `checks/generated.json` records board A only, so
  `drift.py` (and the release gate's drift step) does not watch v1's board for hand edits.
- **A part's terminal variant was checked against the wrong drawing (2026-12-11, caught by Codex CP4).** R35/R40's
  FOJAN FPM253…TML is the "L" large-electrode variant (2.1 mm terminals); STATE recorded the standard 0.95 mm and called the
  KiCad 2512 land a fit. Read the suffix table in the datasheet for every alloy shunt. Also: a full regen to change one
  land re-packed and re-routed most of the board; an in-place footprint swap (tracks checked identical) kept the reviewed
  copper.
- **A MOSFET was called "full on" from Vth alone (caught by Codex CP3).** With a source resistor the gate sees
  VBAT − I·R; check RDS(on) is specified at that Vgs, not at 4.5 V.
