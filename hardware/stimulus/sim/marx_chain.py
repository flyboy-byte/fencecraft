#!/usr/bin/env python3
"""Marx A3: chained opto trigger, so no opto stands off the whole stack (2026-12-08, round 7).

Why: A2 (marx_trigger.py) drives every stage opto's LED from VBAT at ground; the top opto then stands off ~(N-1) x V0
= 2.8 kV during erection, and the MOC3052SM (UMW, C3014301) datasheet states no working or repetitive-peak isolation,
only VISO 5000 Vrms (1-minute test). Idea (PROPOSED, Claude): opto k's LED is in series with stage k-1's gate current,
so it lives at stage k-1's potential and its triac at stage k's. Only opto 1 is driven from ground (the FIRE one-shot).
  gate path of stage k: t_k -> R_GA (6.8 kOhm: ~46 mA from 312 V, MOC3052 IF max 60 mA) -> triac k -> LED (k+1) -> g_k
Opto model (INF, nothing in the UMW sheet on timing): the triac closes once the LED current, low-passed with TAU_ON,
passes IFT = 10 mA (MOC3052 class), and opens when it falls below. The SCR latches on its own once triggered.
Pass marks, written before the first run:
  C1 loads 50 / 400 / 2000 ohm: all N-1 stage switches conduct (> 0.5 A), the last within 100 us of FIRE.
  C2 no FIRE, stack held at 330 V for 2 ms: no switch conducts.
  C3 every chained opto (k >= 2) sees at most 2 x V0 = 624 V between its LED side and its triac side during the pulse.
Run for TAU_ON = 0.5, 2 and 5 us (the opto's turn-on time is unknown, so the answer is a threshold, not a verdict).
A3 result (2026-12-08): the LED pulse lasts only until SCR k-1 latches (0.7-1.5 us): 9/9 at TAU_ON 0.5 us, 1/9 at 2 and
5 us; LED peaks to 138 mA; 954 V across one opto at 50 ohm. FAILS for any realistic photo-triac.
A3b (--stretch, same marks): CD (2.2 nF, charged from t_k through 1 MOhm, at stage k's own potential) feeds the triac and
the next LED through R_GA, so the drive lasts ~15 us after the SCR latches and peaks at <= V0 / 6.8k = 46 mA.
Usage: python3 sim/marx_chain.py [--stretch]
"""
import json, os, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import marx_trigger as mt

N, CM, V0, RC = mt.N, mt.CM, mt.V0, mt.RC
STRETCH = "--stretch" in sys.argv
OUT = mt.OUT


def stack(v0, tau):
    L = ["* marx chained", mt.SCR, ".model DLED D(Is=1e-18 N=1.8 Rs=2)", ".model SWO SW(Vt=10 Vh=0.5 Ron=50 Roff=1e11)"]
    for k in range(1, N + 1):
        b = "0" if k == 1 else f"b{k}"
        L += [f"C{k} t{k} {b} {CM}", f"CST{k} t{k} 0 5p"]
        if k > 1:
            L += [f"CSB{k} {b} 0 5p", f"RT{k} t{k-1} t{k} {RC}", f"RB{k} {'0' if k == 2 else f'b{k-1}'} {b} {RC}"]
        if k < N:
            L += [f"X{k} t{k} g{k} b{k+1} SCR", f"RGK{k} g{k} b{k+1} 1k"]
            if STRETCH:   # A3b: a local cap holds the gate/LED drive after the SCR latches (tau ~ 2.2 nF x 6.8 kOhm)
                L += [f"RCHG{k} t{k} gc{k} 1Meg", f"CD{k} gc{k} b{k+1} 2.2n", f"RGA{k} gc{k} ga{k} 6.8k"]
            else:
                L += [f"RGA{k} t{k} ga{k} 6.8k"]
            nxt = k + 1
            if nxt < N:   # triac k -> LED of opto k+1 -> sense -> gate k
                L += [f"SO{k} ga{k} gx{k} oc{k} 0 SWO", f"DL{nxt} gx{k} gy{k} DLED", f"VL{nxt} gy{k} g{k} 0"]
            else:
                L += [f"SO{k} ga{k} g{k} oc{k} 0 SWO"]
            if k == 1:    # opto 1: LED from the ground FIRE one-shot, 20 mA for 170 us (B7)
                L += ["BOC1 oci1 0 V = 1000 * 0.02 * (v(fr) > 1.6)"]
            else:         # control = 1000 x LED current (mA -> V), so Vt = 10 is IFT = 10 mA
                L += [f"BOC{k} oci{k} 0 V = 1000 * max(i(VL{k}), 0)"]
            L += [f"ROC{k} oci{k} oc{k} 1k", f"COC{k} oc{k} 0 {tau / 1e3}"]
    L.append(f"LOUT t{N} out 1u")
    L.append("XO ld go sh SCR\nRGKO go sh 1k\nRSH sh 0 0.5")
    L.append("VFIRE fr 0 PWL(0 0 {tf} 0 {tf2} 3.3 {tf3} 3.3 {tf4} 0)\nRFG fr go 75")
    L.append(f"VCH chg 0 DC {v0}\nSCH chg t1x cctl 0 SWC\nRCH t1x t1 50\nVCC cctl 0 PWL(0 5 1u 5 1.01u 0)")
    L.append(".model SWC SW(Vt=2.5 Vh=0 Ron=0.01 Roff=1e12)")
    return "\n".join(L) + "\n"


def run(load, tstop, tau, fire=True, v0=V0, step="10n"):
    tf = 5e-6 if fire else 1.0
    net = stack(v0, tau).format(tf=tf, tf2=tf + 1e-8, tf3=tf + 170e-6, tf4=tf + 170e-6 + 1e-8)
    net += mt.LOADS[load] + "\n"
    dat = tempfile.mktemp(suffix=".txt")
    isw = " ".join(f"@q.x{k}.qp[ie]" for k in range(1, N))
    iso = " ".join(f"v(gy{k - 1},ga{k})" for k in range(2, N))      # LED side of opto k vs its triac side
    net += f""".options method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 itl4=300 chgtol=1e-14
.tran {step} {tstop} 0 {step}
.save all {isw}
.control
run
wrdata {dat} v(out,ld) v(sh) {isw} {iso} {' '.join(f'i(VL{k})' for k in range(2, N))}
.endc
.end
"""
    with tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False) as fh:
        fh.write(net); path = fh.name
    res = subprocess.run(["ngspice", "-b", path], capture_output=True, text=True, timeout=1200)
    os.unlink(path)
    if not os.path.exists(dat):
        sys.exit(f"FAIL {load}: no data\n{res.stdout[-1500:]}{res.stderr[-600:]}")
    d = np.loadtxt(dat); os.unlink(dat)
    c = lambda i: d[:, 1 + 2 * i]
    t = d[:, 0]
    isw_ = [np.abs(c(2 + k)) for k in range(N - 1)]
    iso_ = [np.abs(c(2 + (N - 1) + k)) for k in range(N - 2)]
    led = [c(2 + (N - 1) + (N - 2) + k) for k in range(N - 2)]
    return dict(t=t, vload=c(0), isw=isw_, iso=iso_, led=led, tf=tf)


def main():
    res, fails = {}, []
    for tau in ((2e-6, 5e-6, 10e-6) if STRETCH else (0.5e-6, 2e-6, 5e-6)):
        tag = f"tau {tau * 1e6:g} us"
        for load in ("50", "400", "2k"):
            w = run(load, 300e-6, tau)
            on = [mt.first_on(w["t"], i) for i in w["isw"]]
            fired = sum(x is not None for x in on)
            last = max((x for x in on if x is not None), default=None)
            iso = max(float(x.max()) for x in w["iso"])
            ledpk = [round(float(x.max()) * 1e3, 1) for x in w["led"]]
            ledw = [round(float(np.sum(np.diff(w["t"], prepend=0)[x > 0.01])) * 1e6, 2) for x in w["led"]]
            r = dict(fired=fired, of=N - 1, last_us=round((last - w["tf"]) * 1e6, 1) if last else None,
                     iso_max_V=round(iso, 1), led_pk_mA=ledpk, led_us_above_10mA=ledw,
                     vpk_kV=round(float(np.max(np.abs(w["vload"]))) / 1e3, 3))
            res[f"{tag}, {load}"] = r
            if not (fired == N - 1 and last is not None and last - w["tf"] <= 100e-6):
                fails.append(f"C1 {tag} {load}: {fired}/{N-1}, last {r['last_us']}")
            if fired == N - 1 and iso > 2 * V0:
                fails.append(f"C3 {tag} {load}: {iso:.0f} V")
            print(f"{tag}, {load}", r, flush=True)
    w = run("400", 2e-3, 2e-6, fire=False, v0=330.0, step="100n")
    fired = sum(mt.first_on(w["t"], i) is not None for i in w["isw"])
    res["C2 no FIRE 330 V"] = dict(fired=fired)
    if fired: fails.append(f"C2: {fired} fired")
    print("C2", res["C2 no FIRE 330 V"])
    json.dump(dict(results=res, fails=fails), open(os.path.join(OUT, "marx_chain" + ("_stretch" if STRETCH else "") + ".json"), "w"), indent=1)
    print("PASS marx chain sim" if not fails else "FAIL marx chain sim: " + " | ".join(fails))


if __name__ == "__main__":
    main()
