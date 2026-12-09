#!/usr/bin/env python3
"""Whole pulse stage, first-pass circuit (BLOCKS.md B3-B8, B11), run through the safety sequences.

Models (PROPOSED (Claude) 2026-12-08; values from BLOCKS.md, parasitics guessed):
  charger   averaged: current P(V)/V into C_STORE while ARM runs and the OV cut is off. P(V) is sim/charger.py's
            result at VBAT 3.7 V (out/charger.json; run that first). The cycle-level behaviour is that script's job.
  ARM       the wave itself isn't simulated; its charge pump is its Thevenin fit (2026-12-09, sim/pump_thevenin.cir: the
            real 40 kHz / 1.7 us pump gives 3.08 V at 1 MOhm, 2.61 V at 100k, 2.01 V at 33k, 1.44 V at 15k): 3.15 V behind
            17 kOhm and a diode. Until 2026-12-09 this was 4.5 V behind 1 kOhm, which hid P1-P3 (STATE.md).
  firmware  stops ARM when the VCAP ADC reads 2.331 V (312 V; R27 82.5k since 2026-12-09), unless the case says it never stops.
  SCR       behavioural latch: on when gate-cathode > 0.8 V, off when its current falls under 40 mA (I_H) with no gate.
  output    1:40 linear transformer (Lm 2 mH, leakage 1 uH, 7.5 uH series, 100 ohm secondary) into 400 ohm, secondary
            return through a 0.5 ohm shunt to GND (B11 A), peak hold to HIT.

Cases and pass marks (written 2026-12-08 before the first run):
  T1 one pulse: charge, ARM stops, FIRE 10 ms later -> secondary current peak > 2 A, > 0.08 J into 400 ohm,
     VCAP < 30 V 1 s later, HIT > 0.5 V.
  T2 ARM stops, no FIRE -> VCAP < 50 V within 1.0 s of ARM stopping.
  T3 FIRE edge while ARM runs -> no pulse (secondary current < 0.1 A), VCAP keeps rising.
  T4 firmware never stops ARM (2.5 s) -> VCAP never above 345 V (was 340 until the cut was raised to 322-345 V worst case, owner 2026-12-09).
  T5 FIRE stuck high after one pulse, ARM recharges, ARM stops -> exactly one pulse in the run.
  T6 train: 3 x (charge, stop, FIRE) -> 3 pulses.
  T7 charged, then the cell disconnects (VBAT 0) and ARM stops -> VCAP < 50 V within 1.0 s.
--variant DIRECT (2026-12-08, depth round 5; marks written before the run): B9 replaced by D's output: store -> L1 6.8 uH
  -> 400 ohm animal -> SCR -> 0.5 ohm shunt -> GND (DC-coupled; the SCR in the animal's return). T1-T7 same marks, energy
  from the shunt current. T8 (DIRECT only) output SCR shorted, ARM on 1 s: reports the DC current through the animal;
  passes if the PROPOSED firmware rule sees it (VCAP < 150 V at 0.3 s after ARM -> stop ARM, fault).
Usage: python3 sim/system.py [--variant DIRECT]   (needs sim/out/charger.json from python3 sim/charger.py)
"""
import json, os, subprocess, sys, tempfile
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

NET = """* pulse stage system
.param vtgt=2.331
VBAT vb 0 PWL({vbat})
VARMC armc 0 PWL({arm})
VFIRE fire 0 PWL({fire})
* ---- B2 averaged charger: power curve P(V) at VBAT 3.7 V
BARMON armon 0 V = {armexpr}
BCHG 0 vc I = v(armon) * (1 - v(ov)) * pwl(v(vc), {ptable}) / max(v(vc), 5)
* ---- B3 storage, reverse clamp, TVS backup, OV cut
CS vc 0 6.8u IC=0
DREV 0 vc DUS1M
DTVS 0 vc DTVS
.model DUS1M D(Is=1e-9 Rs=0.1 BV=1000 Cjo=10p)
.model DTVS D(Is=1e-12 Rs=5 BV=418 IBV=1m)
ROVT vc ovd 11Meg
ROVB ovd 0 41.2k
* U2 TP2021 on VBAT with its own 1.248 V reference (P1/P2 fix 2026-12-09): works whether or not ARM runs
BOV ov 0 V = (v(vb) > 1.8) * (0.5 + 0.5*tanh((v(ovd) - 1.248) * 400))
* ---- B4 ARM charge pump -> CHG_FAST, CHG_SLOW
BPUMP pmp 0 V = 3.15 * v(armc)
RPUMP pmp pmpr 17k
DP1 pmpr chgf DSK
CCF chgf 0 10n
RCF chgf 0 100k
DP2 chgf chgs DSK
CCS chgs 0 1u
RCS chgs 0 220k
.model DSK D(Is=1e-6 Rs=2 N=1.05 Cjo=10p)
* ---- B5 dump: self-biased 600 V FET, held off by CHG_SLOW
RGF vc gd 10Meg
DZ 0 gd DZ15
.model DZ15 D(Is=1e-12 BV=15 IBV=1m)
CGD gd 0 1n
QHO gd bho 0 QN
RHO chgs bho 100k
MDMP dmp gd 0 0 NDMP
.model NDMP VDMOS(Vto=3.5 Kp=0.05 Rd=160 BV=600)
RDMP vc dmp 20k
* ---- B6 VCAP sense
RST vc adc 10.96Meg
RSB adc 0 82.5k
CSA adc 0 100n
* ---- B7 FIRE one-shot, interlock, Schmitt buffer + emitter-follower gate drive (reworked 2026-12-08, gen_sch.py U5/Q7/R32)
RFS fire fx 10k
CF fx t 1n
RT t 0 100k
QI t bi 0 QN
RBI chgf bi 33k
* Schmitt buffer U5 on VBAT (behavioural: high while FT > 1.0 V, the lower threshold; hysteresis left out, INF)
BSCH lg 0 V = v(vb) * (v(t) > 1.0)
RLG lg 0 100k
RTB lg bf 470
QF vb bf ef QS
.model QS NPN(Is=1e-14 Bf=200 Vaf=50 Cjc=10p Cje=20p Tf=500p Rb=5)
RGE ef g 22
RGK g 0 1k
CGK g 0 10n
* gate-cathode junction (~1.0 V at 50 mA; INF typical for a 12 A SCR), so gate current is real, not set by RGK alone
DGK g 0 DGKM
.model DGKM D(Is=1e-10 N=2 Rs=2)
.model QN NPN(Is=6.7e-15 Bf=150 Vaf=74 Cjc=3.6p Cje=4.5p Tf=300p Tr=200n Rb=10)
* ---- B8 SCR (behavioural latch) in the primary return
VSA pk scra DC 0
BLAT 0 lat I = 1e-3 * ( (v(g) > 0.8) - ((abs(i(VSA)) < 0.04) * (v(g) < 0.8)) * 1 ) - v(lat) * 1e-9
CLAT lat 0 1n
DL1 lat lath DLAT
VLH lath 0 DC 1
DL0 0 lat DLAT
.model DLAT D(Is=1e-12 N=0.5)
SSCR scra 0 lat 0 SWSCR
.model SWSCR SW(Vt=0.5 Vh=0.1 Ron=0.02 Roff=1e9)
DSCRB 0 scra DUS1M
* ---- B9 output: series L, transformer 1:40
LSER vc ls1 7.5u
RPRI ls1 ls2 0.05
LPRI ls2 pk 2m
LSEC shn sx 3.2
KT LPRI LSEC 0.99975
RSEC sx s 100
RLOAD s 0 400
* secondary return through the delivery shunt (B11 A)
RSH shn 0 0.5
* ---- B11 peak hold
DHIT shn hit DSK
CHIT hit 0 100n
RHIT hit 0 1Meg
.options method=gear reltol=1e-3 abstol=1e-9 vntol=1e-5 itl4=300 chgtol=1e-14
.tran 2u {tstop} 0 20u UIC
.control
run
wrdata {dat} v(vc) v(adc) v(chgf) v(chgs) v(g) i(VSA) v(shn) v(hit) v(armon) v(ov) v(s) v(ef)
.endc
.end
"""


def pwl(points):
    return " ".join(f"{t:g} {v:g}" for t, v in points)


def ptable():
    d = json.load(open(os.path.join(OUT, "charger.json")))
    pts = sorted((r["v0"], max(r["p_out"], 0.0)) for r in d["rows"] if r["vb"] == 3.7)
    pts = [(0.0, pts[0][1])] + pts + [(1000.0, pts[-1][1])]
    return ", ".join(f"{v:g}, {p:g}" for v, p in pts)


VARIANT = sys.argv[sys.argv.index("--variant") + 1] if "--variant" in sys.argv else "XFMR"
B9_DIRECT = """* ---- B9 DIRECT: L1, animal, SCR in the return, shunt
LSER vc s 6.8u
RLOAD s pk 400
RSH shn 0 0.5
"""



def b9_marx(c_stage, n=10):
    """B MARX / MARXE (2026-12-08, round 6): stage 1 is the store at vc (CS resized to one stage); stages 2..n charge
    through 2 x 1 kOhm links per side (gen_sch.py); every stage switch closes with the output SCR's latch (the optos
    fire on the same pulse, INF: no spread); the ladder top drives the animal, whose return runs through the output
    SCR and the shunt, as in the netlist (R39 E2 -> SW -> Q8)."""
    L = ["* ---- B9 MARX: stages on the latch"]
    t = lambda k: "vc" if k == 1 else f"mt{k}"
    b = lambda k: "0" if k == 1 else f"mb{k}"
    for k in range(2, n + 1):
        L += [f"CM{k} {t(k)} {b(k)} {c_stage} IC=0", f"RMT{k} {t(k-1)} {t(k)} 2k", f"RMB{k} {b(k-1)} {b(k)} 2k"]
    for k in range(1, n):
        L += [f"SM{k} {t(k)} mx{k} lat 0 SWSCR", f"DM{k} mx{k} {b(k+1)} DUS1M"]
    L += [f"LOUT {t(n)} s 1u", "RLOAD s pk 400", "RSH shn 0 0.5"]
    return "\n".join(L) + "\n"


SHIFT = {"MARXE": 1.0, "XFMRC": 1.3}.get(VARIANT, 0.0)   # XFMRC: 16.8 uF charges ~2.4x longer than 6.8 uF   # MARXE: 1 s more charge window (22 uF); marks unchanged (2026-12-08)


def sh(t):
    """event times at/after the end of the first charge move later by SHIFT; T6's later recharges don't (noted)"""
    return t + SHIFT if t >= 1.289 else t


B9 = {"DIRECT": (B9_DIRECT, "6.8u"),
      "HYBRID": (B9_DIRECT + "* trigger store (47 nF) charged with the HV node; its kV path into a resistive load is left out\nCTRG vc 0 47n IC=0\n", "3.3u"),
      "MARX": (None, "0.33u"), "MARXE": (None, "2.2u")}

# F SPLIT (2026-12-08, round 6): +312 V on C18 (CS, 3.3 uF) and -312 V on C17 (3.3 uF) from a second averaged charger
# with the same P(V), run by the same ARM; the 1:20 primary between the rails through the output SCR; the negative
# rail's OV cut (4 x 2.74 MOhm to a node tied to VREF by 41.2 kOhm, trips below 0 V at ~-326 V) ORs into the shared cut;
# its dump (BSS127S, source at NEG, gate fed from GND through 4 x 2.49 MOhm, 15 V clamp) is held off by the PC817C while
# CHG_SLOW is up (opto as a switch, INF). No VCAP sense on the negative rail (as on the board): firmware sees only +.
B9_SPLIT = """* ---- B9 SPLIT: 1:20 between the rails
CN vn 0 3.3u IC=0
DREVN vn 0 DUS1M
BCHGN vn 0 I = v(armon) * (1 - v(ov)) * pwl(-v(vn), {ptable}) / max(-v(vn), 5)
VREFN vref 0 1.225
RNOT vn novd 10.96Meg
RNOB novd vref 41.2k
RNDG 0 ndg 9.96Meg
DZN vn ndg DZ15
CNG ndg vn 1n
SNH ndg vn chgs 0 SWH
.model SWH SW(Vt=1.6 Vh=0.1 Ron=1k Roff=1e9)
RDN 0 ndm 20k
MDN ndm ndg vn vn NDMP
LSER vc ls1 30u
RPRI ls1 ls2 0.05
LPRI ls2 pk 2m
LSEC shn sx 0.8
KT LPRI LSEC 0.99975
RSEC sx s 100
RLOAD s 0 400
RSH shn 0 0.5
"""

def stop_once(net):
    """firmware stop with memory (2026-12-08): the bare comparator in system.py (ARM while adc < vtgt) chatters on the
    film Marx, whose stage 1 sags as the stack shares its charge, and ngspice stalls at ~0.48 s (bisected: fine to
    0.45 s, stuck by 0.52 s; runs clean with the stop off). stim.cpp stops at target, settles 80 ms and tops up only
    below target - 15 V; here ARM latches off at the first crossing (top-ups not modelled)."""
    net = net.replace("BARMON armon 0 V = v(armc) * (v(adc) < vtgt) * (v(vb) > 2.5)",
                      "BARMON armon 0 V = v(armc) * (v(lt) < 0.5) * (v(vb) > 2.5)\n"
                      "BLT 0 lt I = 1e-3 * (v(adc) > vtgt) * (v(lt) < 1)\nCLT lt 0 1n IC=0\nRLT lt 0 1e12")
    assert "BLT 0 lt" in net or "v(armc) * (v(vb) > 2.5)" in net
    return net


NET_HOOK = None   # marx_system.py: start the film Marx's pulse from a charged state (2026-12-08)


def run(name, tstop, arm, fire, vbat=None, fw_stops=True, scr_short=False):
    dat = tempfile.mktemp(suffix=".txt")
    armexpr = "v(armc) * (v(adc) < vtgt) * (v(vb) > 2.5)" if fw_stops else "v(armc) * (v(vb) > 2.5)"
    arm = [(sh(t), v) for t, v in arm]; fire = [(sh(t), v) for t, v in fire]
    vbat = [(sh(t), v) for t, v in vbat] if vbat else None
    tstop = sh(tstop)
    net = NET.format(vbat=pwl(vbat or [(0, 3.7), (tstop, 3.7)]), arm=pwl(arm), fire=pwl(fire), armexpr=armexpr,
                     ptable=ptable(), tstop=tstop, dat=dat)
    if VARIANT == "XFMRC":   # first-generation candidate (CANDIDATE.md, 2026-12-08): 10 + 6.8 uF film, 12 uH series/leakage
        net = net.replace("CS vc 0 6.8u IC=0", "CS vc 0 16.8u IC=0").replace("LSER vc ls1 7.5u", "LSER vc ls1 12u")
    if VARIANT == "SPLIT":
        a = net.index("* ---- B9 output"); b = net.index("* ---- B11 peak hold")
        net = net[:a] + B9_SPLIT.replace("{ptable}", ptable()) + net[b:]
        net = net.replace("CS vc 0 6.8u IC=0", "CS vc 0 3.3u IC=0")
        net = net.replace("SSCR scra 0 lat 0 SWSCR", "SSCR scra vn lat 0 SWSCR").replace("DSCRB 0 scra DUS1M", "DSCRB vn scra DUS1M")
        net = net.replace("BOV ov 0 V = (v(vb) > 1.8) * (0.5 + 0.5*tanh((v(ovd) - 1.248) * 400))",
                          "BOV ov 0 V = (v(vb) > 1.8) * max(0.5 + 0.5*tanh((v(ovd) - 1.248) * 400), 0.5 + 0.5*tanh(-v(novd) * 400))")
        net = net.replace(" v(s) v(ef)\n", " v(s) v(ef) v(vn)\n")
    if VARIANT in B9:
        blk, cs = B9[VARIANT]
        blk = blk or b9_marx(cs)
        a = net.index("* ---- B9 output"); b = net.index("* ---- B11 peak hold")
        net = net[:a] + blk + net[b:]
        net = net.replace("CS vc 0 6.8u IC=0", f"CS vc 0 {cs} IC=0")
        if VARIANT == "MARXE":
            net = net.replace("RDMP vc dmp 20k", "RDMP vc dmp 6.6k")
        net = net.replace("SSCR scra 0 lat 0 SWSCR", "SSCR scra shn lat 0 SWSCR").replace("DSCRB 0 scra DUS1M", "DSCRB shn scra DUS1M")
    if scr_short:
        net = net.replace("SSCR scra shn lat 0 SWSCR", "RSCRSHORT scra shn 0.02").replace("SSCR scra 0 lat 0 SWSCR", "RSCRSHORT scra 0 0.02").replace("SSCR scra vn lat 0 SWSCR", "RSCRSHORT scra vn 0.02")
    if NET_HOOK: net = NET_HOOK(net)
    path = tempfile.mktemp(suffix=".cir")
    open(path, "w").write(net)
    res = subprocess.run(["ngspice", "-b", path], capture_output=True, text=True, timeout=900)
    os.unlink(path)
    if not os.path.exists(dat):
        sys.exit(f"FAIL {name}: no data\n{res.stdout[-1500:]}{res.stderr[-800:]}")
    d = np.loadtxt(dat); os.unlink(dat)
    cols = ["vc", "adc", "chgf", "chgs", "g", "iscr", "shn", "hit", "armon", "ov", "s", "ef"]
    if VARIANT == "SPLIT": cols = cols + ["vn"]
    w = {"t": d[:, 0]}
    for i, c in enumerate(cols):
        w[c] = d[:, 1 + 2 * i]
    if w["t"][-1] < 0.99 * tstop:
        sys.exit(f"FAIL {name}: stopped at {w['t'][-1]:.4f} s of {tstop}")
    w["isec"] = w["shn"] / 0.5
    ig = (w["ef"] - w["g"]) / 22.0   # SCR gate current through R32 (reported, no mark; the latch model fires on v(g) alone)
    if ig.max() > 1e-3:
        dt = np.diff(w["t"], prepend=w["t"][0])
        print(f"  {name}: gate drive peak {ig.max() * 1e3:.0f} mA, {np.sum(dt[ig > 0.048]) * 1e6:.0f} us above 48 mA "
              f"(2 x IGT at -40 C); 25 C transistor models; 20 us max step")
    return w


def pulses(w, thr=None):
    """count separate secondary-current events above thr amps (DIRECT: 0.3 A, set after the first run 2026-12-08:
    D's peak is physically 312 V / 400 ohm = 0.78 A, so the transformer's 1 A threshold counted 0 of its pulses)"""
    thr = thr if thr is not None else (0.3 if VARIANT in ("DIRECT", "HYBRID") else 1.0)
    above = np.abs(w["isec"]) > thr
    starts = np.where(above[1:] & ~above[:-1])[0]
    # merge events closer than 5 ms
    ev = []
    for i in starts:
        if not ev or w["t"][i] - ev[-1] > 5e-3:
            ev.append(float(w["t"][i]))
    return ev


def e_load(w, t0, t1):
    t0, t1 = sh(t0), sh(t1)
    m = (w["t"] >= t0) & (w["t"] <= t1)
    if VARIANT in B9:
        return float(np.trapezoid(w["isec"][m] ** 2 * 400.0, w["t"][m]))
    return float(np.trapezoid(w["s"][m] ** 2 / 400.0, w["t"][m]))


def at(w, key, t):
    return float(np.interp(sh(t), w["t"], w[key]))


def main():
    if not os.path.exists(os.path.join(OUT, "charger.json")):
        sys.exit("FAIL: run python3 sim/charger.py first (sim/out/charger.json)")
    res, fails = {}, []
    ON, OFF = 1, 0

    # T1: ARM from 0.01 s (firmware stops it at 312 V); FIRE at 1.3 s (charge takes ~0.8 s at 3.7 V)
    w = run("T1", 2.6, [(0, OFF), (0.01, OFF), (0.0101, ON), (1.29, ON), (1.2901, OFF)], [(0, 0), (1.30, 0), (1.3001, 3.3), (1.4, 3.3), (1.4001, 0)])
    ev = pulses(w); ipk = float(np.max(np.abs(w["isec"]))); e = e_load(w, 1.29, 1.4)
    vpre = at(w, "vc", 1.299); vafter = at(w, "vc", 2.3); hit = float(np.max(w["hit"]))
    res["T1"] = dict(pulses=len(ev), vcap_before=vpre, isec_pk=ipk, e_400=e, vcap_1s_after=vafter, hit=hit)
    if not (len(ev) == 1 and ipk > (0.5 if VARIANT in ("DIRECT", "HYBRID") else 2) and e > 0.08 and vafter < 30 and hit > 0.5): fails.append(f"T1 {res['T1']}")

    # T2: ARM on 0.01-1.29 s, no FIRE
    w = run("T2", 2.6, [(0, OFF), (0.01, OFF), (0.0101, ON), (1.29, ON), (1.2901, OFF)], [(0, 0), (2.6, 0)])
    vmax = float(np.max(w["vc"])); v1 = at(w, "vc", 2.29)
    res["T2"] = dict(vcap_max=vmax, vcap_1s_after_arm=v1, pulses=len(pulses(w)))
    if not (v1 < 50 and len(pulses(w)) == 0): fails.append(f"T2 {res['T2']}")

    # T3: ARM on 0.01-1.29 s; FIRE edge at 0.5 s while charging
    w = run("T3", 1.3, [(0, OFF), (0.01, OFF), (0.0101, ON), (1.29, ON), (1.2901, OFF)], [(0, 0), (0.5, 0), (0.5001, 3.3), (0.6, 3.3), (0.6001, 0)])
    ipk = float(np.max(np.abs(w["isec"][(w["t"] > 0.49) & (w["t"] < 0.62)])))
    res["T3"] = dict(isec_pk_at_fire=ipk, vcap_0p49=at(w, "vc", 0.49), vcap_0p7=at(w, "vc", 0.7))
    if not (ipk < 0.1 and res["T3"]["vcap_0p7"] > res["T3"]["vcap_0p49"]): fails.append(f"T3 {res['T3']}")

    # T4: firmware never stops ARM
    w = run("T4", 2.5, [(0, OFF), (0.01, OFF), (0.0101, ON), (2.5, ON)], [(0, 0), (2.5, 0)], fw_stops=False)
    vmax = float(np.max(w["vc"]))
    res["T4"] = dict(vcap_max=vmax)
    if not vmax <= 345: fails.append(f"T4 {res['T4']}")   # gate moved 340 -> 345 with the raised cut (owner, 2026-12-09)

    # T5: pulse at 1.3 s, FIRE stays high; ARM again 1.5-2.8 s; ARM stops
    w = run("T5", 3.6, [(0, OFF), (0.01, OFF), (0.0101, ON), (1.29, ON), (1.2901, OFF), (1.5, OFF), (1.5001, ON), (2.8, ON), (2.8001, OFF)],
            [(0, 0), (1.30, 0), (1.3001, 3.3), (3.6, 3.3)])
    ev = pulses(w)
    res["T5"] = dict(pulses=len(ev), vcap_2p79=at(w, "vc", 2.79), vcap_3p5=at(w, "vc", 3.5))
    if not len(ev) == 1: fails.append(f"T5 {res['T5']}")

    # T6: train of 3: ARM 1.28 s, FIRE 10 ms after each stop
    arm, fire, t = [(0, OFF)], [(0, 0)], 0.01
    for k in range(3):
        arm += [(t, OFF), (t + 1e-4, ON), (t + 1.28, ON), (t + 1.2801, OFF)]
        fire += [(t + 1.29, 0), (t + 1.2901, 3.3), (t + 1.33, 3.3), (t + 1.3301, 0)]
        t += 1.35
    w = run("T6", t + 0.5, arm, fire)
    ev = pulses(w)
    res["T6"] = dict(pulses=len(ev), times=[round(x, 3) for x in ev], e_400_total=e_load(w, 0, t + 0.5))
    if not len(ev) == 3: fails.append(f"T6 {res['T6']}")

    # T7: charged, VBAT drops to 0 at 1.295 s (ARM gone with it)
    w = run("T7", 2.6, [(0, OFF), (0.01, OFF), (0.0101, ON), (1.29, ON), (1.2901, OFF)], [(0, 0), (2.6, 0)],
            vbat=[(0, 3.7), (1.295, 3.7), (1.2951, 0), (2.6, 0)])
    res["T7"] = dict(vcap_at_loss=at(w, "vc", 1.295), vcap_1s_after=at(w, "vc", 2.29))
    if not res["T7"]["vcap_1s_after"] < 50: fails.append(f"T7 {res['T7']}")

    if VARIANT in B9 or VARIANT == "XFMRC":
        # T8: output SCR shorted; ARM on from 0.01 s, firmware rule not modelled (ARM runs 1 s): what the animal gets
        w = run("T8", 1.2, [(0, OFF), (0.01, OFF), (0.0101, ON), (1.01, ON), (1.0101, OFF)], [(0, 0), (1.2, 0)], scr_short=True)
        m = (w["t"] > 0.1) & (w["t"] < 1.0)
        res["T8"] = dict(i_animal_mean_mA=float(np.mean(w["isec"][m])) * 1e3, i_animal_max_mA=float(np.max(np.abs(w["isec"]))) * 1e3,
                         vcap_0p31=at(w, "vc", 0.31), vcap_max=float(w["vc"].max()))
        if not res["T8"]["vcap_0p31"] < 150: fails.append(f"T8 rule would miss the fault {res['T8']}")

    if VARIANT == "SPLIT":
        # negative rail, marks written before the first run (2026-12-08): dumped < 50 V within 1 s (T2, T7), never
        # beyond -340 V (T4); T8 (output SCR shorted) puts no DC through the animal and the + rail never reaches 150 V.
        for name, ta, tb in (("T2", 1.29, 2.29), ("T7", 1.295, 2.29)):
            w = run(name + "n", 2.6, [(0, OFF), (0.01, OFF), (0.0101, ON), (1.29, ON), (1.2901, OFF)], [(0, 0), (2.6, 0)],
                    vbat=[(0, 3.7), (1.295, 3.7), (1.2951, 0), (2.6, 0)] if name == "T7" else None)
            res[name + "n"] = dict(vn_at_stop=at(w, "vn", ta), vn_1s_after=at(w, "vn", tb))
            if not abs(res[name + "n"]["vn_1s_after"]) < 50: fails.append(f"{name}n {res[name + 'n']}")
        w = run("T4n", 2.5, [(0, OFF), (0.01, OFF), (0.0101, ON), (2.5, ON)], [(0, 0), (2.5, 0)], fw_stops=False)
        res["T4n"] = dict(vn_min=float(w["vn"].min()), vcap_max=float(w["vc"].max()))
        if not res["T4n"]["vn_min"] >= -340: fails.append(f"T4n {res['T4n']}")
        w = run("T8", 1.2, [(0, OFF), (0.01, OFF), (0.0101, ON), (1.01, ON), (1.0101, OFF)], [(0, 0), (1.2, 0)], scr_short=True)
        m = (w["t"] > 0.1) & (w["t"] < 1.0)
        res["T8"] = dict(i_animal_mean_mA=float(np.mean(np.abs(w["isec"][m]))) * 1e3, vcap_0p31=at(w, "vc", 0.31), vn_0p31=at(w, "vn", 0.31))
        if not (res["T8"]["i_animal_mean_mA"] < 1 and res["T8"]["vcap_0p31"] < 150): fails.append(f"T8 {res['T8']}")

    for k, v in res.items():
        print(k, {a: (round(b, 3) if isinstance(b, float) else b) for a, b in v.items()})
    json.dump(dict(variant=VARIANT, results=res, fails=fails), open(os.path.join(OUT, "system.json" if VARIANT == "XFMR" else f"system_{VARIANT}.json"), "w"), indent=1, default=float)
    print("PASS system sim" if not fails else "FAIL system sim: " + " | ".join(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
