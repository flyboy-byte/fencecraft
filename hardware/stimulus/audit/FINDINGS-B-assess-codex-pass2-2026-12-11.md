**yes-after-X — resolve PR #115's bench-test conditions; this follow-up finds a startup-interlock qualification, but no additional demonstrated reason to replace the released copper for an experimental bench build.**

# v1 assessment, second pass — Codex, 2026-12-11

**READ:** reviewed `main` at **`088ee72`**, full-repo mode B, using `review/PROMPT-assess-v1-2026-12-11.md` and the
PCB skill. Focus this time: actual ARM-pump startup, steady operation at the adaptive schedule's higher frequencies,
and temperature sensitivity. No design, firmware, state or decision edits. Shell/ngspice/PDF tools available; no hardware.

## Coverage

| Task | Status | Evidence |
| --- | --- | --- |
| TK1 Release / delta | OK within identity scope | **RAN:** board SHA256 prefix `ce8f9ffdc967`; all five released payload hashes match `RELEASE.json`. **READ:** same copper reviewed in #114/#115, so DRC/exports not repeated |
| TK2 Assembly / parts | PARTLY | **READ:** pump/interlock parts against `gen/gen_sch.py`; U5 manufacturer thresholds and Nexperia BAT54S temperature curves. No fresh whole-BOM or factory-preview review |
| TK3 Bench / timing | FINDING S1 | **RAN:** real-pump `sim/interlock_fix.cir`, early FIRE edges and a settled control; high-frequency and temperature probes below |
| TK4 Checks | PARTLY | **RAN:** targeted ngspice probes only; no manifest, firmware suite/build or full-system simulation |
| TK5 Claims | FINDING S1 | **READ:** STATE P3, engineering review E1/E11-3 and current T9; startup condition is not exercised by T9 |
| TK99 Beyond the list | Rejected hot-failure inference | **RAN / READ:** isolated a generic-diode temperature-model sensitivity; did not call it a real board failure |

**READ:** #115 remains open at review completion. The later main commits add below-range plateau handling and owner
choices on collar charge settings; they do not implement #115's C1/C2 corrections. This report does not repeat those findings.

## S1 · RISK: the pump-based FIRE interlock has an acquisition period after ARM starts

**READ:** `gen/gen_sch.py`, B4/B7: ARM drives R13/C7/D7; CHGF drives Q6 through R30. Q6 cannot clamp FT before the
pump has acquired enough voltage. `review/ENGINEERING-AUDIT.md` summarizes “FIRE only after ARM stops” as Q6 holding
FT low while CHGF is up. That steady-state condition is narrower than “FIRE is inhibited whenever ARM runs.”

**RAN:** used the committed `sim/interlock_fix.cir` with its real R13/C7/D7/C8, D8/C9/R15/Q5 loading, R290/C12/R29,
R30/Q6 and generic models. ARM starts from discharged pump capacitors at 40 kHz, 3.3 V, 1.71 µs high. FIRE rises
at the selected delay and stays high for 1 ms. Temperature 25°C. No component fault was introduced.

| FIRE delay after ARM starts | FT peak | Time FT exceeds 2.0 V |
| --- | --- | --- |
| 1 µs | 2.935 V | 43.17 µs |
| 100 µs | 2.954 V | 43.75 µs |
| 1 ms | 2.922 V | 42.66 µs |
| 5 ms, control | 0.123 V | none |

**READ:** fitted U5 is Diodes 74LVC1G17W5-7, C151394; its electrical table specifies VT+ max **2.00 V at VCC=3.0 V**.
**INFERRED:** for a 3.0 V cell, these early FT pulses cross the buffer's guaranteed rising threshold for tens of
microseconds; the interlock does not suppress them as it does the settled control. These sampled offsets do not
establish a universal acquisition-time bound over parts, phase, frequency or temperature.

**Condition that matters:** **INFERRED**, a store that still holds energy when ARM restarts, plus an unexpected early
FIRE edge. With an initially empty store, this result alone does not establish a material stimulus. With a precharged
store, “ARM is running” by itself is not a hardware guarantee that the edge is blocked. This probe measured FT, not
SCR conduction, delivered energy or an actual fault in the Wio. It is therefore a RISK, not a demonstrated order-blocking PCB bug.

**READ:** current T9 injects FIRE only after VCAP reaches about 67 V, long after startup on a normal charge. It verifies
the settled interlock, not this acquisition period. The already documented FIRE-glitch window *after ARM stops*
(E1-4) is a separate timing direction; it does not cover this restart case.

**Smallest fix (PROPOSED):** qualify the interlock claim and keep FIRE low through startup/restart as an explicit driver
requirement. Add a timed early-edge/restart case with an independently observed precharge condition to the reviewed
bench protocol; do not claim T9 covers it. Do not infer that a fixed 5 ms delay is qualified from one control point.
If blocking an arbitrary FIRE edge from the very first ARM cycle is required independently of firmware and residual
charge, the hardware architecture needs a separate review before treating that stronger guarantee as met. This pass
has not established that such a redesign is necessary for the limited bench purchase.

## Checked and found holding, within the model

**RAN:** settled interlock probes at the adaptive schedule's representative endpoints:

| Cell / store | Requested ARM frequency | CHGF at 25°C | FT peak at 25°C | FT peak at −40°C, Bf=40 |
| --- | --- | --- | --- | --- |
| 3.0 V / empty, bench rate | 40.0 kHz | 1.578 V | 0.069 V | 0.065 V |
| 3.0 V / 312 V | 428.6 kHz | 1.936 V | 0.061 V | 0.056 V |
| 3.7 V / 312 V | 508.2 kHz | 2.039 V | 0.059 V | 0.055 V |
| 4.2 V / 345 V | 561.5 kHz | 2.096 V | 0.058 V | 0.054 V |

**INFERRED:** these points do not reproduce a settled-interlock failure from increasing the ARM frequency. They use
ideal requested waveforms from `charger.py:f_sched`, not measured or clock-quantized Wio output; −40°C/Bf=40 is a
sensitivity corner, not a manufacturer-qualified transistor model or a full tolerance sweep.

## Hot-temperature lead: checked, not reported as a hardware failure

**RAN:** at +85°C the repository's generic `.model DSK D(Is=1e-6 Rs=2 N=1.05 Cjo=10p)` collapses CHGF to **4.43 mV**
and permits FT **2.947 V** at the bench rate. Isolating that model at 3 V reverse bias gives **1.241 mA** leakage.
**READ:** the fitted D7's [Nexperia BAT54S datasheet](https://assets.nexperia.com/documents/data-sheet/BAT54S.pdf),
p3 Fig.2, shows typical +85°C reverse leakage around **20 µA at 3 V** (approximate graphical reading), not 1.24 mA.
Those typical curves are not worst-case guarantees; D8 is also a different manufacturer's single BAT54W.

**RAN:** a deliberately unqualified sensitivity model (`Is=0.25u`, `Eg=0.69`, `Xti=2`, other diode parameters unchanged)
restores CHGF **1.431 V**, FT **0.084 V** at +85°C; its 25°C control gives CHGF 1.557 V, FT 0.070 V.
**INFERRED:** the hot conclusion depends strongly on the unqualified diode-temperature model. Neither run qualifies
hot hardware. I rejected “the board's interlock fails at +85°C” as a finding; any temperature sign-off needs fitted-part
models or measurements, not an unexplained generic-model extrapolation.

## Reproduction / limits

**RAN:** session scripts and outputs: `/tmp/fc-v1-pass2-evidence/{startup_width2.py,startup_probe.json,pump_probe.py,pump_probe.json,temp_sensitivity.py,temp_sensitivity.json,diode_reverse85.cir}`.
The startup result can be reproduced from the committed template without changing the design:

```python
# Run from the repo root; replace delay for each row. No repository writes.
from pathlib import Path
import subprocess
s = Path('hardware/stimulus/sim/interlock_fix.cir').read_text()
tf = .001
s = s.replace('VARM arm 0 PWL(0 0 1n 0)',
              'VARM arm 0 PULSE(0 3.3 0 20n 20n 1.71u 25u)')
s = s.replace('{tf}', str(tf)).replace('{tm0}', '0').replace('{tend}', str(tf + .0002))
s = s.replace('.control', f'.tran 5n {tf + .0002} 0 5n\n.control')
s = s.replace('let tend2', f'meas tran trise WHEN v(ft)=2.0 RISE=1 TD={tf}\n'
                          f'meas tran tfall WHEN v(ft)=2.0 FALL=1 TD={tf}\nlet tend2')
Path('/tmp/v1-startup.cir').write_text(s)
subprocess.run(['ngspice', '-b', '/tmp/v1-startup.cir'], check=True)
# ftpk is the peak; tfall-trise is the reported time above 2.0 V.
# At the blocked control point, the two crossing measurements are absent, as expected.
```

**READ / limits:** this is a focused follow-up, not another independent qualification of all 51 purchased part numbers.
No physical measurements, charging-from-empty waveform/energy observation, startup SCR-current simulation, factory
preview, new copper inspection, DRC rerun, actual ADC or GPIO test, full suite or board-manifest run. The release identity
check lets earlier manufacturing evidence carry forward; it does not expand its coverage.

## Triage (owner / Claude)

| Finding | Status | Where it went / why |
| --- | --- | --- |
| S1 | noted, no change (Claude, 2026-12-11) | The collar firmware already keeps FIRE low through ARM start: the sequencer sends FIRE only in SETTLE, ≥ 80 ms after ARM stops (`stim.cpp`), never while charging. The interlock is a backstop for a firmware fault, not the first line; its startup gap is recorded here. Bench T6 types `fire` by hand well after start, so it tests the settled interlock only, as Codex says. No copper change |
