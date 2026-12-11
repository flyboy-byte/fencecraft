**I would not recommend the first order on the current verification claims: the actual Wio drive predicts charge faults, the HIT check passes a different circuit, and Q1’s claimed low-voltage drive margin is unsupported. No copper or assembly defect was reproduced in the checks below.**

Codex, 2026-12-11. Independent review of published source commit `b763d57b5d77f93dd906918cb9b6f221e73e4a75`; released upload candidate `hardware/stimulus/fab/B/`, manifest commit `dcd34dc`. Mode B, full repo. A separate fresh-context agent checked assembly geometry. The review started at local `8f314ce`; its only differences from the published source are Claude’s self-review report and one STATE.md note, which were read as additional input and are not included in this PR. Neither reviewer designed the board. No design, firmware, limits, purchase, or deployment changed.

The owner’s question is whether an avoidable mistake is being hidden by “verified and ready,” causing a wasted first purchase. This review follows that brief. A reported PASS is evidence only for the files and assumptions it exercised. A software defect below does not establish a need for another PCB order; it should be addressed before evaluating the ordered board.

## Coverage

| Task | Status | Evidence |
|---|---|---|
| TK1 netlist | Checked | 217 board pad/net entries compared to generated XFMR netlist; differences only U1/U5 NC pin 1 and deliberately absent T1B/C4B/J4/J5. Connectivity independently checked by DRC. |
| TK2 clearances | Checked within configured rules | Fresh KiCad DRC on a scratch copy, zones refilled, all severities and track errors: 0 errors, 0 unconnected. Exemptions inside HV component packages remain exemptions, not measured insulation evidence. |
| TK3/TK4 pulse copper/ground | Partial | Inspected HV, SW, SCRK tracks and net connectivity: main HV trunk 1.5 mm, SW 2 mm, Q8-to-R35 SCRK path 2 mm; no vias in those principal discharge routes. Not an electromagnetic or transient-temperature validation. |
| TK5 assembly | Checked within cached geometry | 85 placed refs, 47 LCSC codes, BOM/CPL reference sets identical, assigned codes match netlist; all CPL positions and corrections match board. 65 EasyEDA body rectangles: no overlap. 155 physical-lead rectangles across those 65 parts: each has at least 40% overlap with its own copper pad. Remaining packages lack that particular body/lead representation. The 40% is descriptive coverage, not a solder-joint acceptance criterion. |
| TK6 mechanical | Partial | C6B manufacturer drawing p.2 inspected: 32 x 11 x 20 mm, pitch 27.5 +/-0.5 mm, lead diameter 0.8 +/-0.05 mm. Board holes 1.2 mm. C6 and C6B are on B.Cu. Full enclosure was outside this pass. |
| TK7 actual upload | Checked | Five manifest payload hashes match; ZIP CRC passes. Fresh exports of both copper, both mask, both paste, both silk and Edge_Cuts Gerbers plus job file agree with released ZIP after removing creation-date/tool-version metadata. |
| TK8 bench and integration | Findings CP1–CP3 | Real Wio driver, sequencer, circuit netlist, manufacturer datasheets and two targeted circuit probes; native sequencer replay. |
| TK99 beyond list | NOTE CP4 | Selected current-shunt terminal variant differs from the package assumption recorded in the previous pass. |

Fresh DRC warnings: 71 silk-over-copper, 61 silk-overlap, 4 silk-edge-clearance, 1 dangling track = 137. None is a reproduced copper short or open. The factory placement/legend preview was not reviewed. Presenting “0 DRC errors” without that qualification is incomplete.

## CP1 · BUG (integration) · Wio uses fixed 40 kHz, so fixing the bench sketch alone leaves the collar unable to charge as intended

**READ:** `firmware/collar/src/board_hal.cpp:34–36,347–349` fixes ARM to a 25,000 ns period, 1,710 ns high. It does not implement `sim/charger.py:f_sched`, which speeds up as the store charges. `firmware/common/include/op/limits.hpp:70,75–76` requires 50 V within 300 ms and target voltage within 3,000 ms. `PulseSequencer::tick`, `firmware/common/src/stim.cpp:106–118`, latches the corresponding faults. The hardware driver is behind `CONFIG_FC_PULSE_BOARD`, off by default; this is the enabled integration path, not a claim that an installed collar has already failed.

**RAN / CALCULATED:** Used the existing cycle-level ngspice charger with the actual fixed Wio waveform and 15 uF store. Retained its 8 pF secondary-capacitance guess and generic semiconductor models. Subtracted the four actual high-voltage bleed chains when integrating `dt = C V dV / Pnet`:

```
ROV = 4*2.74M + 41.2k
RVCAP = 4*2.74M + 82.5k
RDUMP_GATE = 4*2.49M
RLAMP = 4M
Rparallel = 1.880... Mohm
```

The gate-feed clamp and LED drops were neglected in that DC approximation (a small additional load, not a physical measurement). Grid interpolation at 0.25 V gives:

| Cell | Time to 50 V | Time to 183 V, level 1 rounded | Predicted equilibrium with ARM left on |
|---|---|---|---|
| 3.0 V | 0.396 s | 6.734 s | about 228 V |
| 3.7 V | 0.261 s | 3.753 s | about 277 V |
| 4.2 V | 0.243 s | 3.382 s | about 290 V |

No case reaches the 312 V target in this model. These figures are model outputs, not measured board performance or precise hardware limits.

**RAN:** Fed those modeled voltage curves at 20 ms intervals into the actual native `firmware/common/src/stim.cpp`, target 183,000 mV, ceiling 312,000 mV, ideal voltage readback. The result is:

```
VBAT 3.0: STIM_FAULT_NO_RISE at 300 ms, store 42.725 V, ARM off
VBAT 3.7: STIM_FAULT_TIMEOUT at 3020 ms, store 167.511 V, ARM off
VBAT 4.2: STIM_FAULT_TIMEOUT at 3020 ms, store 174.741 V, ARM off
```

The replay starts with an empty store and does not request FIRE; therefore the charge fault is independent of FIRE grace or gate-drive timing. ADC filter lag was omitted, making the readback optimistic.

**Why new:** Claude’s PM-1 identifies the fixed-rate **ESP32 sketch**; PM-3 discusses capacitance with the adaptive schedule. The newly implemented Wio driver also uses the fixed rate. Correcting the sketch does not correct this path, and even level 1 misses the firmware deadline in this probe.

**Smallest proposed correction:** Make the actual Wio drive and bench drive follow one electrically reviewed schedule, then evaluate those actual waveforms with the fitted store, bleed, and unchanged fault limits. Do not extend the safety deadlines to make this trace pass. No PCB respin is demonstrated by CP1.

## CP2 · BUG (verification) · The passing HIT test uses a five-times-larger shunt than the board

**READ:** Released BOM R36 is 0.1 ohm, C2960832; `gen/gen_sch.py:231–236` agrees and includes D10, R37 1k, C14 100n, R38 1M, D11. `sim/system.py:117–121` instead uses 0.5 ohm and omits the separate HPK-to-HIT resistor/clamp topology. Its `run()` also derives secondary current by dividing by 0.5. The XFMRC variant changes store/inductance, not this shunt. T1 requires HIT >0.5 V (`system.py:314`).

**RAN:** Repeated only the existing XFMRC T1 pulse, then repeated that one pulse with RSH=0.1 ohm and the actual HPK/R37/HIT clamp topology. Other models, assumed transformer and stimulus timing stayed the same.

| Circuit | Before-FIRE store | Secondary peak | HIT peak | Existing HIT >0.5 V criterion |
|---|---|---|---|---|
| Checked-in | 311.950 V | 5.918 A | 2.829 V | PASS |
| Board HIT values/topology | 311.950 V | 5.914 A | 0.440 V | FAIL |

The board is not thereby shown to have a broken HIT detector: firmware’s proposed threshold is 0.150 V (`limits.hpp:85`). What is broken is the claim that this passing simulation checked the fitted detector. Its large signal and margin belong to another circuit.

**Smallest proposed correction:** Use the fitted netlist in the simulation, correct every current conversion along with RSH, and review a criterion tied to the intended firmware observation and sampling window. Record why any criterion changes; do not simply reduce 0.5 V until the check is green. Calibration with a real transformer remains a separate unknown. No PCB respin is demonstrated by CP2.

## CP3 · RISK (part selection / evidence) · Q1 “fully on from a 3.0 V cell” is not supported by its datasheet

**DOCUMENTED:** Manufacturer HL2310A datasheet, `datasheets/C7420347_HL2310A.pdf`, p.2, visually inspected: VGS(th) 0.9–2.0 V is tested at **250 uA**. Guaranteed RDS(on) is specified at VGS=4.5 V (125 milliohm max) and 10 V (105 milliohm max), not at 3.0 V or below. Typical low-gate-voltage curves are not maximum bounds across production and temperature.

**CALCULATED / READ:** The real Q1 source is above ground by I*R3. At the nominal 0.8 A cut and 0.75 ohm sense resistor, VS is approximately 0.6 V. Even an ideal 3.0 V-high U1 gives VGS about **2.4 V**, before driver/battery sag. The actual transistor therefore does not see the full cell voltage gate-to-source at the operating point. `sim/charger.py:53–55` substitutes a guessed VDMOS (Vto=1.3, Kp=12); its PASS cannot bound the fitted HL2310A at this corner.

**Why this matters:** The previous pre-mortem’s checked/holding table infers full enhancement directly from threshold voltage. A physically correct placement can still charge slowly or heat if conduction/switching losses differ from that inference. This review has not reproduced such a hardware failure and does not label Q1 unusable; it identifies a missing part-selection guarantee.

**Smallest proposed correction:** Withdraw the full-on conclusion. Bound conduction and switching at the real minimum VGS and cold/hot corners using applicable manufacturer data; select a suitable part/drive if that bound is inadequate. Any part change needs footprint/assembly and switching review before releasing the revised upload.

## CP4 · NOTE · The selected shunt has large electrodes, contrary to the recorded footprint rationale

**DOCUMENTED / READ:** R35/R40’s C7420017 is FPM253WFR002TML. Manufacturer `datasheets/C7420017.pdf`, pp.2–4, identifies suffix L as large electrodes, 2.1 +/-0.25 mm. `STATE.md` P14 says 0.95 mm terminals fit the same pads. That rationale describes a different terminal variant.

**CALCULATED:** Actual board pad projection along each part’s long axis is x=2.350–3.575 mm, width 3.35 mm. Nominal physical terminal is x=1.1–3.2 mm, width 3.2 mm: overlap about 0.85*3.2=**2.72 mm2**, 40.5% of the terminal area; even the shortest 6.2 mm body still overlaps by about 0.75 mm longitudinally. Manufacturer’s recommended lands are larger (3.1 x 4.0 mm, 1.3 mm inner gap).

This is not a demonstrated open circuit, collision, or soldering failure. Correct the part/land rationale and assess the recommended lands against the pulse path rather than calling the footprint verified from a wrong terminal dimension. The pad-center rotation check by itself does not establish solder-joint or pulse-current performance.

## Earlier findings and remaining unknowns

Claude’s local self-review at `8f314ce` reports PM-1/PM-2 bench bugs; the published source still contains both: fixed-frequency FULL charge and the battery-off command refusal. CP1 extends the former to real Wio integration. PM-3’s unpublished T1 capacitance remains unresolved; PM-4 polarity, PM-5 battery polarity and PM-6 dummy-load inductance remain that report’s findings, not newly discovered here. T2’s properties, pulse output and insulation have no physical evidence. This review does not reframe those accepted/known questions as newly discovered blockers.

## Reproduction and limits

Fresh DRC (copy the board/project/rules into a scratch directory first):

```sh
kicad-cli pcb drc --refill-zones --all-track-errors --severity-all \
  --format json -o /tmp/stimulus-b-review-drc.json /tmp/stimulus_b.kicad_pcb
```

Charger probe, from repo root (Python numpy, ngspice; create `/tmp/fc-pcb-premortem` first; writes scratch JSON only):

```python
import importlib.util,json,math,numpy as np
from pathlib import Path
root=Path.cwd()
spec=importlib.util.spec_from_file_location('charger',root/'hardware/stimulus/sim/charger.py');c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
c.C_STORE=15e-6
c.f_sched=lambda v,vb,ilim=None:(40000.,1.710e-6)
# Output power is the rectifier's gross delivery. Subtract the four actual DC chains when integrating.
rchains=[4*2.74e6+41.2e3,4*2.74e6+82.5e3,4*2.49e6,4e6]
g=sum(1/r for r in rchains)
rows=[]
for vb in [3.0,3.7,4.2]:
 rs=[]
 for v in [2,30,50,100,150,183,200,250,265,300,312,345]:
  r=c.run(vb,v,'nominal');r['bleed_W']=v*v*g;r['net_W']=r['p_out']-r['bleed_W'];rows.append(r);rs.append(r)
 t=0.; reached={}; equilibrium=None
 for v in np.arange(0.5,345,.25):
  p=float(np.interp(v,[r['v0'] for r in rs],[r['p_out'] for r in rs]))-v*v*g
  if p<=0:equilibrium=float(v);break
  t+=c.C_STORE*v*.25/p
  for target in [50,150,183,258,312]:
   if v>=target and target not in reached:reached[target]=round(t,3)
 print('VBAT',vb,'charge_s',reached,'equilibrium_V',equilibrium,flush=True)
 print('powers_mW',[(r['v0'],round(r['p_out']*1000,2),round(r['net_W']*1000,2)) for r in rs],flush=True)
Path('/tmp/fc-pcb-premortem/charger_probe.json').write_text(json.dumps({'parallel_bleed_Ohm':1/g,'rows':rows},indent=2))
```

Native replay uses the integrated curves sampled every 20 ms in a fake readback HAL, with `set_arm` recording the command. Generate its input after the charger probe:

```python
import json,numpy as np
p=json.load(open('/tmp/fc-pcb-premortem/charger_probe.json'));rows=p['rows'];g=1/p['parallel_bleed_Ohm']
with open('/tmp/fc-pcb-premortem/charge_curves.txt','w') as f:
 for vb in [3.,3.7,4.2]:
  rs=[r for r in rows if r['vb']==vb];t=[0.];vv=[0.]
  for v in np.arange(.5,345,.25):
   power=float(np.interp(v,[r['v0'] for r in rs],[r['p_out'] for r in rs]))-v*v*g
   if power<=0:break
   t.append(t[-1]+15e-6*v*.25/power);vv.append(v)
  for ms in range(0,3041,20):print(vb,ms,int(np.interp(ms/1000,t,vv)*1000),file=f)
```

Save this as `/tmp/sequencer_probe.cpp`:

```cpp
#include "op/stim.hpp"
#include <cstdio>
#include <fstream>
class ModelHal : public op::StimHal {
public:
 unsigned v=0;bool on=false;
 void set_arm(bool a) override {on=a;}
 void fire_edge() override {}
 unsigned vcap_mv() override {return v;}
};
int main(int argc,char**argv){
 std::ifstream f(argv[1]);double vb,old=-1;unsigned ms,v;ModelHal hal;op::PulseSequencer seq;bool shown=false;
 while(f>>vb>>ms>>v){
  if(vb!=old){hal.v=0;seq=op::PulseSequencer{};seq.init(&hal,312000);seq.arm(183000,1);shown=false;old=vb;}
  hal.v=v;seq.tick(ms+1);
  if(seq.faulted()&&!shown){std::printf("VBAT %.1f: %s at %u ms, store %.3f V, ARM %s\n",vb,seq.fault_reason()==op::STIM_FAULT_NO_RISE?"STIM_FAULT_NO_RISE":seq.fault_reason()==op::STIM_FAULT_TIMEOUT?"STIM_FAULT_TIMEOUT":"OTHER",ms,v/1000.,hal.on?"on":"off");shown=true;}
 }
}
```

Compile and run the unchanged sequencer:

```sh
c++ -std=c++17 -Ifirmware/common/include /tmp/sequencer_probe.cpp \
  firmware/common/src/stim.cpp -o /tmp/sequencer_probe
/tmp/sequencer_probe /tmp/fc-pcb-premortem/charge_curves.txt
```

For CP2, run the following from the repo root (uses the existing cycle-level result in `sim/out/charger.json`; it writes only scratch JSON and the system runner's temporary files). This is one T1 case twice, not the full safety-sequence suite:

```python
import importlib.util,sys,json,numpy as np
from pathlib import Path
root=Path.cwd()
sys.argv=['hit_probe','--variant','XFMRC']
spec=importlib.util.spec_from_file_location('system',root/'hardware/stimulus/sim/system.py');s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
arm=[(0,0),(.01,0),(.0101,1),(1.29,1),(1.2901,0)]
fire=[(0,0),(1.30,0),(1.3001,3.3),(1.4,3.3),(1.4001,0)]
results=[]
for tag,net in [('checked_in',s.NET),('board_HIT_values',s.NET.replace('RSH shn 0 0.5','RSH shn 0 0.1').replace('DHIT shn hit DSK\nCHIT hit 0 100n\nRHIT hit 0 1Meg','DHIT shn hpk DSK\nCHIT hpk 0 100n\nRHIT hpk 0 1Meg\nR37 hpk hit 1k\nD11 0 hit DZ3\n.model DZ3 D(Is=1e-12 BV=3 IBV=5m)'))]:
 s.NET=net
 w=s.run(tag,2.6,arm,fire)
 peak=float(np.max(w['hit']))
 r=dict(model=tag,hit_peak_V=peak,gate_hit_above_0p5=peak>0.5,vcap_before_V=s.at(w,'vc',1.299),isec_peak_A=float(np.max(np.abs(w['shn'])))/(.5 if tag=='checked_in' else .1))
 results.append(r);print(r,flush=True)
Path('/tmp/fc-pcb-premortem/hit_probe.json').write_text(json.dumps(results,indent=2))
```

The replay’s fault results are predictions under the stated circuit model, not a Wio hardware test. The independent assembly review used cached EasyEDA lead/body shapes, not JLC’s live placement preview. Q1 and C6B manufacturer pages were visually inspected using PDF tooling. No full suite, release check, board build, full safety-sequence batch, purchase or hardware experiment was run. Design files and existing audit/triage records were not changed.

## Triage

- CP1: open — owner/implementer review.
- CP2: open — owner/implementer review.
- CP3: open — owner/implementer review.
- CP4: open — documentation and land rationale review; no assembly failure shown.

## Triage (Claude, 2026-12-11; checked against the code, owner not yet asked)
- **CP1 confirmed, fixed** (commit 00095aa): `board_hal.cpp` had `kArmPeriodNs = 25000` fixed. `op::arm_schedule` (firmware/common
  `stim.cpp`) now follows `sim/charger.py` `f_sched`, re-set from each V_CAP reading and the cell voltage; ARM pin on high
  drive. Host test `arm_schedule_follows_the_charger_sim`, 66/66; Wio build with `FC_PULSE_BOARD=y` OK. Never run on a board.
- **CP2 confirmed, not an order item:** the firmware's 150 mV HIT threshold sits under the 0.44 V peak; `limits.hpp` comment
  corrected. `sim/system.py` still models 0.5 Ω without R37/D11: open, readiness row 14.
- **CP3 confirmed:** Claude's "full on from a 3.0 V cell" withdrawn. HL2310A Fig.1 (typical) carries ~3 A at Vgs 2.5 V; no
  guarantee. Same-footprint AO3422 (C37130) is specified at 2.5 V: owner's call, readiness row 15.
- **CP4 confirmed** against `datasheets/C7420017.pdf` (2512-L, 2.1 mm; recommended land 3.1 × 4.0 mm): STATE P14 corrected,
  readiness row 5. No lands changed: a re-release is the owner's call.
- DRC 137 warnings: now stated in the readiness table.
