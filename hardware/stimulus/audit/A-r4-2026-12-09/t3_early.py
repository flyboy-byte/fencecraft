#!/usr/bin/env python3
"""T3 with FIRE inside the charge, for the fast-charging options (2026-12-08).

system.py's T3 fires at 0.5 s; F (3.3 uF per rail) and the film Marx (stage 1 at 0.33 uF) reach target before that,
so FIRE landed after the charge and the case did not test the interlock while charging. Here FIRE is high 0.20-0.30 s
(F's + rail and the film Marx's stage 1 are both still rising then, from the earlier runs).
Marks, written before the first run: no output current (< 0.1 A) and VCAP still rising (VCAP at 0.32 s > at 0.19 s).
Usage: t3_early.py SPLIT | MARX
"""
import os, sys
variant = sys.argv[1]
sys.argv = [sys.argv[0], "--variant", variant]
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
import system as s
if variant == "MARX":
    s.NET_HOOK = s.stop_once   # firmware stop latched, as marx_system.py
w = s.run("T3e", 0.5, [(0, 0), (0.01, 0), (0.0101, 1), (0.5, 1)], [(0, 0), (0.2, 0), (0.2001, 3.3), (0.3, 3.3), (0.3001, 0)])
r = dict(isec_pk=float(np.max(np.abs(w["isec"]))), vcap_0p19=s.at(w, "vc", 0.19), vcap_0p32=s.at(w, "vc", 0.32))
ok = r["isec_pk"] < 0.1 and r["vcap_0p32"] > r["vcap_0p19"]
print(variant, {k: round(v, 4) for k, v in r.items()}, "PASS" if ok else "FAIL")
