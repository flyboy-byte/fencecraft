**The revised bench driver can announce FIRE without generating an edge, and the bring-up plan’s final VCAP reading can be produced by the dump with the SCR open. These are avoidable driver/verification defects; no new copper defect or required PCB respin is demonstrated.**

Codex, 2026-12-11, independent third pass. Reviewed commit `81fb1d7d7f88322a6b57eb5114a903dc6b8e271b` after Claude’s PR #111 triage. Actual sketch extracted from `hardware/stimulus/docs/bench-drive-a.md` (markdown SHA256 `b23ee92a4d5ba3f7d5e19707bad52273150c23c25dbdfb03393d1dd9fd8daed5`). Separate PR requested by the owner. Report only; no design, driver, limits or readiness claims edited.

## Scope and what is now closed

The revised readiness table withdraws the unsupported universal recovery claim, fixes the lamp arithmetic and acknowledges the Q1/simulation limits. The ARM schedule has been implemented; the dummy-load instructions now include an air coil. Those changes are progress, not re-reported findings here.

This pass asks a narrower question: **could the bench procedure blame a good board, or accept a measurement that does not establish the behavior it claims?** It covers the ESP32 command state, T5/T6 observations and the stage-1 readback assumptions. It does not re-run manufacturing checks or establish real hardware performance.

| Check | Method | Result |
|---|---|---|
| FIRE edge from each relevant command state | Native build of exact extracted sketch, GPIO writes observed through fake I/O | BP1 |
| Open SCR against final T5 voltage criterion | Two isolated ngspice runs, fitted 15 uF store and new 10 ohm / 11 uH primary fixture | BP2 |
| T6 recharge coverage | Exact sketch, recipe F → t → F with modeled ADC values; count PWM starts over 30 s | One PWM start, then IDLE; no repeat cycle |
| Missing/flat VCAP signal | Exact sketch, valid VBAT and VCAP fixed at zero | BP3: ARM still running at 60 s |
| Stage-1 stop versus stated ADC error | Divider and tolerance arithmetic | BP4 |

Native fake I/O demonstrates command behavior, not physical PWM/ADC behavior. Circuit-model results are conditional predictions using the existing generic semiconductor/dump models; they are not board measurements. No full test suite, release, purchase, deploy or hardware experiment was run.

## BP1 · BUG · `p` can print “FIRE edge sent” while producing no rising edge

**READ:** `docs/bench-drive-a.md:114–125` allows `F` to leave FIRE high, then accepts `p` without resetting that level. `fireEdge()` at `:103` writes HIGH, waits 1 ms, writes LOW. If the pin was already high, its first write produces no edge. At `:149` the sketch prints “FIRE edge sent 50 ms after ARM stopped” unconditionally.

**RAN:** Extracted the exact current C++ block and compiled it with fake Arduino I/O. The fake supplies 3.7 V VBAT and a target VCAP reading so the charge step can complete. GPIO edge counting is independent of the sketch’s log:

```
FIRE edge sent 50 ms after ARM stopped
RESULT F then p: rising edges during p = 0, final FIRE = 0
FIRE edge sent 50 ms after ARM stopped
RESULT p from low: rising edges during p = 1
```

`F` is used in T6/T9, so this is an exposed command state, not an impossible internal condition. A user trying `p` while FIRE remains high can receive a reassuring driver message without the board receiving a trigger. The board’s edge-only one-shot would correctly refuse to fire; that could be diagnosed as a broken board.

**Smallest proposed correction:** Either refuse `p` while FIRE is high with a clear state message, or establish low and allow the one-shot to re-arm before a documented rising edge. Confirm state transitions with a GPIO trace as above. The driver’s message should state what it actually commanded. No PCB change is indicated.

## BP2 · BUG (verification) · The final T5 voltage criterion can be met with an open SCR because the automatic dump empties the store

**READ:** `docs/bringup-v1.md:47` requires VCAP before/after and a final reading below 0.22 V for T5, plus a click/warming. It does not set a deadline on that voltage fall. T7 `:49` deliberately obtains the same voltage endpoint with no FIRE. The `p` implementation `bench-drive-a.md:145–150` sends its command and returns to IDLE; it does not judge a rapid discharge. Its serial VCAP output is every 100 ms (`:157`), and the first line after the blocking FIRE sequence can still contain `v` sampled before that sequence.

**RAN:** Isolated the relevant existing SPICE blocks. Start 15 uF at 150 V, charger injection disabled, ARM on long enough to establish pump hold-off, then stop ARM at 1.0001 s and send FIRE at 1.0501 s. The primary dummy load is the current plan’s 10 ohm resistor plus 11 uH. Repeat with only the output SCR replaced by an open circuit. This tests discharge observation without re-assessing the charger or assumed output transformer.

| Model case | Store just before FIRE | VCAP pin 30 ms after FIRE | VCAP pin at 3.000 s, about 1.95 s later | Final `<0.22 V` criterion |
|---|---|---|---|---|
| Conducting SCR | 144.253 V | **0.0309 V** | 0.0030 V | satisfied |
| Open SCR | 144.264 V | **1.0774 V** | 0.0193 V | also satisfied |

The initial store falls slightly during setup because its bleed/sense paths remain present. The readings above include the modeled VCAP filter. The missing SCR does not fire; its store is emptied by the normal dump. The result demonstrates a false-positive **voltage criterion**, not that every qualitative condition in T5 is met. A click and a small temperature rise are not quantified electrical witnesses; their reliability has not been established. Looking at earlier timestamped readings could distinguish these cases, but the plan must explicitly require that evidence.

**Smallest proposed correction:** Record pre-FIRE and time-bounded post-FIRE ADC readings before the dump can explain the drop, and compare with a no-FIRE control. The existing ESP32 can collect these readings. In this isolated model, 30 ms after the edge separates the cases strongly; choose the actual acceptance window from the filter and dump bounds, not by merely adopting this nominal number. Preserve the distinction between an edge commanded and a discharge observed. This needs no scope purchase and demonstrates no need for another board.

**Related T6 coverage:** `bringup-v1.md:48` says to observe 30 s for “one pulse per edge” using F → t → F. The exact sketch starts PWM once, stops at 1.12 V and enters IDLE; it never recharges during the observation. A native trace produced `PWM starts = 1, final mode = 0, ARM = 0`. Thus the recipe does not exercise repeated charging while a FIRE level is held. A time-bounded charged-store observation before dump, or a documented controlled repeat cycle, is needed to distinguish correct one-shot behavior from a level-sensitive failure. Do not treat 30 s spent in IDLE as that evidence.

## BP3 · BUG (bench control) · A flat-zero VCAP input leaves stage-1 charging running indefinitely

**READ:** In `bench-drive-a.md:142–156`, CHARGE/CHARGE_FIRE stop when VCAP reaches the target. FULL has a 60 s limit. The stage-1 modes have no charge-duration limit, no minimum-rise check and no ADC plausibility failure. Their extra ceiling also relies on that same VCAP input. A VCAP wire shorted to ground presents a valid-looking zero reading while the charger is physically running.

**RAN:** With valid 3.7 V VBAT and VCAP fixed to zero, the exact sketch accepts `t` and remains in CHARGE with ARM running at 60 s:

```
RESULT flat-zero VCAP after 60 s: mode = 1, ARM = 1
```

This is a fake-input software reproduction, not a test of a disconnected physical pin’s floating voltage. A ground-short/low input is the precise condition reproduced. It means the “stage 1 stops at 150 V” claim has an unstated readback dependency: with this fault, neither the target nor the secondary software ceiling stops charging. The independent board OV cut remains at 322–345 V; it does not enforce the bare-board stage-1 limit. The fixed-rate charger’s exact attainable voltage is a separate physical unknown; the earlier model predicts a plateau above 150 V.

**Smallest proposed correction:** Verify the readback path before the first HV charge, provide a finite, justified stage-1 charge/rise watchdog, abort with an explicit readback/charge-failure message, and state what still depends on the sensor being correct. The watchdog’s bounds must consider the bench charger’s actual rate; blindly copying the collar’s deadlines would reintroduce a different false failure. This finding does not demonstrate that a software watchdog alone guarantees the physical 150 V ceiling under every fault.

## BP4 · RISK / inconsistent limit claim · The nominal 1.12 V stop does not bound the store at 150 V with the documented ADC error

**READ:** `docs/bringup-v1.md:20–22` and the readiness table describe stage 1 as at most 150 V bare. `bench-drive-a.md:9–13` itself estimates 3–5% ADC error and acknowledges roughly 143–157 V. STOP_V is nevertheless 1.12 V, essentially a nominal 150 V target. The 1.24 V secondary ceiling is nominally about 166 V and is not a 150 V limit.

**CALCULATED:** For the actual 4*2.74 Mohm +82.5 kohm divider:

```
K = 1 + 10.96M / 82.5k = 133.8485
nominal stop = 1.12*K = 149.910 V
if ADC reads 5% low: actual stop = 1.12*K/0.95 = 157.800 V
with a 10 Mohm meter in parallel with the 82.5k bottom resistor: 159.092 V
with top +1%, bottom -1%, plus that meter: 162.269 V
```

The 5% is the document’s assumption, not a manufacturer worst-case guarantee. Filter/control delay is omitted; this is already enough to contradict a strict <=150 V claim under the stated error budget. This issue was visible as a caveat, but the procedure still presents the nominal threshold as the physical limit.

**Smallest proposed correction:** Either set a conservative stage-1 target using a justified total error budget and verify it against the meter, or consistently state that 150 V is nominal and review whether the resulting range is acceptable. Do not quietly treat a typical ADC estimate as a maximum bound. The proposed correction is to the bench control/claim, not the pulse-board architecture.

## Reproduction: exact-sketch command probe

Create `/tmp/fc-pcb-pass3`. Extract the source without changing it:

```python
from pathlib import Path
s=Path('hardware/stimulus/docs/bench-drive-a.md').read_text().split('```cpp\n',1)[1].split('```',1)[0]
Path('/tmp/fc-pcb-pass3/bench_exact.cpp').write_text(s)
```

Save the following as `/tmp/fc-pcb-pass3/bench_probe.cpp`. The fake ADC controls only software branch selection; `digitalWrite` records actual transitions requested by the sketch:

```cpp
#include <cstdint>
#include <cstdio>
#include <cstdarg>
#include <string>
#include <algorithm>
using String=std::string;
using std::max;
constexpr int HIGH=1,LOW=0,INPUT=0,OUTPUT=1,ADC_11db=3;
uint32_t clock_ms=0;int fire_level=0,rising_edges=0,attaches=0,adc_cap=1120;
struct SerialMock {
 void begin(int){} int available(){return 0;} char read(){return 0;}
 void println(const char*s){std::puts(s);}
 void printf(const char*f,...){va_list a;va_start(a,f);std::vprintf(f,a);va_end(a);}
} Serial;
uint32_t millis(){return clock_ms;}
void delay(unsigned x){clock_ms+=x;}
void pinMode(int,int){}
void digitalWrite(int p,int v){if(p==26){if(v&&!fire_level)++rising_edges;fire_level=v;}}
void analogSetPinAttenuation(int,int){}
uint32_t analogReadMilliVolts(int p){return p==34?1850:adc_cap;}
bool ledcAttach(int,uint32_t,uint8_t){++attaches;return true;}
bool ledcWrite(int,uint32_t){return true;}
bool ledcDetach(int){return true;}
uint32_t ledcChangeFrequency(int,uint32_t hz,uint8_t){return hz;}
#include "bench_exact.cpp"
int main(){
 setup();clock_ms=100;
 command("F");int before=rising_edges;
 command("p");loop();
 std::printf("RESULT F then p: rising edges during p = %d, final FIRE = %d\n",rising_edges-before,fire_level);
 stopAll("reset");clock_ms=1000;before=rising_edges;
 command("p");loop();
 std::printf("RESULT p from low: rising edges during p = %d\n",rising_edges-before);
 stopAll("reset");clock_ms=2000;int starts=attaches;
 command("F");command("t");loop();adc_cap=0;
 for(unsigned t=2100;t<=32000;t+=100){clock_ms=t;loop();}
 command("F"); // end T6 with FIRE low, as documented
 std::printf("RESULT T6 recipe: PWM starts = %d, final mode = %d, ARM = %d\n",attaches-starts,int(mode),armOn);
 stopAll("reset");clock_ms=40000;adc_cap=0;command("t");
 for(unsigned t=40100;t<=100000;t+=100){clock_ms=t;loop();}
 std::printf("RESULT flat-zero VCAP after 60 s: mode = %d, ARM = %d\n",int(mode),armOn);
}
```

```sh
c++ -std=c++17 -I/tmp/fc-pcb-pass3 /tmp/fc-pcb-pass3/bench_probe.cpp -o /tmp/fc-pcb-pass3/bench_probe
/tmp/fc-pcb-pass3/bench_probe | rg 'RESULT|FIRE edge sent'
```

## Reproduction: FIRE versus dump

Run this from the repository root against the reviewed commit, with Python/numpy and ngspice installed:

```python
import importlib.util,sys,re,json
from pathlib import Path
sys.argv=['probe']
spec=importlib.util.spec_from_file_location('s','hardware/stimulus/sim/system.py');s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)
s.ptable=lambda: '0, 0, 1000, 0'  # charger disabled; no cached charger.json input
# Isolate pulse-vs-dump observation: begin with the real 15 uF store charged to 150 V, no charger injection.
base=s.NET.replace('CS vc 0 6.8u IC=0','CS vc 0 15u IC=150')
base=re.sub(r'^BCHG .*$', 'BCHG 0 vc I = 0',base,flags=re.M)
a=base.index('* ---- B9 output:');b=base.index('* ---- B11 peak hold')
base=base[:a]+'* primary dummy load from bringup-v1\nLSER vc s 11u\nRLOAD s pk 10\nRSH shn 0 0.1\n'+base[b:]
arm=[(0,0),(.001,0),(.0011,1),(1,1),(1.0001,0)]
fire=[(0,0),(1.05,0),(1.0501,3.3),(1.0511,3.3),(1.0512,0)]
rows=[]
for case in ['working_SCR','open_SCR']:
 s.NET=base if case=='working_SCR' else base.replace('SSCR scra 0 lat 0 SWSCR','RSCR_OPEN scra 0 1e12')
 w=s.run(case,3,arm,fire,fw_stops=False)
 r={'case':case,'vcap_before_fire_V':s.at(w,'vc',1.049),'vcap_30ms_after_fire_V':s.at(w,'vc',1.0801),'vcap_2s_after_fire_V':s.at(w,'vc',3.0),'adc_30ms_after_fire_V':s.at(w,'adc',1.0801),'adc_2s_after_fire_V':s.at(w,'adc',3.0)}
 rows.append(r);print(r,flush=True)
Path('/tmp/fc-pcb-pass3/fire_dump_probe.json').write_text(json.dumps(rows,indent=2))
```

## Triage

- BP1 open: driver state can suppress the promised edge.
- BP2 open: require timely discharge evidence independent of automatic dump; correct T6 coverage.
- BP3 open: bound stage-1 charging when readback is flat/invalid.
- BP4 open: reconcile stage-1 voltage claim with its error budget.

These findings are proposals for the owner/implementer. They are not an instruction to change circuitry, order, energize, or buy test equipment.

## Triage (Claude, 2026-12-11): all four confirmed in the sketch and fixed in `docs/bench-drive-a.md` / `docs/bringup-v1.md`
- **BP1 fixed:** `p` is refused while FIRE is high ("type F to take it low first"). Codex's probe on the fixed sketch: 0 edges and
  the refusal, instead of a false "FIRE edge sent"; `p` from low still gives 1 edge.
- **BP2 fixed:** after `p` the sketch prints VCAP 30 ms after the edge, judged at < 0.50 V (sim: 0.03 V fired, 1.08 V open SCR);
  after `t` it prints VCAP 80 ms after ARM stops (the no-FIRE control, T7). Both readings fall before the dump starts
  (~0.14-0.25 s after ARM stops, audit E11-2/E1). T5 passes on the 30 ms reading, not on the final voltage. T6 now passes on the
  time to the stop plus the 80 ms reading ≥ 0.95 V, not on 30 s of an idle store.
- **BP3 fixed:** stage-1 watchdog: ARM stops if VCAP hasn't risen 0.10 V within 2 s of ARM, or isn't at the stop in 20 s
  (bounds from the sim's ~74 mW at 40 kHz: ~100 V in 2 s, INF). Codex's probe: flat-zero VCAP now stops at 2 s (was still
  charging at 60 s). Still sensor-dependent: a VCAP reading that is wrong but rising isn't caught; T4's meter comparison is that check.
- **BP4 fixed:** the stop is 1.05 V (140 V nominal; 147.8 V at a 5 % low ADC, ~149 V with the meter on): ≤ 150 V within the
  stated error. The second stop is 1.15 V (~154 V). T4 compares the meter with the sketch at the stop.
- Sketch compiles for `esp32:esp32:esp32` (core 3.3.11); never run on a board.
