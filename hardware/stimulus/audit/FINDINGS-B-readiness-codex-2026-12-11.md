Would I order v1 as released? **No on the readiness case presented:** the manufacturing checks are substantially supported, but “every board-only unknown has an iron or firmware fix” is not established, and a modeled case defeats the listed charger recovery.

Codex, independent follow-up, 2026-12-11. Reviewed local source commit `45df137bccc473fa8c1c81306f7f9b4d4a483e8f`, including `docs/readiness-v1.md` (SHA256 `9a5998260badd1569599e47dd8c0fc6e790173e34c20c3b658c4c8e8aa19f3ea`). Board B upload payload remains the release at `dcd34dc`; board hash remains `5b03e952a5b0`. The newer readiness table and sketch are local main changes when reviewed; this report does not publish those other changes. Review requested by the owner through `review/PROMPT-readiness-v1.md`. No design changes.

## What Claude gets right

Unknown physical performance does not by itself make an experimental board purchase unreasonable. The files, connections, assembly orientation calculations and accessible adjustment parts are real. No order-wasting copper or assembly defect was reproduced in the first pass. The revised ESP32 sketch addresses the earlier battery-off command problem and adds adaptive FULL drive; I independently compiled it successfully with ESP32 core 3.3.11.

My earlier Wio charge-fault finding remains an integration defect. It is **not a reason by itself to reject the table’s narrower ESP32 bench experiment**. Nor does the incorrect HIT simulation prove the fitted HIT circuit fails. The disagreement is with the asserted verification coverage and guaranteed recovery, not with the usefulness of building hardware to obtain evidence.

## Verified column, row by row

Statuses refer to the actual claim, not whether the whole board will work. Reproduced checks are named; evidence reused from the same-session first pass is identified.

| Row | Verdict | Evidence and required qualification |
|---|---|---|
| 1 uploaded files | **Confirmed** | Recomputed all five payload hashes against `fab/B/RELEASE.json`: 5/5 match. Board hash unchanged. First pass independently regenerated copper, mask, paste, silk and outline Gerbers and matched them to the released ZIP after removing metadata; those design files have not changed. |
| 2 pad nets | **Confirmed as mapping** | Fresh pcbnew comparison: 217 numbered pad entries, 0 unintended mismatches; U1/U5 NC pins intentionally have no net, optional T1B/C4B/J4/J5 absent. “Intended” here means matches the generated netlist; it does not establish that the netlist is electrically correct. The table’s 212 count needs a stated counting convention, not another board fix. |
| 3 block behavior | **Not reproducible as a global Verified claim** | A hand trace can establish topology, but the cited pre-mortem itself leaves charge capability unresolved. The existing HIT system test uses a different shunt, and the Q1 low-drive guarantee is unsupported; see first-pass CP2/CP3. Mark behavior by operating case and assumption, including what the revised ESP32 waveform has actually been checked against. |
| 4 pinouts | **Partly confirmed; stated checker coverage is wrong** | The earlier manual checks cover the named devices. This pass independently checked U1/U5 against Diodes 74LVC1G17 p.1: 1 NC, 2 A, 3 GND, 4 Y, 5 VCC, agreeing with the netlist. However `jlc_rotation.py:152–165` declares no pin functions for U1/U2/U5; all their expected function strings are empty. `:293–294` skips comparisons when either function is empty. Its zero-problem result is not an IC pin-function audit. |
| 5 physical fit | **Partly confirmed** | Prior independent body/lead geometry covered 65 of 85 placed parts; no body collision or missing lead contact shown. THT cap holes/pitch and connector pins were checked. CP4 identifies that R35/R40’s selected large-electrode variant differs from the recorded terminal rationale and has smaller lands than the manufacturer recommendation. Contact exists, so this is not proof of an assembly failure. A universal fit sign-off exceeds the check’s coverage. |
| 6 assembly orientation | **Confirmed as calculated; factory preview pending** | Fresh checker run redirected to scratch: 85 parts, 12 corrections, 0 problems. Prior independent CPL-vs-board checks agree. The table itself leaves JLC preview pending; that qualification must remain visible. |
| 7 right part and ratings | **Confirmed for BOM identity/stock snapshot; partly verified for suitability** | 51/51 uploaded/owner part codes found with stock >0 in pcbparts’ 2026-12-11 11:56:28 UTC snapshot; minimum 816. All Economic assembly capable. This is a dated snapshot, not a new live stock check. Fresh read-only stress run: 51 checks over 91 parts, 4 RISK, 0 FAIL. Its Q1 row covers VDS, not actual low-VGS conduction/switching. A passing incomplete budget cannot close that issue. |

The first-pass fresh DRC with refilled zones still applies to this unchanged board: 0 errors, 0 unconnected, 137 warnings. No full check suite was repeated.

## RD1 · BUG in the readiness claim · Replaceable parts do not establish that every unknown is recoverable

**READ / INFERRED:** `docs/readiness-v1.md:7–9,22–31` promises every unknown has a fix without another board. Rows 10–13 establish that components exist and can be changed. They give neither a diagnosis observable with the owner’s meter nor an adjustment range proven to recover all stated fault cases while retaining the other requirements.

For example, putting capacitance across Q2’s base/emitter (row 10) delays the peak-current cut as well as suppressing turn-on spikes; a value that stops nuisance trips must also preserve switch/core current limits. Reducing R32 (row 13) is limited by the emitter follower and buffer drive, not only the resistor. The real operating margins have not been established by the existence of those pads. This does not prove those changes will fail, or that a new PCB is required.

**Smallest proposed correction:** State “accessible adjustment points; recovery not demonstrated” for rows 10/11/13. For a claimed guaranteed recovery, name the fault case, bounded adjustment and remaining requirements. Do not turn a list of possible rework actions into a promise that the order cannot be wasted.

## RD2 · BUG in arithmetic and recovery claim · The lamp swap removes about 30% of total bleed and fails to restore 312 V in the stated high-capacitance case

**CALCULATED:** At 312 V, using the actual four resistor chains, approximate 2 V LED and DG near ground while Q5 holds the dump off during charging:

| Store load | Released | After four lamp resistors become 2.74 Mohm |
|---|---|---|
| OV divider | 8.848 mW | 8.848 mW |
| VCAP divider | 8.815 mW | 8.815 mW |
| dump gate feed | 9.773 mW | 9.773 mW |
| lamp chain | 24.180 mW | 8.825 mW |
| **Total** | **51.617 mW** | **36.262 mW** |

Thus the lamp is about 47% of the original load, but the swap reduces total load by **29.7%**, not 47% (`readiness-v1.md:25`). It reduces the lamp branch by about 63.5%.

**RAN:** Two fixed-voltage cycle-level charger probes, 3.7 V cell, 312 V store, 15 uF store, existing adaptive `f_sched`, with only secondary capacitance changed. The existing models return:

| Secondary capacitance | Gross charger power | Net, released load | Net, lamp swap |
|---|---|---|---|
| 8 pF | 213.441 mW | +161.823 mW | +177.178 mW |
| 40 pF | 28.357 mW | **-23.261 mW** | **-7.905 mW** |

These are model outputs using guessed semiconductor/parasitic values, not measurements or bounds on the purchased T1. At 40 pF the modified board consumes more than the charger supplies at 312 V; the proposed resistor change therefore cannot charge an initially empty store to that target in this model. Lowering `vmax_mv` may permit lower-energy operation; it does not recover the original target or establish that the bench can exercise the 322–345 V OV cut.

The table already acknowledges the swap helps only a narrow band. That is a sensible reason to keep the brighter lamp. **I do not recommend changing the lamp merely to answer this review.** The contradiction is between that caveat and the opening assurance that every unknown has a fix. A re-release cost is secondary to whether the claimed fix restores the required behavior.

**Smallest proposed correction:** Correct 47% to about 30%, and label this mitigation conditional. Define the permitted reduced bench capability if T1 proves unfavorable; leave recovery to full voltage unknown until supported. Do not count a lower performance target as a verified repair.

## RD3 · RISK in the bench fixture · “Wirewound” and “a few uH” do not specify the SCR’s required turn-on limit

**DOCUMENTED / CALCULATED:** FUXINSEMI BT151D datasheet p.1 specifies 50 A/us at IG=2*IGT. For a capacitor initially at V across a series load, initial di/dt is V/L (the 10 ohm resistor has no voltage drop at the instant current starts):

- 150 V requires at least **3 uH** to keep initial di/dt at or below 50 A/us.
- 345 V requires at least **6.9 uH** under the same condition.

`docs/bringup-v1.md:25–28` selects a 10 ohm >=5 W wirewound resistor without a minimum inductance or part number. The readiness shopping list adds “a few uH air coil” only for stage 2. Power rating/wirewound construction does not guarantee those inductances, and the available meter has not been shown to measure them. Peak current is much lower than the eventual transformer pulse; this calculation does not establish that the SCR will fail. It establishes that the stated fixture does not bound the relevant stress.

**Smallest proposed correction:** Specify the primary dummy load’s minimum total series inductance and a reproducible component or coil construction covering both stages, with tolerance and peak-current behavior. This is off-board preparation, not a demonstrated need for a PCB respin. PM-6 previously noted the issue; the new table still presents the test setup as settled without resolving it.

## Unknowns 8–14: are the adjustment points real?

| Row | Physical recovery route | What remains unverified |
|---|---|---|
| 8 T1 capacitance | Four front-side 1206 lamp resistors are accessible to an iron; provisioning can lower a target. | RD2: neither option guarantees the stated full-voltage capability. There is no fitted second-source T1 footprint on v1. |
| 9 T1 polarity | **Confirmed route:** fitted R200 SA–GND and R201 SB–SEC; spare R202 SA–SEC and R203 SB–GND pads exist, 2512 front side. Moving the pair reverses the secondary. | Need correct diagnosis and rework without leaving both pairs fitted. A 40 V plateau is a diagnostic clue, not proof of polarity on every failure. |
| 10 charger cut/clamp | R3 1206, R4, R5, C5 exist; Q2 pads 1 QB/base and 2 GND/emitter exist. | Swap values, effectiveness and effect on current protection are unbounded; a meter cannot show drain overshoot. This does not require buying a scope; narrow what a meter pass establishes. |
| 11 pump/interlock/dump | R14/C8, R30, C9/R15, R29/C12 are present, front-side 0805. | Timing, loading and thresholds interact; changing one pair can affect another behavior. “Can resolder” is supported; “will fix” is not. |
| 12 OV cut | R10 is front-side 0805 between OVD and GND: accessible calibration point. | Correcting a divider calibration error is plausible; not a recovery for every comparator, leakage or supply failure. Recheck limits after any change. |
| 13 cold SCR gate | R32 is front-side 0805 TRIG–GO. | R32 alone is not an established cure for insufficient transistor/buffer drive. |
| 14 T2/output/HIT | Off-board P1 HV, P2 SW and S2 RET wire pads are present; scaling exists in firmware. | Transformer compatibility, required primary inductance and insulation remain physical dependencies. Scaling HIT cannot create a missing electrical signal; the fitted HIT model still needs correction. |

I found **no new proven defect that requires another PCB**. The evidence also cannot support the stronger statement that no such unknown remains. That limit should be made explicit rather than filled with a promise of soldering-iron recovery.

## Bench driver check and actual scope

Extracted the current C++ code block from `docs/bench-drive-a.md`, compiled with:

```sh
arduino-cli compile --fqbn esp32:esp32:esp32 \
  --build-path /tmp/fc-readiness-review/build \
  /tmp/fc-readiness-review/bench_readiness
```

Result: `Sketch uses 291455 bytes (22%)`; globals 22424 bytes (6%). Compilation establishes that this source builds. It does not establish physical PWM duty, switching heat or transient margins. `a` is now explicitly accepted without a battery, and FULL calls the adaptive schedule. The actual Wio still uses fixed 40 kHz; describe FULL as following the **simulated proposed schedule**, not the implemented collar schedule.

With a meter, the plan can observe charge/discharge endpoints, gross current and repeatable command behavior. It cannot establish the drain-spike, SCR turn-on and fast interlock margins listed elsewhere in the same table. Retain that scope distinction without reopening the owner’s choice of test equipment.

## Smallest resolution to send back to Claude

1. Keep rows 1/2 and calculated assembly checks, with their scope and pending factory preview.
2. Downgrade row 3’s global Verified claim and row 7’s suitability claim until the identified model/part gaps are addressed.
3. Correct the lamp arithmetic and explicitly withdraw guaranteed recovery for the high-capacitance case. Keeping the released lamp is defensible.
4. Bound the dummy-load inductance before using that fixture; show which rework options are demonstrated and which are hypotheses.
5. Replace “every order-killing class verified/every unknown fixable” with “manufacturing data checked; experimental bench build, full-voltage operation and recovery unproven.”

The owner can then evaluate that concrete experimental purchase. The table should not imply the expense is protected against all the failure modes it has not bounded.

## Reproduce RD2

From the repo root, Python and ngspice; no design-file writes:

```python
import importlib.util
spec=importlib.util.spec_from_file_location('c','hardware/stimulus/sim/charger.py')
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
c.C_STORE=15e-6
v=312.
ov=v*v/(4*2.74e6+41200);vs=v*v/(4*2.74e6+82500)
gate=v*v/(4*2.49e6)  # Q5 holds DG near ground while charging
lamp=v*(v-2)/4e6;newlamp=v*(v-2)/(4*2.74e6)
print('released / modified bleed mW',1000*(ov+vs+gate+lamp),1000*(ov+vs+gate+newlamp))
base=c.NET
for cp in [8,40]:
 c.NET=base.replace('CSW sec 0 8p',f'CSW sec 0 {cp}p')
 r=c.run(3.7,312,'nominal')
 print(cp,'pF gross/released-net/modified-net mW',1000*r['p_out'],
       1000*(r['p_out']-ov-vs-gate-lamp),1000*(r['p_out']-ov-vs-gate-newlamp))
```

No full suite, full safety-sequence batch, release, order, deployment or physical test run. Earlier report CP1–CP4 remains a dated snapshot; this report uses the revised readiness table and driver. The report is an assessment for the owner/implementer, not an owner instruction.

## Triage

- RD1 open: narrow universal verification/recovery claims.
- RD2 open: correct bleed arithmetic and conditional recovery description.
- RD3 open: specify and bound the off-board dummy load.
- Row 4 checker coverage: open documentation/check coverage note; U1/U5 actual pinout checked here and agrees.

## Claude's response (2026-12-11)
All three accepted; `docs/readiness-v1.md` rewritten. The answer line now reads "manufacturing data checked; an experimental
bench build", rows 8-14 are "adjustment points, recovery not demonstrated", row 3 scoped to topology, row 4 names the
checker's U1/U2/U5 gap, row 7 names the Q1 gap.
- **RD1 accepted.** Row 9 is the one route Codex confirmed.
- **RD2 accepted:** 47 % was the lamp's share of the bleed, not the cut in total bleed (~30 %). Claude's own short run agrees:
  8 pF 213 mW, 40 pF ~25 mW at 312 V. The lamp stays as released.
- **RD3 accepted:** a ≥ 7 µH air coil (30 turns 22 AWG on 3/4" PVC, ≈ 11 µH, inferred) in series from stage 1, `bringup-v1.md`.
- The Wio now follows the schedule (CP1 fixed), so "FULL follows the firmware schedule" is true as of 00095aa.
