#!/usr/bin/env python3
"""Output transformer with a saturating core (A XFMR, F SPLIT): what core size does, at every load. Data, not a check.

Why (2026-12-08, BLOCKS.md B9 magnetics): output_compare.py's transformers are linear, so their open-circuit kV
figures are artefacts, and the magnetics table proposed sizing the core to saturate between "normal animal" and "open
air" as a built-in voltage limit. This tests that claim instead of asserting it.

Model (INF; behavioural, no hysteresis or core loss):
  store C at V0 -> SCR (switch + diode) -> series L (7.5 uH A, 30 uH F) -> 0.05 ohm -> leakage 1 uH ->
  magnetising branch || ideal 1:n transformer (E/F sources) -> 100 ohm winding -> 15 pF -> load.
  Magnetising current from the flux linkage lam = integral of the primary voltage:
      i_m = lam / Lm * (1 + (|lam| / lam_sat)^8)       Lm 2 mH (as output_compare.py)
  lam_sat = (N_pri x Ae) x B_sat with B_sat 0.3 T (ferrite, hot, from remanence: INF). N x Ae swept in turn.cm^2;
  "linear" = no saturation (output_compare.py's case).
Loads: 50, 400, 3200 ohm; open (100 Mohm || 15 pF); hair gap 2 kV (output_compare.GAP).
Reported: energy into the animal, peak output voltage, peak SCR current and its di/dt (50 ns window).
Usage: python3 sim/xfmr_sat.py [--only A|F]   -> table, sim/out/xfmr_sat.json
"""
import json, os, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import output_compare as oc

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
KIND = {"A": dict(c=6.8e-6, v0=312.0, n=40, lser=7.5e-6, note="XFMR: 6.8 uF film at 312 V, 1:40"),
        "A45": dict(c=17.5e-6, v0=312.0, n=40, lser=12e-6, note="XFMR sized to 0.45 J into 500 ohm (energy-decision.md, 2026-12-08): 17.5 uF, 12 uH"),
        "F": dict(c=3.3e-6 / 2, v0=624.0, n=20, lser=30e-6, note="SPLIT: 2 x 3.3 uF in series across 624 V, 1:20")}
NAE = [17, 50, 100, 170, None]
if "--nae" in sys.argv: NAE = [None if x == "lin" else float(x) for x in sys.argv[sys.argv.index("--nae") + 1].split(",")]     # turn.cm^2; None = linear
LOADS = {"50": "RL out 0 50", "500": "RL out 0 500", "400": "RL out 0 400", "3200": "RL out 0 3200",
         "open": "RL out 0 100Meg\nCL out 0 15p", "gap 2 kV": oc.GAP.format(vbd=2000)}
RL = {"50": 50, "500": 500, "400": 400, "3200": 3200}


def net(k, nae, load, dat):
    p = KIND[k]
    lam = 1e9 if nae is None else nae * 1e-4 * 0.3
    return f"""* xfmr_sat {k} {nae} {load}
CS cp 0 {p['c']} IC={p['v0']}
S1 cp a trig 0 SWM
.model SWM SW(Vt=0.5 Vh=0 Ron=0.01 Roff=1e9)
VT trig 0 PWL(0 0 1u 0 1.01u 1)
DS a b DSW
.model DSW D(Is=1e-12 Rs=0.01 N=1.5)
VISW b b2 0
LSER b2 c {p['lser']}
RPRI c d 0.05
LLK d m 1u
* magnetising branch from flux linkage
GPHI 0 lam m 0 1
CPHI lam 0 1
RPHI lam 0 1e9
BMAG m 0 I = v(lam) / 2m * (1 + pow(abs(v(lam)) / {lam}, 8))
* ideal 1:n
VPS m mp 0
EPRI mp 0 sx 0 {1.0 / p['n']}
FSEC 0 sx VPS {1.0 / p['n']}
RSEC sx out 100
CW out 0 15p
{LOADS[load]}
.options method=gear reltol=1e-3 abstol=1e-9 vntol=1e-5 itl4=500
.tran 5n 300u 0 5n UIC
.control
run
wrdata {dat} v(out) i(VISW) {'v(g2)' if 'VGAP' in LOADS[load] else 'v(out)'}
.endc
.end
"""


def run(k, nae, load):
    dat = tempfile.mktemp(suffix=".txt")
    path = tempfile.mktemp(suffix=".cir")
    open(path, "w").write(net(k, nae, load, dat))
    r = subprocess.run(["ngspice", "-b", path], capture_output=True, text=True, timeout=900)
    os.unlink(path)
    if not os.path.exists(dat) or "aborted" in r.stdout:
        return None
    d = np.loadtxt(dat); os.unlink(dat)
    t, vout, isw, vl = d[:, 0], d[:, 1], d[:, 3], d[:, 5]
    rl = RL.get(load, 400)
    e = float(np.trapezoid(vl ** 2 / rl, t)) if (load in RL or "gap" in load) else 0.0
    m = 10
    didt = float(np.max(np.abs(isw[m:] - isw[:-m]) / (t[m:] - t[:-m]))) / 1e6
    return dict(e_J=round(e, 3), vpk_kV=round(float(np.max(np.abs(vout))) / 1e3, 2), isw_pk_A=round(float(np.max(np.abs(isw))), 1),
                didt_A_us=round(didt, 1))


def main():
    kinds = [sys.argv[sys.argv.index("--only") + 1]] if "--only" in sys.argv else ["A", "F"]
    res = {}
    for k in kinds:
        for nae in NAE:
            for load in LOADS:
                r = run(k, nae, load)
                key = f"{k} {nae or 'linear'} {load}"
                res[key] = r
                print(f"{k} N.Ae {str(nae or 'linear'):>6}  {load:>8}: {r}", flush=True)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "xfmr_sat.json")
    old = json.load(open(path)) if os.path.exists(path) else {}
    old.update(res)
    json.dump(old, open(path, "w"), indent=1)


if __name__ == "__main__":
    main()
