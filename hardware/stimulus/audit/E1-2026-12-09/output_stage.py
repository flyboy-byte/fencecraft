#!/usr/bin/env python3
"""Output stage sweep: 600 V (C+ and C- in series) -> series L -> output transformer primary -> SCR; secondary -> load.

Question: what turns ratio and series inductance give a usable pulse, and what does that ask of the core and the SCR?
Linear transformer model (no saturation): magnetising L_M, leakage L_LK, winding resistances guessed. Core size follows
from the primary volt-seconds of the first half-cycle: N1 * Ae >= Vt / dB (ferrite, dB 0.3 T unipolar, INF).

Loads: 400 ohm (Halter's "typical value ... for cows", patent text, DOC of their estimate), 50 and 2000 ohm (their
range), 500 ohm (IEC 60335-2-76 test load), open circuit (only the winding capacitance).
Reports per case: delivered energy, peak secondary V, pulse width at half the peak, peak primary current and di/dt,
primary volt-seconds and the N1*Ae it needs. No pass marks: this is a sizing sweep, not a check.
Usage: python3 sim/output_stage.py [--e 0.33]   (stored energy per pulse, J; default 1.0)
"""
import itertools, json, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
V_SIDE = float(sys.argv[sys.argv.index('--v') + 1]) / 2 if '--v' in sys.argv else 316.0   # --v: total stack volts
E_PULSE = float(sys.argv[sys.argv.index('--e') + 1]) if '--e' in sys.argv else 1.0   # J stored per pulse
C_SIDE = 2 * 2 * E_PULSE / (2 * V_SIDE) ** 2   # two rail caps in series hold E_PULSE at 2 x V_SIDE
LP = 2e-3                # magnetising inductance seen at the primary (guess; a gapped-free ferrite with ~60 turns)
LLK = 1e-6               # leakage, primary side (guess)
CW = 15e-12              # secondary winding self-capacitance (guess)
RSEC_PER_N = 2.5      # secondary DCR grows with turns: ~50 ohm at 1:20 (guess)
DB = 0.3                 # T, usable flux swing for a unipolar pulse in power ferrite (INF)

NET = """* output stage
CP pos 0 {c} IC={v}
CN 0 neg {c} IC={v}
* SCR as a switch closing at t=1us (latches while current flows; modelled as a diode + switch)
VTRIG trig 0 PWL(0 0 1u 0 1.01u 5)
S1 pos a trig 0 SWM
.model SWM SW(Vt=2.5 Vh=0 Ron=0.05 Roff=1e9)
DS a b DSCR
.model DSCR D(Is=1e-9 Rs=0.01 N=1.5)
LSER b c {lser}
RPRI c d 0.05
LPRI d neg {lp}
LSEC sx 0 {ls}
RSEC sx s {rsec}
KT LPRI LSEC {k}
CW s 0 {cw}
RLOAD s 0 {rl}
.options method=gear reltol=1e-3 abstol=1e-9 itl4=200
.tran 5n 400u 0 5n UIC
.control
run
let pl = v(s)*v(s)/{rl}
meas tran eload integ pl from=0 to=400u
meas tran vspk max v(s)
meas tran vsmin min v(s)
meas tran ipk max i(LSER)
let didt = deriv(i(LSER))
meas tran didtmax max didt
let vp = v(d,neg)
meas tran vpmax max vp
echo "VT_START"
wrdata {dat} v(s) v(d,neg) i(LSER)
.endc
.end
"""


def run(n, lser, rl):
    import numpy as np
    dat = tempfile.mktemp(suffix=".txt")
    net = NET.format(c=C_SIDE, v=V_SIDE, lser=lser, lp=LP, ls=LP * n * n, k=(1 - LLK / LP) ** 0.5, cw=CW, rl=rl, dat=dat, rsec=RSEC_PER_N * n)
    with tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False) as f:
        f.write(net); path = f.name
    res = subprocess.run(["ngspice", "-b", path], capture_output=True, text=True, timeout=600)
    os.unlink(path)
    m = {}
    for key in ("eload", "vspk", "vsmin", "ipk", "didtmax", "vpmax"):
        mm = re.search(rf"^{key}\s*=\s*([-+0-9.eE]+)", res.stdout, re.M)
        if not mm:
            sys.exit(f"FAIL n={n} lser={lser} rl={rl}: {key} missing\n{res.stdout[-1200:]}{res.stderr[-500:]}")
        m[key] = float(mm.group(1))
    d = np.loadtxt(dat); os.unlink(dat)
    t, vs, vp = d[:, 0], d[:, 1], d[:, 3]
    # peak flux linkage: the largest |integral of the primary voltage| after the SCR fires (what the core must carry)
    on = t > 1e-6
    dt = np.diff(t[on], prepend=t[on][0])
    vt = float(np.max(np.abs(np.cumsum(vp[on] * dt))))
    peak = max(abs(m["vspk"]), abs(m["vsmin"]))
    above = np.abs(vs) >= peak / 2
    width = (t[above][-1] - t[above][0]) if above.any() else 0
    m.update(n=n, lser=lser, rl=rl, vt=vt, n1ae_cm2=vt / DB * 1e4, width=width, vpeak=peak)
    return m


def main():
    rows = []
    grid = [(int(a), float(b) * 1e-6) for a, b in (x.split(":") for x in sys.argv[sys.argv.index("--grid") + 1].split(","))] \
        if "--grid" in sys.argv else list(itertools.product((10, 15, 20, 30), (2e-6, 10e-6, 30e-6)))
    for n, lser in grid:
        for rl in (400, 50, 2000, 1e7):
            rows.append(run(n, lser, rl))
    e0 = 2 * 0.5 * C_SIDE * V_SIDE ** 2
    print(f"stored {e0:.2f} J at +/-{V_SIDE:.0f} V; transformer linear, Lm {LP*1e3:.1f} mH, leakage {LLK*1e6:.1f} uH")
    print(f"{'n':>3} {'Lser uH':>7} {'load':>6} {'E load J':>8} {'Vpk kV':>7} {'width us':>8} {'Ipk A':>6} {'di/dt A/us':>10} {'Vt mVs':>7} {'N1*Ae cm2':>9}")
    for r in rows:
        load = "open" if r["rl"] > 1e6 else f"{r['rl']:.0f}"
        print(f"{r['n']:3d} {r['lser']*1e6:7.0f} {load:>6} {r['eload']:8.3f} {r['vpeak']/1e3:7.2f} {r['width']*1e6:8.1f} {r['ipk']:6.0f} {r['didtmax']/1e6:10.0f} {r['vt']*1e3:7.2f} {r['n1ae_cm2']:9.1f}")
    json.dump(rows, open(os.path.join(HERE, "out", f"output_stage_{E_PULSE:.2f}J_{2*V_SIDE:.0f}V.json"), "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
