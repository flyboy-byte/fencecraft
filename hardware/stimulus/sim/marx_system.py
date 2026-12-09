#!/usr/bin/env python3
"""Film MARX (10 x 0.33 uF) system sequences in two phases (2026-12-08, round 6).

The full 2.6 s sequence with the stage discharge in it timed out in ngspice (900 s, twice). So:
  phase 1  charge, dump, interlock, OV cut, cell lost, shorted output SCR: system.run as written (no stage discharge
           happens in these cases, so they are not stiff);
  phase 2  the pulse: every stage starts charged at VPRE (312 V, the OV cut's target), ARM off, FIRE goes high at
           1 ms and STAYS high (T1 and T5's stuck-FIRE in one), 50 ms at a 1 us step.
Firmware stop: latched once (stop_once). Marks are system.py's, written before its first run; T6 (train of 3) is not run here: MARXE covers that logic with the
same circuit and bigger capacitors. Output: sim/out/system_MARX.json.
"""
import json, os, re, sys
sys.argv = [sys.argv[0], "--variant", "MARX"]
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
import system as s

VPRE = 312.0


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
OFF, ON = 0, 1
res, fails = {}, []
s.NET_HOOK = stop_once

w = s.run("T2", 2.6, [(0, OFF), (0.01, OFF), (0.0101, ON), (1.29, ON), (1.2901, OFF)], [(0, 0), (2.6, 0)])
res["T2"] = dict(vcap_max=float(w["vc"].max()), vcap_1s_after_arm=s.at(w, "vc", 2.29), pulses=len(s.pulses(w)))
if not (res["T2"]["vcap_1s_after_arm"] < 50 and res["T2"]["pulses"] == 0): fails.append(f"T2 {res['T2']}")

w = s.run("T3", 1.3, [(0, OFF), (0.01, OFF), (0.0101, ON), (1.29, ON), (1.2901, OFF)], [(0, 0), (0.5, 0), (0.5001, 3.3), (0.6, 3.3), (0.6001, 0)])
res["T3"] = dict(isec_pk_at_fire=float(np.max(np.abs(w["isec"]))), vcap_0p49=s.at(w, "vc", 0.49), vcap_0p7=s.at(w, "vc", 0.7))
if not (res["T3"]["isec_pk_at_fire"] < 0.1 and res["T3"]["vcap_0p7"] > res["T3"]["vcap_0p49"]): fails.append(f"T3 {res['T3']}")

w = s.run("T4", 2.5, [(0, OFF), (0.01, OFF), (0.0101, ON), (2.5, ON)], [(0, 0), (2.5, 0)], fw_stops=False)
res["T4"] = dict(vcap_max=float(w["vc"].max()))
if not res["T4"]["vcap_max"] <= 340: fails.append(f"T4 {res['T4']}")

w = s.run("T7", 2.6, [(0, OFF), (0.01, OFF), (0.0101, ON), (1.29, ON), (1.2901, OFF)], [(0, 0), (2.6, 0)],
          vbat=[(0, 3.7), (1.295, 3.7), (1.2951, 0), (2.6, 0)])
res["T7"] = dict(vcap_at_loss=s.at(w, "vc", 1.295), vcap_1s_after=s.at(w, "vc", 2.29))
if not res["T7"]["vcap_1s_after"] < 50: fails.append(f"T7 {res['T7']}")

w = s.run("T8", 1.2, [(0, OFF), (0.01, OFF), (0.0101, ON), (1.01, ON), (1.0101, OFF)], [(0, 0), (1.2, 0)], scr_short=True)
m = (w["t"] > 0.1) & (w["t"] < 1.0)
res["T8"] = dict(i_animal_mean_mA=float(np.mean(np.abs(w["isec"][m]))) * 1e3, vcap_0p31=s.at(w, "vc", 0.31), vcap_max=float(w["vc"].max()))
if not res["T8"]["vcap_0p31"] < 150: fails.append(f"T8 rule would miss the fault {res['T8']}")


def charged(net):
    net = re.sub(r"^(C(?:S|M\d+) \S+ \S+ \S+) IC=0", rf"\1 IC={VPRE}", net, flags=re.M)
    return re.sub(r"^\.tran .*$", ".tran 0.1u 0.05 0 1u UIC", net, flags=re.M)


s.NET_HOOK = lambda n: charged(stop_once(n))
w = s.run("T1+T5", 0.05, [(0, OFF), (0.05, OFF)], [(0, 0), (0.001, 0), (0.0011, 3.3), (0.05, 3.3)])
s.NET_HOOK = None
ev = s.pulses(w); m = w["t"] > 0.0009
res["T1"] = dict(pulses=len(ev), vstack=10 * VPRE, isec_pk=float(np.max(np.abs(w["isec"]))),
                 e_400=float(np.trapezoid(w["isec"][m] ** 2 * 400.0, w["t"][m])), hit=float(w["hit"].max()),
                 vcap_50ms=float(w["vc"][-1]))
if not (len(ev) == 1 and res["T1"]["isec_pk"] > 2 and res["T1"]["e_400"] > 0.08 and res["T1"]["hit"] > 0.5):
    fails.append(f"T1 {res['T1']}")

for k, v in res.items():
    print(k, {a: round(b, 3) if isinstance(b, float) else b for a, b in v.items()})
os.makedirs(os.path.join(os.path.dirname(__file__), "out"), exist_ok=True)
json.dump(dict(res=res, fails=fails), open(os.path.join(os.path.dirname(__file__), "out", "system_MARX.json"), "w"), indent=1)
print("FAIL film Marx system sim: " + "; ".join(fails) if fails else "PASS film Marx system sim (two phases; T6 not run)")
