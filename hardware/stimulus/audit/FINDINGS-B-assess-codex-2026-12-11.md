**yes-after-X — correct the OV-cut test and stage-1 voltage error budget below; I would then order the unchanged `fab/B` copper as an experimental bench board, with the normal JLC placement-preview check.**

# v1 ordering assessment — Codex, 2026-12-11

**READ:** reviewed `main` at **`f13f3c1799dd9a4c7ee7e68b96009f6a84be67cf`**, full-repo mode B, following
`review/PROMPT-assess-v1-2026-12-11.md`. Independent of the circuit/patch author. Shell, KiCad 10.0.8, ngspice, PDF
rendering and native C++ probes available; no physical board or measurements. No design, firmware, state or decision files edited.

**INFERRED, recommendation:** I found no new evidence requiring a second PCB order. The remaining corrections here concern
whether the owner's meter-and-ESP32 tests substantiate their claims. They are inexpensive to settle before spending
$100–150; they do not require optimizing the circuit or buying an oscilloscope. This is a sequencing prototype purchase,
not evidence of a working cattle stimulus system: T2 and delivered-output validation remain separate, as the plan already says.

## Coverage

| Task | Status | Evidence |
| --- | --- | --- |
| TK1 Release identity / copper | OK within file-check scope | **RAN:** five payload hashes match `RELEASE.json`; source `92ce20b`; board SHA256 prefix `ce8f9ffdc967`, identical to the independently reviewed #114 board. **READ:** #114's nine Gerbers and both drill files were freshly exported and matched; I did not repeat that export in this pass |
| TK2 Parts / assembly | PARTLY | **READ:** released 47-line BOM plus four owner parts, local LCSC-keyed manufacturer PDFs, cached exact part identities, netlist and prior assembly evidence. Family-level passive ratings/value-code review and focused active-device pinout review described below. Factory substitutions and placement preview not checked |
| TK3 Bench drive / bring-up | FINDING C1–C3 | **RAN:** exact Markdown sketch in a native Arduino-API stub; ngspice charger counterexample using the FULL schedule's requested quantization. **CALCULATED:** divider/ADC/meter error corner |
| TK4 DRC / netlist / checks | OK within named checks | **RAN:** fresh all-severity, all-track-errors DRC with zones refilled; 0 errors, 0 unconnected, 137 warnings (71 silk-over-copper, 61 silk-overlap, 4 silk-edge-clearance, 1 dangling track). Via-in-pad 0 new/0 baseline; 217 numbered pad instances versus generated pin nets, 0 mismatches. `checks/stress.py`: 51 checks over 91 parts, 4 RISK, 0 FAIL; this is the checker result, not independent confirmation of each assumption |
| TK5 Documentation / integration | FINDING C1–C3; otherwise PARTLY | **READ:** readiness table, STATE top, AUDIT round 7, release, handling/bring-up/sketch; Wio overlay, HAL, sequencer and limits. Previously closed #111–#114 findings and triage reviewed. Wio pins remain physically unverified |
| TK99 Beyond the list | No new copper defect established | **READ / INFERRED:** retained known T1 capacitance/polarity, switching, R35 joint and T2 uncertainties; did not relabel them as new defects |

## Findings

### C1 · BUG (verification): a passing T4★ plateau does not establish that the OV cut acts

**READ:** `docs/bringup-v1.md:53` accepts VCAP 2.36–2.63 V and concludes “the independent OV cut holds.”
An open Q3 collector, for example, removes the comparator's ability to pull ACIN down. A charger that naturally
balances its bleed inside the accepted voltage range nevertheless passes that criterion. This differs from the already
known low-voltage stall: the false pass is **inside** the stated acceptance window.

**RAN / CALCULATED:** used `sim/charger.py`'s isolated cycle-level charger, which contains no U2/Q3 OV action,
with a 15 µF store, 3.7 V cell, and a **32 pF secondary-capacitance assumption**. Requested frequency was rounded down
to 5 kHz steps and pulse width quantized to the sketch's 7/10-bit duty, as `fullSchedule` does. Actual ESP32 clock-divider
rounding and real semiconductor parameters are not measured by this model. Gross rectifier output minus the nominal four-chain resistor
bleed approximation (equivalent 1.880194 MΩ, neglecting LED and gate-clamp drops) gives:

| Store | Charger output | Bleed | Net charge power |
| --- | --- | --- | --- |
| 322 V | 89.831 mW | 55.145 mW | +34.685 mW |
| 333 V | 59.983 mW | 58.977 mW | +1.005 mW |
| 345 V | 29.849 mW | 63.305 mW | −33.455 mW |

**CALCULATED / INFERRED:** interpolation gives a stable local balance near **333.35 V**, VCAP about **2.49 V**,
without OV intervention. This is a model counterexample to the test's inference, not a prediction of the actual T1
capacitance or a measured failed board. The isolated charger also had positive net power at sampled points
50/100/150/200/250/300 V with the unquantized schedule; a full 60 s coupled transient was not run.

**Smallest fix (PROPOSED):** add a causal OV-path check with a positive/negative control, rather than infer it from
an endpoint alone. A reviewed low-energy input-override test can exercise U2 → Q3 → U1 with the available gear;
then verify the divider/cut point separately. The test must fail with the cut disabled, even when the charger balances
near 333 V. Merely metering OVOUT high does not prove that Q3 actually inhibits the charger. No new PCB is implied.

**READ:** local follow-up `b6f01dc` adds a rule for plateaus *below* 2.36 V; it does not resolve this in-window false pass.

### C2 · RISK: BP4's 1.05 V fix still permits more than the claimed 150 V

**READ:** `docs/bringup-v1.md:19–21` and the sketch's `STOP_V` comment claim ≤150 V with an ADC up to 5% low.
The fitted divider uses eight C488718 2.74 MΩ ±1% parts across its two chains; the VCAP chain has four of them and
C3013228 82.5 kΩ ±1%. This is a check of **#112 BP4's fix**, not a repetition of its old 1.12 V result.

**CALCULATED:** for the VCAP chain, at upper resistors +1%, bottom −1%, ADC −5%, and a 10 MΩ meter:

```python
rt = 4 * 2.74e6 * 1.01
rb = 82.5e3 * .99
loaded_rb = 1 / (1/rb + 1/10e6)
vstore = 1.05 / .95 * (1 + rt/loaded_rb)  # 152.1276 V
# No meter: 1.05/.95 * (1 + rt/rb) = 150.9041 V
# 1.03 V stop, same loaded corner: 149.2299 V
```

**INFERRED:** this disproves the stated bound under its own ADC assumption. It does not establish that crossing
150 V by 2 V causes a physical failure, or that the assumed 5% ADC bound is guaranteed. A meter-to-sketch comparison
alone does not remove the divider's uncertainty.

**Smallest fix (PROPOSED):** include divider and meter loading in the threshold calculation; 1.03 V is a possible
nominal stop under these assumptions, with additional margin needed for unbounded sampling/stop overshoot and actual
meter/ADC specifications. Keep the claim conditional on the measured calibration; do not promise a hard ceiling from
this convenience sketch. No copper change.

### C3 · NOTE: state the executable full-voltage FIRE recipe

**READ:** T4★ says `FULL` for 60 s; T5★ then says stop ARM, wait 50 ms, FIRE, “as T5.” The sketch automatically stops
FULL at 60 s and the board dumps soon afterward. The existing sketch **can** perform T5★: issue `p` **while FULL is
still running at the verified full-voltage plateau**. That immediately stops ARM and provides the timed edge.

**RAN:** extracted the exact fenced sketch into `bench_exact.cpp`, compiled it with C++17 Arduino-API stubs and
counted GPIO26 rising edges. With mocked ADC readback and an injected fall after each edge:

```text
FULL completes -> wait for dump -> p -> ramp to ADC 1.050 V:
  EDGE: adc=1050 mV store_nominal=140.5 V
  VCAP 30 ms later 0.020 V: fell fast, the SCR fired
p while FULL active at ADC 2.490 V (control):
  EDGE: adc=2490 mV store_nominal=333.2 V
  VCAP 30 ms later 0.020 V: fell fast, the SCR fired
```

**INFERRED:** the same success message can represent either voltage; a casual “FULL, then p” reading can record a
140 V pulse as the stage-2 test. The injected ADC fall models a successful discharge only; this probe establishes
command/timing semantics, not SCR or ADC hardware behaviour.

**Smallest fix (PROPOSED):** write the explicit `p`-during-FULL sequence and require recording pre-FIRE VCAP for T5★.
No new command or PCB is necessary; a high-voltage precondition in a dedicated test command would be another option.

## Parts and firmware: what the evidence supports

**READ:** sampled direct manufacturer pin diagrams against board nets for MMBT3904 (C20526: 1 B/2 E/3 C), BSS127S
(C154890: G/S/D), SS8050 (C2150: B/E/C), AO3422, BT151D, TP2021 and 74LVC1G17. The latter devices also have explicit
prior pin-by-pin review in #111/#114. No new swapped pin established. D1/D8/D10's C7502705 sheet really specifies
**SOD-123 BAT54W**, avoiding an assumption based on a similar BAT54 suffix. Diode polarity checks otherwise inherit
#114's checked release orientation, not a new factory preview.

**READ / CALCULATED:** reviewed passive-family value coding and voltage/temperature tables (Samsung/Yageo MLCC,
UNI-ROYAL standard and HP resistors, FOJAN FRC/FRL/FPM, Ever Ohms TR). The commodity UNI-ROYAL resistor PDF text is
identical across its listed LCSC codes; it is a family sheet, not separate confirmation of each distributor SKU.
The 1206 HV chains' ≤110.5 V per resistor at the 442 V fault ceiling sit below their 200 V working ratings; low-voltage
MLCCs remain on cell/logic rails, and C5's selected code is the 100 V X7R variant. No new rating/package mismatch found
in these checks. This does not qualify transient behaviour from DC ratings.

**READ:** additionally checked C3's MA10V220M6X8 table (220 µF, 10 V, 6.3×7.7 mm; value text's 6.3 V remains the known
conservative mismatch), film-store drawings (10 µF/500 V and 5 µF/600 V, 27.5 mm pitch, 0.8±0.05 mm leads versus board
1.2 mm drills), F1's 1 A/63 V/−55…90°C sheet, and J1/J2/J3 drawings. J3's image-only sheet was rendered: its recommended
0.70±0.05 mm holes are compatible with the board's 0.75 mm nominal drill. The LED's −55…85°C range covers the stated
ambient limit. R35's compromise and R40's old land remain the already accepted #114/#111 qualifications, not new findings.

**READ / CALCULATED:** Wio HAL ×133.8 scaling matches `(4×2.74M + 82.5k)/82.5k = 133.848…`; overlay has 3.6 V ADC
full scale, 40 µs VCAP acquisition, GPIO ARM high drive. The HAL calls the adaptive `arm_schedule` as readback changes;
FIRE is a 1 ms edge, sequencer settle 80 ms, check 50 ms. These are code facts, not verified waveforms. Charge target,
timeout and Wio NFC-pin operation retain their hardware qualifications. I did not re-report Claude's subsequent A1–A3
integration observations as independent findings.

## Reproduction / not checked

**RAN:** local probes/raw outputs are in `/tmp/fc-v1-assessment/`: `ov_falsepass.py`, `ov_bench32.py`,
`ov_bench32.json`, `bench_exact.cpp`, `bench_assess.cpp`, `drc.json`. The native bench probe uses the exact sketch,
not a rewritten state machine. The charger probe sets `C_STORE=15e-6`, replaces `CSW sec 0 8p` with `32p` in `NET`,
and calls `run(3.7, v, 'nominal')` at each table voltage. Its `f_sched` wrapper rounds `hz` down to 5000 Hz, uses
7 bits above 78000 Hz else 10, and returns `(hz, round(width*hz*2**bits)/(hz*2**bits))`.
Bleed is `1/(1/11001200 + 1/11042500 + 1/9960000 + 1/4000000)` Ω. Scratch files are session evidence, not release inputs.

**READ / limits:** no fresh exhaustive 51-SKU manufacturer-to-distributor traceability certification; the exact SKU
binding uses the repo's LCSC-indexed downloads and cached catalogue identities. No live stock refresh, factory placement
preview, assembled joint inspection, real ADC calibration, Wio pad measurement, 3D collision sweep, fast waveform/heat
measurement, T2/output-energy test, or physical fault injection. No full repository suite, 20-check board manifest,
firmware build or whole-system simulation was run in this pass. Previous checks are identified as inherited above.
The new findings support test corrections; they do not prove a dead board or eliminate the explicitly documented
hardware-only unknowns.

## Triage (owner / Claude)

| Finding | Status | Where it went / why |
| --- | --- | --- |
| C1 | taken in part (Claude, 2026-12-11) | T4★ no longer claims the cut acted; it says the charger stopped inside the window. A causal OV-path test (forcing U2 → Q3 → U1) is not added: the owner has asked for no more bench apparatus, and it needs no copper change, so it can be written later if wanted |
| C2 | fixed | Stage 1 now stops at `charge 130` / `pulse 130`: ≤ 141 V at the same corner (130 × 152.13 / 140.5) |
| C3 | closed by the drive change | The ESP32 sketch is retired (owner, 2026-12-11, d2bc88f); bring-up runs on a Wio with the collar firmware. T5★ is `pulse 312`: the sequencer stops ARM itself, and the result line prints the pre-FIRE voltage |
