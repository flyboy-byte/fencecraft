#!/usr/bin/env python3
"""Marx stages as electrolytics instead of film: does ESR matter, and what does 1 J cost in volume? Data, not a check.

Why (2026-12-08): the owner expects multipliers to be more compact than a transformer. Stored energy sets volume:
PP film at 450-500 V is ~40-60 cm3 per joule, an aluminium electrolytic ~2-5 cm3 per joule (reason, from the JLC
listings used here). A transformer option (A) can't use an electrolytic: ESR in its primary loop, where the 400 ohm
load reflects to 0.25 ohm, cut its output 58-90 % (BLOCKS.md data round). In a Marx the load sees the stages in
series at ~3 kV, so 10 x ESR sits against 400 ohm, not 0.25: ESR may cost little. Electrolytic ESR rises steeply in
the cold (often 10x or more at -40 C vs 25 C, typical of the class; datasheets rarely give it): swept, not assumed.
Model: output_compare.marx (ideal switches + diode, 100 nH per stage, 1 uH out), each stage cap with series ESR.
Usage: python3 sim/marx_esr.py   -> table, sim/out/marx_esr.json
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import output_compare as oc

ORIG = oc.marx
ESRS = (0.0, 0.5, 2.0, 6.0, 20.0)        # ohm per stage; 6-20 stands in for a cold electrolytic (INF)
LOADS = ("50", "400", "2k", "gap2k")
ESTORE = (0.33, 1.0)


def patched(esr):
    def m(load, n=10):
        net, isw, tstop, extra, info = ORIG(load, n)
        if esr > 0:
            net = re.sub(r"^C(\d+) (t\d+) (\S+) ", lambda g: f"RE{g[1]} {g[2]} e{g[1]} {esr}\nC{g[1]} e{g[1]} {g[3]} ", net, flags=re.M)
        return net, isw, 3e-3, extra.replace("399u", "2.99m"), info
    return m


def main():
    res = {}
    for e in ESTORE:
        oc.E = e
        for esr in ESRS:
            oc.marx = patched(esr)
            for load in LOADS:
                m = oc.run("MARX", load)
                key = f"{e} J, ESR {esr}, {load}"
                res[key] = dict(e_J=round(m["eload"], 3), frac=round(m["eload"] / e, 2), vpk_kV=round(max(abs(m["vpk"]), abs(m["vmin"])) / 1e3, 2))
                print(key, res[key], flush=True)
    os.makedirs(oc.OUT, exist_ok=True)
    json.dump(res, open(os.path.join(oc.OUT, "marx_esr.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
