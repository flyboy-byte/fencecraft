#!/usr/bin/env python3
"""Output stage options side by side (owner asked, 2026-12-08, #116 f): output transformer vs Marx vs Cockcroft-Walton.

Every option stores ~0.33 J from the 312 V charger (#116 e) and fires into the same loads: 400 ohm (cow, Halter's
patent estimate), 50 and 2000 ohm (their range), and open (10 Mohm || 15 pF: the collar fires into air).
No pass marks: a comparison, not a check. Parasitics guessed (marked); switches ideal with a diode drop.

  XFMR  6.8 uF at 312 V -> 7.5 uH series -> 1:40 linear transformer -> load; SCR in the primary return (the current
        design, same model as sim/output_stage.py: Lm 2 mH, leakage 1 uH, 100 ohm secondary, 15 pF).
  MARX  N stages of C_M at 312 V, charged in parallel through R_C; N switches close together and the caps go in series:
        N x 312 V into the load. Stray 100 nH per stage, 1 uH to the load (guesses).
  CW    half-wave Cockcroft-Walton, N stages driven by +-312 V AC (the charger would have to make AC: it doesn't now);
        charged up in the sim, then the source stops and a switch at the top connects the load. That switch blocks
        the full output voltage before firing.
Usage: python3 sim/output_compare.py   -> table, sim/out/output_compare.json
"""
import json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
V0, E = 312.0, 0.33
if "--estore" in sys.argv:   # stored energy per option, J (2026-12-08: sizing A to a delivered target)
    E = float(sys.argv[sys.argv.index("--estore") + 1])
RPRI_A = float(sys.argv[sys.argv.index("--rpri") + 1]) if "--rpri" in sys.argv else 0.05   # A's primary winding R
RSEC_A = float(sys.argv[sys.argv.index("--rsec") + 1]) if "--rsec" in sys.argv else 100.0   # A's secondary winding R
LSER_A = float(sys.argv[sys.argv.index("--lser") + 1]) if "--lser" in sys.argv else 7.5e-6   # A's series L (sets SCR di/dt = V0/L)
LOADS = {"500": "RL out 0 500", "400": "RL out 0 400", "50": "RL out 0 50", "2k": "RL out 0 2k", "open": "RL out 0 10Meg\nCL out 0 15p",
         "hair": "RL out 0 100Meg\nCL out 0 50p"}   # hair: electrodes on hair, no breakdown modelled (unmeasured)
RLV = {"500": 500, "400": 400, "50": 50, "2k": 2000, "open": 1e7, "hair": 1e8}
# Hair gap then a 400 ohm cow (2026-12-08, stint 2): the gap conducts once |V| > VBD and stays on while > 50 mA flows
# (an arc), 1 ohm when on, 50 pF across it. VBD is the unmeasured number: run at 1, 2 and 4 kV.
GAP = """CHG out 0 50p
VGAP out g1 0
SG g1 g2 glm 0 SWG
.model SWG SW(Vt=0.5 Vh=0.1 Ron=1 Roff=1e10)
RSKIN g2 0 400
BLAT 0 glm I = 1e-3 * ((abs(v(out)) > {vbd}) - (abs(i(VGAP)) < 0.05) * (abs(v(out)) < {vbd}))
CM glm 0 10p
DM1 glm gmh DLAT
VMH gmh 0 1
DM0 0 glm DLAT
.model DLAT D(Is=1e-12 N=0.5)"""
for _v in (1000, 2000, 4000):
    LOADS[f"gap{_v//1000}k"] = GAP.format(vbd=_v)
    RLV[f"gap{_v//1000}k"] = 400
SW = """.model SWM SW(Vt=2.5 Vh=0 Ron=0.05 Roff=1e10)
.model DSW D(Is=1e-9 Rs=0.01 N=1.5 BV=5k)
VTRIG trig 0 PWL(0 0 {tf} 0 {tf2} 5)"""

COMMON = """.options method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 itl4=300 chgtol=1e-14
.tran {step} {tstop} 0 {step} UIC
.control
run
let pl = {pl}
meas tran eload integ pl from={tf} to={tstop}
let qa = abs({qexpr})
meas tran qload integ qa from={tf} to={tstop}
meas tran vpk max v(out) from={tf} to={tstop}
meas tran vmin min v(out) from={tf} to={tstop}
meas tran vend find v(out) at={tend}
meas tran isw max {isw} from={tf} to={tstop}
{extra}
.endc
.end
"""


def xfmr(load):
    c = 2 * E / V0 ** 2
    n, lp = 40, 2e-3
    net = f"""* xfmr
CS cp 0 {c} IC={V0}
S1 cp a trig 0 SWM
DS a b DSW
LSER b c {LSER_A}
RPRI c d {RPRI_A}
LPRI d 0 {lp}
LSEC sx 0 {lp*n*n}
KT LPRI LSEC {(1 - 1e-6/lp)**0.5}
RSEC sx out {RSEC_A}
CW out 0 15p
{LOADS[load]}
{SW}
"""
    return net, "i(LSER)", 400e-6, "meas tran vcend find v(cp) at=399u\nlet lam = integ(v(d))\nmeas tran lampk max lam\nmeas tran tlam when lam=lampk*0.5\nmeas tran ipri max i(LSER)", dict(parts="1 custom transformer (1:40, ~30:1200 t), 1 SCR, 1 cap 6.8 uF 450 V")


def marx(load, n=10):
    cm = 2 * E / (n * V0 ** 2)
    lines = ["* marx"]
    for k in range(1, n + 1):
        b = "0" if k == 1 else f"b{k}"
        lines.append(f"C{k} t{k} {b} {cm} IC={V0}")
        if k > 1:
            lines.append(f"RCT{k} t{k-1} t{k} 100k")
            lines.append(f"RCB{k} b{k-1 if k > 2 else 0} {b} 100k" if k > 2 else f"RCB{k} 0 {b} 100k")
        nxt = f"b{k+1}" if k < n else "o1"
        lines.append(f"S{k} t{k} m{k} trig 0 SWM\nD{k} m{k} l{k} DSW\nLS{k} l{k} {nxt} 100n")
    lines.append("LOUT o1 out 1u\nVIS out2 0 0")
    net = "\n".join(lines) + "\n" + LOADS[load].replace("out 0", "out out2") + "\n" + SW + "\n"
    return net, "i(VIS)", 400e-6, f"meas tran vtop find v(t{n}) at=399u", dict(parts=f"{n} caps {cm*1e6:.2f} uF 400 V+, {n} switches (stages 2..{n} float up to {n*V0/1e3:.1f} kV), {2*(n-1)} charge resistors")


def cw(load, n=5, c=0.18e-6, f=50e3):
    tch = 2e-3                     # charge-up time (100 cycles), then the source stops at a zero crossing
    lines = ["* cockcroft-walton", f"BAC ac 0 V = {V0} * sin(6.283185*{f}*time) * (time < {tch})", "RAC ac a0 5", "CA0 a0 0 1n"]
    prev_o, prev_s = "a0", "0"
    for k in range(1, n + 1):
        lines += [f"CO{k} {prev_o} o{k} {c}", f"DA{k} {prev_s} o{k} DHV", f"DB{k} o{k} s{k} DHV", f"CS{k} {prev_s} s{k} {c}"]
        prev_o, prev_s = f"o{k}", f"s{k}"
    lines += [f"S1 s{n} m trig 0 SWM", "DS m l DSW", "LOUT l lo 1u", "RO lo out 1", ".model DHV D(Is=1e-9 Rs=0.5 Cjo=5p Tt=50n BV=2k)"]
    net = "\n".join(lines) + "\n" + LOADS[load] + "\n" + SW + "\n"
    return net, "i(LOUT)", tch + 400e-6, f"meas tran vtop find v(s{n}) at={tch*0.999}", dict(parts=f"{2*n} caps {c*1e6:.2f} uF rated {2*V0:.0f} V+ (film), {2*n} HV diodes, 1 switch blocking {2*n*V0/1e3:.1f} kV, an AC drive")


def direct(load, c=3.3e-6):
    """D (stint 1, 2026-12-08): no step-up. Store -> SCR -> electrodes. 3.3 uF x 312 V = 0.16 J stored, sized for
    ~0.14 J into 400 ohm like the transformer. Low-side SCR on the board; modelled high-side (same load current)."""
    net = f"""* direct
CS hv 0 {c} IC={V0}
DREV 0 hv DSW
S1 hv a trig 0 SWM
DS a b DSW
LOUT b out 1u
{LOADS[load]}
{SW}
"""
    return net, "i(LOUT)", 20e-3, "meas tran vcend find v(hv) at=19.9m", dict(parts=f"1 cap {c*1e6:.1f} uF 450 V, 1 SCR (both shared with the other routes): no output parts")


def hybrid(load, c=3.3e-6, ct=47e-9, n=20):
    """E (stint 2, 2026-12-08): kV trigger pulse breaks the hair, the 312 V store delivers the energy.
    Main: 3.3 uF store -> SCR -> HV diode (>= 5 kV, blocks the trigger pulse) -> electrode.
    Trigger: 47 nF at 312 V (2.3 mJ) -> small SCR -> 1:20 trigger coil (Lp 20 uH, k 0.95, guesses; catalog part not
    found 2026-12-08) -> HV diode -> the same electrode. Both SCRs fire on the same FIRE edge."""
    net = f"""* hybrid
CS hv 0 {c} IC={V0}
DREV 0 hv DSW
S1 hv a trig 0 SWM
DS a b DSW
LOUT b out 1u
CT tp 0 {ct} IC={V0}
ST tp tq trig 0 SWM
DST tq tr DSW
LTP tr 0 20u
LTS ts 0 {20e-6*n*n}
KTR LTP LTS 0.95
RTS ts ts2 200
CTS ts2 0 10p
DTO ts2 out DSW
{LOADS[load]}
{SW}
"""
    return net, "i(LOUT)", 20e-3, "meas tran vcend find v(hv) at=19.9m", dict(parts=f"store {c*1e6:.1f} uF, trigger cap {ct*1e9:.0f} nF, 2nd SCR, 1:{n} trigger coil (source open), 2 HV diodes >= 5 kV")


def split(load, n=20, lser=30e-6):
    """F (stint 3, 2026-12-08): +-312 V split rails (two flash chargers, sim/charger_split.py), 0.33 J stored in total,
    624 V across a 1:20 transformer. Series L scaled with the primary-referred load (n^2: x4 from 1:40, 7.5 -> 30 uH).
    The SCR sits between the rails: its gate drive floats (not modelled; ideal switch). Owner reversed 600 V (#116 c)."""
    c = 2 * E / (2 * V0) ** 2 * 2     # per side, two in series hold E at 2 x V0
    lp = 2e-3
    net = f"""* split
CP pos 0 {c} IC={V0}
CN 0 neg {c} IC={V0}
S1 pos a trig 0 SWM
DS a b DSW
LSER b c {lser}
RPRI c d 0.05
LPRI d neg {lp}
LSEC sx 0 {lp*n*n}
KT LPRI LSEC {(1 - 1e-6/lp)**0.5}
RSEC sx out {2.5*n}
CW out 0 15p
{LOADS[load]}
{SW}
"""
    return net, "i(LSER)", 400e-6, "meas tran vcend find v(pos,neg) at=399u", dict(parts=f"2 chargers, 2 caps {c*1e6:.1f} uF 450 V, 1 SCR with a floating trigger, 1 custom 1:{n} transformer")


def cwf(load, n=9, c=0.15e-6, f=50e3, vlo=-37.0, vhi=312.0):
    """C as designed (stint 4, 2026-12-08): half-wave CW ladder driven straight from the flyback secondary, which swings
    ~-37 V (N x VBAT, primary on) to ~+312 V (flyback): ~350 V per stage, 9 stages ~3.1 kV, 18 x 0.15 uF film,
    18 diodes. The flyback drive is modelled as that swing (a sine between vlo and vhi), not cycle by cycle.
    Output switch: the stack's top sits at DC kV, so the load needs a switch blocking the full output (a string of
    ~10 opto-triggered SCRs); modelled as one ideal switch."""
    tch = 6e-3
    mid, amp = (vhi + vlo) / 2, (vhi - vlo) / 2
    lines = ["* cw from flyback", f"BAC ac 0 V = ({mid} + {amp} * sin(6.283185*{f}*time)) * (time < {tch})", "RAC ac a0 5", "CA0 a0 0 1n"]
    prev_o, prev_s = "a0", "0"
    for k in range(1, n + 1):
        lines += [f"CO{k} {prev_o} o{k} {c}", f"DA{k} {prev_s} o{k} DHV", f"DB{k} o{k} s{k} DHV", f"CS{k} {prev_s} s{k} {c}"]
        prev_o, prev_s = f"o{k}", f"s{k}"
    lines += [f"S1 s{n} m trig 0 SWM", "DS m l DSW", "LOUT l lo 1u", "RO lo out 1", ".model DHV D(Is=1e-9 Rs=0.5 Cjo=5p Tt=50n BV=2k)"]
    net = "\n".join(lines) + "\n" + LOADS[load] + "\n" + SW + "\n"
    return net, "i(LOUT)", tch + 400e-6, f"meas tran vtop find v(s{n}) at={tch*0.999}", dict(parts=f"{2*n} film caps {c*1e6:.2f} uF 630 V, {2*n} US1M, output switch string ~10 SCR + 10 opto (blocks {n*(vhi-vlo)/1e3:.1f} kV)")


def run(kind, load):
    net, isw, tstop, extra, info = {"XFMR": xfmr, "MARX": marx, "CW": cw, "DIRECT": direct, "HYBRID": hybrid, "SPLIT": split, "CWF": cwf}[kind](load)
    tf = {"CW": 2.0e-3 + 1e-6, "CWF": 6.0e-3 + 1e-6}.get(kind, 1e-6)
    rl = RLV[load]
    step = {"CW": "20n", "CWF": "20n", "DIRECT": "200n", "HYBRID": "20n"}.get(kind, "5n")
    pl = "v(g2)*v(g2)/400" if "VGAP" in LOADS[load] else f"v(out)*v(out)/{rl}"   # gap loads: energy in the skin resistor only
    # charge through the load (2026-12-08): |i| integrated, both polarities counted; for us pulses nerve excitation
    # tracks charge (strength-duration), so it is reported beside energy. Not a validated efficacy measure.
    qexpr = "v(g2)/400" if "VGAP" in LOADS[load] else f"v(out)/{rl}"
    net = net.format(tf=tf, tf2=tf + 1e-8) + COMMON.format(step=step, tstop=tstop, tf=tf, rl=rl, tend=tstop * 0.999, isw=isw, extra=extra, pl=pl, qexpr=qexpr)
    with tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False) as fh:
        fh.write(net); path = fh.name
    res = subprocess.run(["ngspice", "-b", path], capture_output=True, text=True, timeout=900)
    os.unlink(path)
    m = {}
    for key in ("eload", "qload", "vpk", "vmin", "vend", "isw", "vcend", "vtop", "lampk", "ipri"):
        mm = re.search(rf"^{key}\s*=\s*([-+0-9.eE]+)", res.stdout, re.M)
        if mm: m[key] = float(mm.group(1))
    if "eload" not in m or "aborted" in res.stdout:
        sys.exit(f"FAIL {kind} {load}: no result\n{res.stdout[-1500:]}{res.stderr[-600:]}")
    m.update(kind=kind, load=load, **info)
    return m


def main():
    os.makedirs(OUT, exist_ok=True)
    kinds = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else ["XFMR", "MARX", "CW", "DIRECT"]
    loads = sys.argv[sys.argv.index("--loads") + 1].split(",") if "--loads" in sys.argv else ["400", "50", "2k", "open", "hair", "gap1k", "gap2k", "gap4k"]
    rows = [run(k, l) for k in kinds for l in loads]
    print(f"{'option':>5} {'load':>5} {'E load J':>8} {'Vpk kV':>7} {'I switch A':>10} {'left after':>11}")
    for r in rows:
        vp = max(abs(r["vpk"]), abs(r["vmin"]))
        left = r.get("vcend", r.get("vtop", r.get("vend", float("nan"))))
        print(f"{r['kind']:>5} {r['load']:>5} {r['eload']:8.3f} {r.get('qload', float('nan'))*1e6:8.1f} uC {vp/1e3:7.2f} {abs(r['isw']):10.1f} {left:9.0f} V  vend {r.get('vend', float('nan')):8.0f}")
    for r in rows:
        if 'lampk' in r: print(f"{r['kind']} {r['load']}: primary volt-seconds peak {r['lampk']*1e6:.0f} uVs, primary I pk {r['ipri']:.0f} A")
    for k in kinds:
        print(f"{k}: {next(r['parts'] for r in rows if r['kind'] == k)}")
    json.dump(rows, open(os.path.join(OUT, f"output_compare_{'_'.join(kinds)}_{E:g}J.json"), "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
