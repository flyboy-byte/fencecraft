#!/usr/bin/env python3
"""Marx output stage: does a ground-triggered breakover cascade fire all stages? (owner asked, 2026-12-08, #116 f)

Circuit (PROPOSED (Claude) 2026-12-08, BLOCKS.md B9 alternatives):
  N stages, cap C_M each, charged in parallel to V0 through R_C charge resistors (tops t_k via R_C to t_(k-1), bottoms
  b_k via R_C to b_(k-1); b_1 = GND, t_1 fed by the 312 V charger). Stage switch S_k (k = 1..N-1): SCR, anode t_k,
  cathode b_(k+1); gate driven by a breakover string (2 x SMBJ200A-class TVS, ~470 V, + a blocking diode + 100 ohm)
  from its anode, gate-cathode 1 kOhm. Load from t_N to the OUTPUT SCR's anode; output SCR cathode -> 0.5 ohm delivery
  shunt -> GND, gate from the existing ground-referenced FIRE one-shot (BLOCKS.md B7).
  The load path is open until the output SCR fires, so the electrodes carry no current while charging (both sit at V0).
  Firing it pulls t_N down; b_N follows, S_(N-1) sees ~2 V0, breaks over, and so on down the stack.
SCR: two-transistor model (behavioural; latches, holds, turns on in ~1 us). Strays: 5 pF from every stage node to GND,
1 uH to the load (guesses). Firing into air: the load is the electrode/hair capacitance.

Attempt A1 (2026-12-08): breakover gates (2 x TVS ~470 V anode -> gate), only the output SCR triggered. FAILED, 0 of 9
stages fired: pulling the top of the stack down drags the whole stack through the charge resistors, so each switch sees
V0 + V0/(N-1) ~ 347 V, short of breakover. A real Marx cascades on stray capacitance holding each node for the
switch's turn-on time; SCRs take ~us, which needs charge resistors so large that charging takes minutes. Same run:
10 kOhm charge resistors too slow (stages 3-10 never reached 95 % in 0.6 s).
Attempt A2 (this code): every stage triggered directly by an opto triac (LED side at GND, ~5 kV isolation class),
gate fed from the stage's own anode through 1 kOhm; stages fire up to 5 us apart (opto spread, a guess);
charge resistors 2 kOhm.
Pass marks, written before the first run (2026-12-08; the first run's results were a set-up artefact: UIC left the
SCR models' inner nodes at 0 V, so every switch latched at t = 0. Fixed by charging at the operating point; marks unchanged):
  M1 loads 50 / 400 / 2000 ohm: all N-1 stage switches conduct (> 0.5 A), the last within 20 us of FIRE.
  M2 no FIRE, stack held at 330 V (the OV cut) for 2 ms: no switch conducts.
  M3 charge from 0 with a 312 V source behind 50 ohm: every stage within 5 % of 312 V in <= 0.5 s.
Reported, no mark: energy into each load, peak voltage, what's left on the stack; air (15 pF) and a hair gap (50 pF).
Usage: python3 sim/marx_trigger.py
"""
import json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
N, CM, V0, RC = 10, 0.33e-6, 312.0, 2e3
JITTER = 5e-6      # opto turn-on spread across stages, a guess (INF); stage k fires at FIRE + k/(N-2) * JITTER      # 10 x 0.33 uF: 0.16 J stored, ~ the transformer's 0.14 J delivered
LOADS = {"50": "RL out ld 50", "400": "RL out ld 400", "2k": "RL out ld 2k",
         "hair 50pF": "RL out ld 100Meg\nCL out ld 50p", "air 15pF": "RL out ld 1G\nCL out ld 15p"}

SCR = """.subckt SCR A G K
QP G n1 A QPM
QN n1 G K QNM
.model QPM PNP(Is=1e-13 Bf=3 Re=0.01 Rc=0.02 Cje=50p Cjc=10p Tf=0.5u)
.model QNM NPN(Is=1e-13 Bf=20 Re=0.01 Rc=0.02 Cje=50p Cjc=10p Tf=0.2u)
.ends
.model DTVS D(Is=1e-12 Rs=5 BV=470 IBV=1m)
.model DBL D(Is=1e-9 Rs=0.5 BV=1k)
"""


def stack(v0, charge_src=False):
    L = ["* marx", SCR]
    for k in range(1, N + 1):
        b = "0" if k == 1 else f"b{k}"
        L.append(f"C{k} t{k} {b} {CM}")
        L.append(f"CST{k} t{k} 0 5p")
        if k > 1:
            L.append(f"CSB{k} {b} 0 5p")
            L.append(f"RT{k} t{k-1} t{k} {RC}")
            L.append(f"RB{k} {'0' if k == 2 else f'b{k-1}'} {b} {RC}")
        if k < N:   # stage switch k: anode t_k, cathode b_(k+1), breakover gate
            L.append(f"X{k} t{k} g{k} b{k+1} SCR")
            L.append(f"RGK{k} g{k} b{k+1} 1k")
            # A2 (opto): anode -> 1 kOhm -> opto triac (switch, LED side at GND) -> gate; fires from the stage's own voltage
            L.append(f"RGA{k} t{k} ga{k} 1k\nSO{k} ga{k} g{k} oc{k} 0 SWO")
            L.append(f"VOC{k} oc{k} 0 PWL(0 0 {{tf_{k}}} 0 {{tf2_{k}}} 5 {{tf3_{k}}} 5 {{tf4_{k}}} 0)")
    L = [x for x in L if x]
    L.append(f"LOUT t{N} out 1u")
    # output SCR in the load return, ground-referenced, gate from the FIRE one-shot (40 mA for 170 us)
    L.append("XO ld go sh SCR\nRGKO go sh 1k\nRSH sh 0 0.5")
    L.append(".model SWO SW(Vt=2.5 Vh=0 Ron=50 Roff=1e11)")
    L.append("VFIRE fr 0 PWL(0 0 {tf} 0 {tf2} 3.3 {tf3} 3.3 {tf4} 0)\nRFG fr go 75")
    if charge_src:   # the charger as a 312 V ramp over 0.3 s behind 50 ohm (the real one takes ~0.8 s per 0.33 J)
        L.append("VCH chg 0 PWL(0 0 0.3 312)\nRCH chg t1 50")
    else:            # stack charged at the operating point, charger disconnected at 1 us (switches all off then)
        L.append(f"VCH chg 0 DC {v0}\nSCH chg t1x cctl 0 SWC\nRCH t1x t1 50\nVCC cctl 0 PWL(0 5 1u 5 1.01u 0)")
        L.append(".model SWC SW(Vt=2.5 Vh=0 Ron=0.01 Roff=1e12)")
    return "\n".join(L) + "\n"


def run(name, load, tstop, fire=True, v0=V0, charge=False, step="10n"):
    tf = 5e-6 if fire else 1.0
    fmt = dict(tf=tf, tf2=tf + 1e-8, tf3=tf + 170e-6, tf4=tf + 170e-6 + 1e-8)
    for k in range(1, N):
        d = tf + (k - 1) / max(N - 2, 1) * JITTER
        fmt.update({f"tf_{k}": d, f"tf2_{k}": d + 1e-8, f"tf3_{k}": d + 170e-6, f"tf4_{k}": d + 170e-6 + 1e-8})
    net = stack(0 if charge else v0, charge).format(**fmt)
    net += LOADS.get(load, "RL out ld 400") + "\n"
    if charge:   # no FIRE path matters; keep the output SCR off
        pass
    meas = []
    for k in range(1, N):   # current into each stage switch, via the TVS-free anode: i through the SCR = cap discharge
        meas.append(f"let is{k} = abs(@q.x{k}.qp[ie])")
    net += f""".options method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 itl4=300 chgtol=1e-14
.tran {step} {tstop} 0 {step}
.save all @q.xo.qn[ic] {' '.join(f'@q.x{k}.qp[ie]' for k in range(1, N))}
.control
run
"""
    dat = tempfile.mktemp(suffix=".txt")
    cols = " ".join(f"@q.x{k}.qp[ie]" for k in range(1, N))
    net += f"wrdata {dat} v(out,ld) v(sh) v(t{N}) {cols} " + " ".join((f'v(t{k})' if k == 1 else f'v(t{k},b{k})') for k in range(1, N + 1)) + "\n.endc\n.end\n"
    with tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False) as fh:
        fh.write(net); path = fh.name
    res = subprocess.run(["ngspice", "-b", path], capture_output=True, text=True, timeout=1200)
    os.unlink(path)
    if not os.path.exists(dat) or "aborted" in res.stdout:
        sys.exit(f"FAIL {name}: run did not finish\n{res.stdout[-1500:]}{res.stderr[-600:]}")
    import numpy as np
    d = np.loadtxt(dat); os.unlink(dat)
    t = d[:, 0]
    col = lambda i: d[:, 1 + 2 * i]
    vload, vsh = col(0), col(1)
    isw = [np.abs(col(3 + k)) for k in range(N - 1)]
    vst = [col(3 + (N - 1) + k) for k in range(N)]
    w = dict(t=t, vload=vload, iload=vsh / 0.5, isw=isw, vst=vst, tf=tf)
    return w


def first_on(t, i, thr=0.5):
    idx = np.nonzero((i > thr) & (t > 2e-6))[0]
    return float(t[idx[0]]) if len(idx) else None


import numpy as np


def main():
    os.makedirs(OUT, exist_ok=True)
    res, fails = {}, []
    rl = {"50": 50, "400": 400, "2k": 2000}
    for load in ("50", "400", "2k", "hair 50pF", "air 15pF"):
        w = run(load, load, 300e-6)
        on = [first_on(w["t"], i) for i in w["isw"]]
        fired = sum(x is not None for x in on)
        last = max((x for x in on if x is not None), default=None)
        r = dict(fired=fired, of=N - 1, last_us=(last - w["tf"]) * 1e6 if last else None,
                 vpk_kV=float(np.max(np.abs(w["vload"]))) / 1e3, iload_pk=float(np.max(np.abs(w["iload"]))),
                 stack_left_V=float(sum(v[-1] for v in w["vst"])))
        if load in rl:
            m = w["t"] >= w["tf"]
            r["e_load_J"] = float(np.trapezoid(w["vload"][m] ** 2 / rl[load], w["t"][m]))
            if not (fired == N - 1 and last is not None and (last - w["tf"]) <= 20e-6):
                fails.append(f"M1 {load}: {fired}/{N-1} fired, last {r['last_us']}")
        res[load] = r
    w = run("no fire 330 V", "400", 2e-3, fire=False, v0=330.0, step="100n")
    fired = sum(first_on(w["t"], i) is not None for i in w["isw"])
    res["M2 no FIRE at 330 V"] = dict(fired=fired)
    if fired: fails.append(f"M2: {fired} switches fired with no FIRE at 330 V")
    w = run("charge", "400", 0.6, fire=False, charge=True, step="20u")
    t95 = []
    for v in w["vst"]:
        idx = np.nonzero(v >= 0.95 * 312)[0]
        t95.append(float(w["t"][idx[0]]) if len(idx) else None)
    res["M3 charge"] = dict(t95_s=[round(x, 3) if x else None for x in t95])
    if any(x is None or x > 0.5 for x in t95): fails.append(f"M3: stages to 95 % {res['M3 charge']['t95_s']}")
    for k, v in res.items():
        print(k, {a: (round(b, 3) if isinstance(b, float) else b) for a, b in v.items()})
    json.dump(dict(results=res, fails=fails), open(os.path.join(OUT, "marx_trigger.json"), "w"), indent=1, default=float)
    print("PASS marx trigger sim" if not fails else "FAIL marx trigger sim: " + " | ".join(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
