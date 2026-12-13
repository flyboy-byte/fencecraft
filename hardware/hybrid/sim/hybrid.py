#!/usr/bin/env python3
"""Hybrid pulse stage, 1 J class: delivery into skin loads and hair gaps, and the shorted-switch DC fault.

Research project `hardware/hybrid/` (decision #143). Self-contained: models copied from the v1 room's
sim/output_compare.py (2026-12-08) and changed here; nothing imports from hardware/stimulus.

Circuit (gen/netlist.py):
  store CS (12.2 uF electrolytic, ESR guessed) -> L1 6.8 uH -> one CL04-12 12 kV diode -> electrode 1 (OUT)
  electrode 2 (E2) -> QA (upper SCR) -> QB (lower SCR) -> shunt -> GND   [two SCRs in series: one shorted still blocks]
  trigger: CT 150 nF held at ~170 V (TVS clamp from the store) -> QT -> MODE 90-150-0 coil
           (Lp 3.81 uH, Ls 2.64 mH, Rp 0.12, Rs 17.75 ohm: RP Electronics listing; coupling 0.95 guessed) -> CL04-12 -> OUT
CL04-12 (YFW datasheet Rev 2024M1): VRRM 12 kV, IFSM 60 A, VFM <= 12 V at 450 mA. Its curve above 450 mA isn't
published: N=20 (about 20 junctions) and Rs fitted to 12 V at 450 mA (--rs 3.8, the pessimistic case: 49 V at 6 A);
--rs 1 is the optimistic one. Was a lumped 10 x US1M string (2026-12-12 morning).
Switches ideal (SW model), diodes one lumped model per string. All three SCRs fire on the same edge.

Usage: python3 sim/hybrid.py [--esr 5] [--c 12.2e-6] [--v 312]   -> table, sim/out/hybrid.json
"""
import json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
arg = lambda k, d: float(sys.argv[sys.argv.index(k) + 1]) if k in sys.argv else d
C_STORE, ESR, V0 = arg("--c", 12.2e-6), arg("--esr", 5.0), arg("--v", 312.0)
CT, VT = 150e-9, 170.0          # trigger cap and its clamp voltage (SMBJ150A class, INF)
LP, LS, K = 3.81e-6, 2.64e-3, 0.95
RS_HV = arg("--rs", 3.8)        # CL04-12 series resistance, ohm (fitted, see above)

MODELS = f""".model SWM SW(Vt=2.5 Vh=0 Ron=0.05 Roff=1e9)
.model DSW D(Is=1e-9 Rs=0.01 N=1.5 BV=10k)
.model DSTR D(Is=1e-9 Rs={RS_HV} N=20 BV=16.5k)
.model DLAT D(Is=1e-12 N=0.5)"""

# Skin loads sit between OUT and E2 (the real topology: the switches are in the return).
LOADS = {"400": "RL out e2 400", "50": "RL out e2 50", "2k": "RL out e2 2k", "open": "RL out e2 10Meg\nCL out e2 15p"}
GAP = """CHG out e2 50p
VGAP out g1 0
SG g1 g2 glm 0 SWG
.model SWG SW(Vt=0.5 Vh=0.1 Ron=1 Roff=1e10)
RSKIN g2 e2 400
BLAT 0 glm I = 1e-3 * ((abs(v(out,e2)) > {vbd}) - (abs(i(VGAP)) < 0.05) * (abs(v(out,e2)) < {vbd}))
CM glm 0 10p
DM1 glm gmh DLAT
VMH gmh 0 1
DM0 0 glm DLAT"""
for _v in (1000, 2000, 4000):
    LOADS[f"gap{_v // 1000}k"] = GAP.format(vbd=_v)


def netlist(load, fault=None, tstop=60e-3):
    """fault: None, 'upper_short' (QA a wire, QB normal), 'lower_short', or 'dc' (no FIRE, charger on, QB shorted)."""
    dc = fault in ("dc", "dc_single")
    qa = "RQA e2 m 0.05" if fault in ("upper_short", "dc_single") else "SQA e2 m trig 0 SWM"
    qb = "RQB m ret 0.05" if fault in ("lower_short", "dc", "dc_single") else "SQB m ret trig 0 SWM"
    vtrig = "VTRIG trig 0 0" if dc else "VTRIG trig 0 PWL(0 0 1u 0 1.01u 5)"
    store_ic = 0 if dc else V0
    charger = ("* averaged flyback: ~0.25 W constant power, current-limited, as the v1 room's system.py (INF)\n"
               "BCHG 0 hv I = min(0.25 / max(v(hv), 1), 0.05) * (v(hv) < 333)") if dc else ""
    return f"""* hybrid 1 J class
CS hv0 0 {C_STORE} IC={store_ic}
RESR hv0 hv {max(ESR, 1e-3)}
{charger}
DREV 0 hv DSW
L1 hv hvl 6.8u
DMAIN hvl out DSTR
CT tp 0 {CT} IC={VT}
SQT tp tq trig 0 SWM
LTP tq tr {LP}
RTP tr 0 0.12
LTS ts 0 {LS}
KTR LTP LTS {K}
RTS ts ts2 17.75
CTS ts2 0 10p
DTRG ts2 out DSTR
{LOADS[load]}
{qa}
{qb}
RSH ret 0 0.1
RVS hv 0 11Meg
{vtrig}
{MODELS}
.options method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 itl4=300 chgtol=1e-14
.tran 50n {tstop} 0 2u UIC
.control
run
let pl = {"v(g2,e2)*v(g2,e2)/400" if load.startswith("gap") else f"v(out,e2)*v(out,e2)/{ {'400': 400, '50': 50, '2k': 2000, 'open': 1e7}[load] }"}
meas tran eload integ pl from=0 to={tstop}
let vd = v(out) - v(e2)
meas tran vpk max vd from=0 to={tstop}
let ish = v(ret) / 0.1
meas tran iload max ish from=0 to={tstop}
meas tran iavg avg ish from={tstop * 0.5} to={tstop}
meas tran vcend find v(hv) at={tstop * 0.999}
.endc
.end
"""


def run(load, fault=None, tstop=60e-3):
    with tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False) as fh:
        fh.write(netlist(load, fault, tstop)); path = fh.name
    res = subprocess.run(["ngspice", "-b", path], capture_output=True, text=True, timeout=900)
    os.unlink(path)
    m = {}
    for key in ("eload", "vpk", "iload", "iavg", "vcend"):
        mm = re.search(rf"^{key}\s*=\s*([-+0-9.eE]+)", res.stdout, re.M)
        if mm: m[key] = float(mm.group(1))
    if "eload" not in m:
        sys.exit(f"FAIL {load} {fault}: no result\n{res.stdout[-1500:]}{res.stderr[-600:]}")
    return dict(load=load, fault=fault or "none", **m)


def main():
    os.makedirs(OUT, exist_ok=True)
    stored = 0.5 * C_STORE * V0 ** 2
    print(f"store {C_STORE * 1e6:.1f} uF at {V0:.0f} V = {stored:.3f} J stored, ESR {ESR} ohm")
    rows = [run(l) for l in ("400", "50", "2k", "open", "gap1k", "gap2k", "gap4k")]
    rows += [run("400", "upper_short"), run("400", "lower_short")]
    rows += [run("400", "dc", tstop=1.0), run("400", "dc_single", tstop=1.0)]
    for r in rows:
        if r["fault"].startswith("dc"):
            what = "one SCR of the pair shorted" if r["fault"] == "dc" else "single-SCR return (as v1's hybrid variant) shorted"
            print(f"DC fault ({what}, charger on 1 s, no FIRE): load current avg {abs(r['iavg']) * 1e3:.3f} mA, "
                  f"store reaches {r['vcend']:.0f} V")
        else:
            print(f"{r['load']:>6} {r['fault']:>12}: {r['eload']:.3f} J ({r['eload'] / stored * 100:.0f} %), "
                  f"peak {abs(r['vpk']) / 1e3:.2f} kV, switch peak {abs(r['iload']):.1f} A, store left {r['vcend']:.0f} V")
    json.dump(dict(c=C_STORE, esr=ESR, v0=V0, stored=stored, rows=rows), open(os.path.join(OUT, "hybrid.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
