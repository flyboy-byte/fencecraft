#!/usr/bin/env python3
"""SUPERSEDED 2026-12-08 (owner chose ~300 V single rail, #116); kept as history, not a check.
600 V from two 300 V-class flash transformers: split +/-300 V rails on one switch (#116 open item: multiplier route).

Two TDK ATB322524 primaries in parallel on one NMOS (same ARM drive, current cut and RCD clamp as sim/charger.py).
Secondary 1 charges C_POS to +300 V; secondary 2 is wound the other way and charges C_NEG to -300 V. The output
transformer later sits across +300 / -300 = 600 V. Each transformer and cap stays inside its ~300 V flash rating.

Worst case run: primaries at -20 % / +20 % inductance (DOC tolerance), so the halves charge at different rates.
Each cycle-level run holds both caps at one voltage; the charge from 0 V is then integrated per side (each side's
transfer depends on its own primary and its own cap voltage). Firmware stops when either side reaches 300 V
(per-side OV cut above that): the result reports both side voltages then and the stored energy.

Usage: python3 sim/charger_split.py
"""
import json, math, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
L0 = 5.8e-6       # ATB322524 at working current (DOC DC-bias curve); tolerance +-20 % (DOC)
N = 10.2
LLK = 0.4e-6
C_SIDE = 12e-6    # per side: 2 x 1/2 x 12 uF x 300^2 = 1.08 J (series 6 uF at 600 V)
V_SIDE = 300.0
R_SENSE = 0.43    # two primaries: ~1.4 A total cut
VBATS = (3.5, 3.7, 4.2)

NET = """* split rail flyback
VB bat 0 DC {vb}
RB bat vin 0.12
CIN vin 0 100u IC={vb}
VARM arm 0 PULSE(0 3.3 0 20n 20n {ton:.3e} {per:.4e})
CAC arm acin 1n
RAC acin 0 2.2k
DRS 0 acin DSK
.model DSK D(Is=1e-6 Rs=1 Cjo=10p N=1.05)
BBUF bo 0 V = v(vin) * (0.5 + 0.5*tanh((v(acin)-1.4)*25))
RG bo gate 2.2
M1 drain gate src src NM
.model NM VDMOS(Vto=1.3 Kp=20 Rd=0.03 Rs=0.004 Cgdmax=250p Cgdmin=25p Cgs=600p Cjo=200p Is=1e-12 BV=60 Rb=0.01)
RS src 0 {rs}
RBQ src qb 22
Q1 acin qb 0 QN
.model QN NPN(Is=6.7e-15 Bf=200 Vaf=74 Cjc=3.6p Cje=4.5p Tf=300p Tr=200n Rb=10)
* transformer 1 -> + rail
LP1 vin p1 {l1}
RP1 p1 drain 0.5
LS1 0 s1x {ls1}
RS1 s1x s1 60
CS1 s1 0 8p
K1 LP1 LS1 {k1}
D1 s1 o1 DHVM
VO1 o1 pos1 DC 0
RO1 pos1 pos 1
CPOS pos 0 {cs} IC={v0}
RDP pos 0 4Meg
* transformer 2 -> - rail (secondary reversed, diode reversed)
LP2 vin p2 {l2}
RP2 p2 drain 0.5
LS2 s2x 0 {ls2}
RS2 s2x s2 60
CS2 s2 0 8p
K2 LP2 LS2 {k2}
D2 o2 s2 DHVM
VO2 neg1 o2 DC 0
RO2 neg neg1 1
CNEG 0 neg {cs} IC={v0}
RDN neg 0 4Meg
DCL drain clp DF
CCL clp vin 22n
RCL clp vin 2.2k
.model DF D(Is=1e-9 Rs=0.05 Cjo=30p Tt=5n BV=100)
.model DHVM D(Is=1e-9 Rs=0.5 Cjo=8p Tt=35n BV=800)
.options method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 itl4=200 chgtol=1e-14
.tran 2n {tstop:.4e} 0 2n UIC
.meas tran i1pk MAX i(LP1) FROM={tm0:.4e} TO={tstop:.4e}
.meas tran i2pk MAX i(LP2) FROM={tm0:.4e} TO={tstop:.4e}
.meas tran vdspk MAX v(drain) FROM={tm0:.4e} TO={tstop:.4e}
.meas tran ibat AVG i(VB) FROM={tm0:.4e} TO={tstop:.4e}
.meas tran io1 AVG i(VO1) FROM={tm0:.4e} TO={tm1:.4e}
.meas tran io2 AVG i(VO2) FROM={tm0:.4e} TO={tm1:.4e}
.end
"""


def sched(v, vb, l_small, ilim_each=0.85):
    """Boundary-mode schedule from the slower-resetting side: the one with more current (lower L)."""
    ton = l_small * ilim_each / vb
    toff = l_small * N * N * (ilim_each / N) / max(v + 0.8, 3.0)
    width = 1.25 * ton + 0.1e-6
    return max(width + 0.3e-6, 1.3 * (ton + toff)), width


def run(vb, v, l1, l2):
    per, ton = sched(v, vb, min(l1, l2))
    tstop = 40 * per
    tm0 = 0.25 * tstop
    k1 = math.sqrt(1 - LLK / l1); k2 = math.sqrt(1 - LLK / l2)
    net = NET.format(vb=vb, ton=ton, per=per, rs=R_SENSE, l1=l1, l2=l2, ls1=l1 * N * N, ls2=l2 * N * N, k1=k1, k2=k2,
                     cs=C_SIDE, v0=v, tstop=tstop, tm0=tm0, tm1=0.999 * tstop).replace("IC={v0}", "IC=%g" % v)
    net = net.replace("CNEG 0 neg %g IC=%g" % (C_SIDE, v), "CNEG 0 neg %g IC=%g" % (C_SIDE, v))
    with tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False) as f:
        f.write(net); path = f.name
    res = subprocess.run(["ngspice", "-b", path], capture_output=True, text=True, timeout=600)
    if "i1pk" not in res.stdout or "aborted" in res.stdout:   # one retry with looser tolerances; noted in the output
        alt = open(path).read().replace("reltol=1e-3", "reltol=3e-3").replace(".tran 2n", ".tran 1n")
        open(path, "w").write(alt)
        res = subprocess.run(["ngspice", "-b", path], capture_output=True, text=True, timeout=600)
        print(f"  (retried vb={vb} v={v} with reltol 3e-3)")
    os.unlink(path)
    m = {}
    for key in ("i1pk", "i2pk", "vdspk", "ibat", "io1", "io2"):
        mm = re.search(rf"^{key}\s*=\s*([-+0-9.eE]+)", res.stdout, re.M)
        if not mm:
            sys.exit(f"FAIL: run vb={vb} v={v} did not finish ({key})\n{res.stdout[-1500:]}{res.stderr[-600:]}")
        m[key] = float(mm.group(1))
    m.update(vb=vb, v=v, f=1 / per, p1=m["io1"] * v, p2=m["io2"] * v, p_in=-m["ibat"] * vb)
    return m


def integrate(pts, c):
    """time for one side from 0 to each voltage, given (V, P) points."""
    pts = sorted(pts)
    def p_at(v):
        for (a, pa), (b, pb) in zip(pts, pts[1:]):
            if a <= v <= b: return pa + (pb - pa) * (v - a) / (b - a)
        return pts[0][1] if v < pts[0][0] else pts[-1][1]
    t, v, dv, tl = 0.0, 0.5, 0.5, []
    while v < V_SIDE:
        p = p_at(v)
        if p <= 0: return None
        t += c * v * dv / p; v += dv; tl.append((t, v))
    return tl


def main():
    os.makedirs(OUT, exist_ok=True)
    grid = [5, 20, 60, 120, 200, 260, 300]
    cases = {"matched": (L0, L0, C_SIDE, C_SIDE), "worst": (0.8 * L0, 1.2 * L0, 0.8 * C_SIDE, 1.2 * C_SIDE)}
    report, fails = {}, []
    print(f"{'case':>8} {'VBAT':>5} {'V':>5} {'f kHz':>6} {'I1pk':>5} {'I2pk':>5} {'Vds':>5} {'P+ W':>6} {'P- W':>6} {'Pin W':>6}")
    for name, (l1, l2, c1, c2) in cases.items():
        for vb in VBATS:
            rows = [run(vb, v, l1, l2) for v in grid]
            for r in rows:
                print(f"{name:>8} {vb:5.1f} {r['v']:5.0f} {r['f']/1e3:6.1f} {r['i1pk']:5.2f} {r['i2pk']:5.2f} {r['vdspk']:5.1f} {r['p1']:6.3f} {r['p2']:6.3f} {r['p_in']:6.3f}")
                if max(r['i1pk'], r['i2pk']) > 1.2: fails.append(f"{name} {vb} V {r['v']} V: I {max(r['i1pk'], r['i2pk']):.2f} A")
                if r['vdspk'] > 48: fails.append(f"{name} {vb} V {r['v']} V: Vds {r['vdspk']:.1f}")
            t1 = integrate([(r['v'], r['p1']) for r in rows], c1)
            t2 = integrate([(r['v'], r['p2']) for r in rows], c2)
            if not t1 or not t2:
                fails.append(f"{name} {vb}: a side gets no power"); continue
            tstop = min(t1[-1][0], t2[-1][0])          # firmware stops when either side reaches 300 V
            slow = t2 if t1[-1][0] <= t2[-1][0] else t1
            c_slow = c2 if slow is t2 else c1; c_fast = c1 if slow is t2 else c2
            v_slow = max(v for t, v in slow if t <= tstop)
            e = 0.5 * c_fast * V_SIDE ** 2 + 0.5 * c_slow * v_slow ** 2
            report[f"{name} {vb}"] = dict(t=tstop, v_slow=v_slow, e=e)
    print("\nstop when either side reaches 300 V:")
    for k, r in report.items():
        print(f"  {k}: {r['t']:.2f} s, other side {r['v_slow']:.0f} V, total {300 + r['v_slow']:.0f} V, stored {r['e']:.3f} J")
    w = report.get("worst 3.5")
    if w and w["t"] > 2.5: fails.append(f"worst case at 3.5 V takes {w['t']:.2f} s")
    json.dump(dict(report=report, fails=fails), open(os.path.join(OUT, "charger_split.json"), "w"), indent=1)
    print("PASS split charger sim" if not fails else "FAIL split charger sim: " + "; ".join(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
