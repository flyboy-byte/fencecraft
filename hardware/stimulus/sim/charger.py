#!/usr/bin/env python3
"""Discrete flyback charger for the collar pulse stage (current design, #116: ~312 V single rail, 0.33 J per pulse);
first written 2026-12-08 for a 1 J / 246 V version (superseded): cycle-level ngspice runs, then charge time by integration.

What it models (PROPOSED (Claude) 2026-12-08, archive/DESIGN-2026-12-08.md):
  ARM (MCU PWM, 3.3 V) -> C_AC + R_AC (AC coupling, sets the longest on-time) -> Schmitt buffer powered from VBAT
  -> NMOS gate. NMOS drain on the TDK ATB322524 primary (7 uH, 1:10.2), secondary -> HV diode -> C_STORE.
  Peak-current cut: R_SENSE in the source; an NPN on R_SENSE pulls the buffer input low, so the pulse ends at I_LIM
  and stays off until the next ARM rising edge. RCD clamp on the drain for the leakage spike.

Runs, each at a fixed cap voltage (the cap barely moves in 40 cycles):
  1. nominal: ARM at the firmware's schedule for that voltage (boundary mode, see f_sched)  -> energy per cycle
  2. fault:   ARM at 300 kHz at 0 V (firmware wrong, core never resets)                       -> peak current bounded?
  3. fault:   ARM held high (DC) -> no switching after the first pulse
Then charge time 0 -> 0.33 J (~312 V on 6.8 uF) at VBAT 3.0 / 3.5 / 3.7 / 4.2 V by integrating dt = C V dV / P(V).

Model values are datasheet or guesses, marked in archive/DESIGN-2026-12-08.md. Every run is checked to have finished (the .meas
results must all be present), else the script exits non-zero.
Usage: python3 sim/charger.py [--quick]
"""
import json, math, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

LP = 5.8e-6        # ATB322524 primary at ~0.75 A bias, DOC (TDK DC-bias curve: 7.0 uH at 0, ~5.7 at 0.75 A, ~4.7 at 1.2 A)
N = 10.2           # turns ratio, DOC
LLK = 0.4e-6       # leakage max, DOC
K = math.sqrt(1 - LLK / LP)
C_STORE = 6.8e-6   # AISHI EGD2WM6R8G12OTG 6.8 uF 450 V, C106335 (current design: 0.33 J per pulse, #116)
R_SENSE = 0.75     # 0805; NPN on at ~0.6 V -> ~0.8 A cut (0.82 gave 1.22 s, 0.68 overshot to 1.29 A at 4.2 V; 2026-12-08)
VBATS = (3.0, 3.5, 3.7, 4.2)
V_GATE = 3.5      # charge-time gate, see pass conditions
E_PULSE = 0.33
V_TARGET = math.sqrt(2 * E_PULSE / C_STORE)   # ~312 V
T_GATE = 1.0      # s per 0.33 J charge at V_GATE (set 2026-12-08 before the run: a 3-pulse shock in ~3 s)

NET = """* flyback cycle test
.param vb={vb} v0={v0} fsw={fsw} ton={ton}
VB bat 0 DC {{vb}}
RB bat vin 0.12
CIN vin 0 47u IC={{vb}}
* ARM from the MCU: 3.3 V square, duty from firmware ({mode})
{arm}
CAC arm acin 1n
RAC acin 0 2.2k
* DC restore: Schottky clamps the falling edge so every ARM edge starts from ~0 V
DRS 0 acin DSK
.model DSK D(Is=1e-6 Rs=1 Cjo=10p N=1.05)
* Schmitt buffer from VBAT (74LVC1G17-like), output through 4.7 ohm
BBUF bo 0 V = v(vin) * (0.5 + 0.5*tanh((v(acin)-1.4)*25))
RG bo gate 4.7
* NMOS, generic 60 V logic-level (VDMOS approximation, guessed)
M1 drain gate src src NM
.model NM VDMOS(Vto=1.3 Kp=12 Rd=0.045 Rs=0.005 Cgdmax=150p Cgdmin=15p Cgs=350p Cjo=120p Is=1e-12 BV=60 Rb=0.01)
RS src 0 {rs}
* peak-current cut: NPN base from sense, collector pulls the buffer input low
RBQ src qb 22
Q1 acin qb 0 QN
.model QN NPN(Is=6.7e-15 Bf=200 Vaf=74 Cjc=3.6p Cje=4.5p Tf=300p Tr=200n Rb=10)
* transformer (flyback polarity)
* winding resistance at the datasheet max (primary 0.5, secondary 60 ohm, DOC) and secondary self-capacitance (guess)
LP vin pdcr {lp}
RPD pdcr drain 0.5
LS 0 sdcr {ls}
RSD sdcr sec 60
CSW sec 0 8p
K1 LP LS {k}
* RCD clamp
DCL drain clp DF
CCL clp vin 22n
RCL clp vin 22k
* HV diode and storage
DHV sec osense DHVM
VOS osense out DC 0
.model DF D(Is=1e-9 Rs=0.05 Cjo=30p Tt=5n BV=100)
.model DHVM D(Is=1e-9 Rs=0.5 Cjo=8p Tt=35n BV=800)
COUT out 0 {cs} IC={{v0}}
RDIV out 0 4Meg
.options method=gear reltol=1e-3 abstol=1e-9 vntol=1e-4 itl4=200 chgtol=1e-14
.tran 2n {tstop} 0 2n UIC
.meas tran vstart FIND v(out) AT={tm0}
.meas tran vend FIND v(out) AT={tm1}
.meas tran ipk MAX i(LP) FROM={tm0} TO={tstop}
.meas tran vdspk MAX v(drain) FROM={tm0} TO={tstop}
.meas tran ibat AVG i(VB) FROM={tm0} TO={tstop}
.meas tran iout AVG i(VOS) FROM={tm0} TO={tm1}
.end
"""


def f_sched(v, vb, ilim=None):
    """Firmware ARM schedule: boundary mode with 30% margin. on-time to I_LIM, then reset time at this voltage."""
    ilim = ilim or 0.6 / R_SENSE   # follows the hardware cut
    ton = LP * ilim / vb
    ls = LP * N * N
    toff = ls * (ilim / N) / max(v + 0.8, 3.0)
    width = 1.25 * ton + 0.1e-6            # ARM high: long enough for the cut to end the pulse
    period = max(width + 0.3e-6, 1.3 * (ton + toff))
    return 1.0 / period, width


def run(vb, v0, mode, quick=False):
    cycles = 12 if quick else 40
    if mode == "nominal":
        fsw, ton = f_sched(v0, vb)
        arm = f"VARM arm 0 PULSE(0 3.3 0 20n 20n {ton:.3e} {1/fsw:.4e})"
        tstop = cycles / fsw
    elif mode == "fast":
        fsw, ton = 300e3, 1.6e-6
        arm = f"VARM arm 0 PULSE(0 3.3 0 20n 20n {ton:.3e} {1/fsw:.4e})"
        tstop = cycles / fsw
    else:  # dc: ARM rises once and stays high
        fsw, ton = 0, 0
        arm = "VARM arm 0 PWL(0 0 20n 3.3)"
        tstop = 60e-6
    tm0 = tstop * 0.25  # skip the first quarter (start-up)
    net = NET.format(vb=vb, v0=v0, fsw=fsw, ton=ton, mode=mode, arm=arm, rs=R_SENSE, lp=LP, ls=LP * N * N, k=K,
                     cs=C_STORE, tstop=f"{tstop:.4e}", tm0=f"{tm0:.4e}", tm1=f"{tstop*0.999:.4e}")
    with tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False) as f:
        f.write(net)
        path = f.name
    res = subprocess.run(["ngspice", "-b", path], capture_output=True, text=True, timeout=600)
    os.unlink(path)
    m = {}
    for key in ("vstart", "vend", "ipk", "vdspk", "ibat", "iout"):
        mm = re.search(rf"^{key}\s*=\s*([-+0-9.eE]+)", res.stdout, re.M)
        if not mm:
            sys.exit(f"FAIL: run vb={vb} v0={v0} {mode} did not finish ({key} missing)\n{res.stdout[-1500:]}{res.stderr[-800:]}")
        m[key] = float(mm.group(1))
    vmid = 0.5 * (m["vstart"] + m["vend"])
    m.update(dict(vb=vb, v0=v0, mode=mode, fsw=fsw, p_out=m["iout"] * vmid, p_in=-m["ibat"] * vb))
    m["eff"] = m["p_out"] / m["p_in"] if m["p_in"] > 0 else 0
    return m


def main():
    quick = "--quick" in sys.argv
    os.makedirs(OUT, exist_ok=True)
    vgrid = [2, 10, 30, 60, 100, 150, 200, 250, 290, 320]
    rows, fails = [], []
    for vb in VBATS:
        for v in vgrid:
            rows.append(run(vb, v, "nominal", quick))
    faults = [run(3.7, 0.5, "fast", quick), run(4.2, 0.5, "fast", quick), run(3.7, 0.5, "dc", quick)]
    # charge time by integration over the grid (piecewise-linear P(V))
    times = {}
    for vb in VBATS:
        pts = sorted((r["v0"], r["p_out"]) for r in rows if r["vb"] == vb)
        t, v, dv = 0.0, 0.5, 0.5
        while v < V_TARGET:
            for (v1, p1), (v2, p2) in zip(pts, pts[1:]):
                if v1 <= v <= v2:
                    p = p1 + (p2 - p1) * (v - v1) / (v2 - v1)
                    break
            else:
                p = pts[0][1] if v < pts[0][0] else pts[-1][1]
            if p <= 0:
                fails.append(f"no power at {v:.0f} V, VBAT {vb}")
                break
            t += C_STORE * v * dv / p
            v += dv
        times[vb] = t
    print(f"{'VBAT':>5} {'Vcap':>5} {'f kHz':>7} {'Ipk A':>6} {'Vds pk':>7} {'Pout W':>7} {'Pin W':>6} {'eff':>5}")
    for r in rows:
        print(f"{r['vb']:5.1f} {r['v0']:5.0f} {r['fsw']/1e3:7.1f} {r['ipk']:6.2f} {r['vdspk']:7.1f} {r['p_out']:7.3f} {r['p_in']:6.3f} {r['eff']:5.2f}")
    print("faults:")
    for r in faults:
        print(f"  {r['mode']:>4} VBAT {r['vb']}: Ipk {r['ipk']:.2f} A, Vds pk {r['vdspk']:.1f} V, Pin {r['p_in']:.3f} W, Pout {r['p_out']:.3f} W")
    print(f"charge 0 -> {V_TARGET:.0f} V ({E_PULSE} J on {C_STORE*1e6:.1f} uF): " + ", ".join(f"{vb} V: {t:.2f} s" for vb, t in times.items()))
    # Pass conditions, each set before the run it gates (history: changes dated, reasons given):
    #  - peak primary current <= 1.2 A in every case, faults included (first 1.0 A, a number with no source; 1.2 A is
    #    the TDK DC-bias curve's soft limit: ATB322524 keeps >= 4.7 uH up to 1.2 A), 2026-12-08;
    #  - Vds <= 48 V (80 % of a 60 V part);
    #  - charge time at VBAT 3.5 V (the collar never pulses below BATT_PULSE_MIN_PCT 15 %, ~3.6 V at rest, INF):
    #    first 0 -> 1 J <= 2.5 s; since #116 (0.33 J per pulse, 3-4 per shock) 0 -> 0.33 J <= 1.0 s, set before the run;
    #  - ARM held high draws < 50 mW (no switching on DC).
    # Design changes made to meet them on 2026-12-08 (not mark changes): clamp RCL 4.7k -> 22k (the clamp was eating the
    # flyback energy near 312 V), cut 0.82 -> 0.75 ohm, the firmware schedule follows the cut.
    for r in rows + faults:
        if r["ipk"] > 1.2: fails.append(f"Ipk {r['ipk']:.2f} A at {r['mode']} VBAT {r['vb']} V {r['v0']} V")
        if r["vdspk"] > 48: fails.append(f"Vds {r['vdspk']:.1f} V at {r['mode']} VBAT {r['vb']} V {r['v0']} V")
    if times[V_GATE] > T_GATE: fails.append(f"charge {times[V_GATE]:.2f} s at {V_GATE} V > {T_GATE} s")
    dc = faults[2]
    if dc["p_in"] > 0.05: fails.append(f"ARM held high still draws {dc['p_in']:.3f} W")
    json.dump(dict(rows=rows, faults=faults, times=times, fails=fails), open(os.path.join(OUT, "charger.json"), "w"), indent=1)
    print("PASS charger sim" if not fails else "FAIL charger sim: " + "; ".join(fails))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
