#!/usr/bin/env python3
"""Hybrid pulse board (research, decision #143): netlist and BOM as code.

Starts from two frozen copies taken 2026-12-12 from the v1 room's generator (hardware/stimulus/gen/gen_sch.py), then
applies the changes below, each with its reason. Nothing here imports from hardware/stimulus, and nothing here changes it:
  base_v1_hybrid_variant.json  the HYBRID variant v1 designed and simulated on 2026-12-08 (stint 2), 110 parts
  base_v1_bench_parts.json     v1's bench parts: J2 header, J3 battery plug, the "store charged" lamp

Shared front end kept as v1 has it (charger, OV cut, ARM detect, dump, VCAP sense, FIRE one-shot, delivery sense):
v1's audits apply to it, not re-derived here. PROPOSED (Claude), research only.

Usage: python3 gen/netlist.py   -> gen/out/netlist.json, gen/out/bom.csv, self-check (exit 1 on error)
"""
import csv, json, os, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
FP = {
    "0805": "Resistor_SMD:R_0805_2012Metric", "1206": "Resistor_SMD:R_1206_3216Metric", "C0805": "Capacitor_SMD:C_0805_2012Metric",
    "SMA": "Diode_SMD:D_SMA", "SMB": "Diode_SMD:D_SMB", "DPAK": "Package_TO_SOT_SMD:TO-252-2",
    "ELEC10": "Capacitor_SMD:CP_Elec_10x12.5", "ELEC63": "Capacitor_SMD:CP_Elec_6.3x9.9",
    "FILM10": "Capacitor_THT:C_Rect_L13.0mm_W6.0mm_P10.00mm_FKS3_FKP3_MKS4",
}
parts = {p["ref"]: p for p in json.load(open(os.path.join(HERE, "base_v1_hybrid_variant.json")))["parts"]}
for p in json.load(open(os.path.join(HERE, "base_v1_bench_parts.json"))):
    parts[p["ref"]] = p
CHANGES = []   # (ref, what, why): printed and written to the netlist


def put(ref, value, fp, pins, block, why, lcsc="", dnf=False):
    parts[ref] = dict(ref=ref, value=value, fp=FP.get(fp, fp), lcsc=lcsc, pins=pins, block=block, why=why,
                      variants=["HYBRID1J"], pinchk=False, dnf=dnf)


def change(ref, what, why):
    CHANGES.append(dict(ref=ref, what=what, why=why))


# 1. Store: 3.3 uF -> 12.2 uF of SMD electrolytics (1 J class; all reflow-safe, no hand-soldered film).
del parts["C15"]
put("C15", "10uF 450V electrolytic", "ELEC10", {"1": "HV", "2": "GND"}, "B9-Store",
    "store 1 of 2: FOLLON EFVD450ADA100M10C0, D10 x 12.5 mm, -40..105 C, 5000 h at 105 C (JLC listing 2026-12-12)", lcsc="C22469984")
put("C15B", "2.2uF 450V electrolytic", "Capacitor_SMD:CP_Elec_8x10", {"1": "HV", "2": "GND"}, "B9-Store",
    "store 2 of 2: Nichicon ULH2W2R2MNL1GS, D8 x 10 mm, -40..125 C, 4000 h at 125 C (JLC listing 2026-12-12). "
    "Was jieerrui C53446704 (D6.3): its footprint's pads are 2.1 mm apart, under the 2.5 mm HV-GND rule", lcsc="C250885")
change("C15, C15B", "3.3 uF electrolytic -> 10 + 2.2 uF SMD electrolytics (12.2 uF)",
       "0.594 J stored at 312 V; ceiling with +20 % tolerance at the 345 V worst OV cut 0.871 J (under #113's 1 J); "
       "at the 442 V TVS fault ceiling 1.43 J (v1 accepts ~1.6 J there). sim/hybrid.py: 87-96 % delivered")

# 2. Output switch: one SCR -> two in series in the return (single-fault DC protection).
q8 = parts["Q8"]
q8["pins"] = {"1": "SWM", "2": "SW", "3": "GOU"}
q8["why"] = "upper output SCR (anode on electrode 2's return). Blocks alone if Q8B shorts: BT151D VDRM 600 V vs 442 V worst"
put("Q8B", "BT151D", "DPAK", {"1": "SCRK", "2": "SWM", "3": "GO"}, "B8",
    "lower output SCR, gate network R32/R33/C13 as v1's Q8 (pins 1 K, 2 A tab, 3 G as v1's checked symbol)", lcsc="C967628")
put("DU1", "US1M (K=1)", "SMA", {"1": "GUA", "2": "TRIG"}, "B8",
    "feeds TRIG to the upper gate; blocks up to the full store voltage when SWM floats high with both SCRs off", lcsc="C412437")
put("R32U", "22", "0805", {"1": "GUA", "2": "GOU"}, "B8", "upper SCR gate resistor, as R32", lcsc="C17561")
put("R33U", "1k", "0805", {"1": "GOU", "2": "SWM"}, "B8", "upper gate-cathode, as R33", lcsc="C17513")
put("C13U", "10nF", "C0805", {"1": "GOU", "2": "SWM"}, "B8", "upper gate dv/dt, as C13", lcsc="C1710")
change("Q8, Q8B, DU1, R32U, R33U, C13U", "one return SCR -> two in series, same FIRE edge",
       "v1's hybrid put ~21.5 mA DC through the animal with Q8 shorted (v1 sim/system.py T8); sim/hybrid.py: 19.3 mA with "
       "one SCR, 0.000 mA with the pair (charger on 1 s). No sharing resistors, so no DC path through the animal while charged")

# 3. Trigger: a real coil (MODE 90-150-0, 170 V input) fed from a clamped 170 V tap, 150 nF.
del parts["R205"]
put("R205", "1M", "1206", {"1": "HV", "2": "TPR"}, "B9-Hybrid", "trigger tap feed 1 of 2: (312-170) V / 2 M = 71 uA; <= 136 V each at the 442 V fault ceiling", lcsc="C17927")
put("R205B", "1M", "1206", {"1": "TPR", "2": "TP"}, "B9-Hybrid", "trigger tap feed 2 of 2; recharge tau 2 M x 150 nF = 0.3 s", lcsc="C17927")
put("D30", "SMBJ150A (K=1)", "SMB", {"1": "TP", "2": "GND"}, "B9-Hybrid",
    "clamps the trigger cap at VBR 167-185 V: the coil is rated 170 V in (RP Electronics listing). hongjiacheng, -55..150 C", lcsc="C42371745")
# Shrink pass (2026-12-12): the 13 x 6 mm through-hole film (JURCC C47279082) -> two Murata 1812 MLCCs in parallel.
# 100 nF 630 V X7R each; at the 170 V tap a 630 V X7R keeps most of its value (INF ~75 %: check Murata SimSurfing),
# so ~150 nF together, as the sim assumes. The discharge is ~34 A for ~us into the coil (170 V / sqrt(Lp/C)): MLCCs
# take that; flex cracking is the 1812 risk (keep them off the board edge and away from the mounting holes).
parts["C16"].update(value="100nF 630V X7R 1812", lcsc="C23743", fp="Capacitor_SMD:C_1812_4532Metric",
                    why="trigger cap 1 of 2: Murata GRM43DR72J104KW01L (JLC 26,642 in stock 2026-12-12)")
put("C16B", "100nF 630V X7R 1812", "Capacitor_SMD:C_1812_4532Metric", {"1": "TP", "2": "GND"}, "B9-Hybrid",
    "trigger cap 2 of 2, as C16", lcsc="C23743")
change("C16, C16B", "150 nF 630 V through-hole film -> 2 x 100 nF 630 V X7R 1812",
       "shrink pass: a 13 x 6.6 mm courtyard and a hand-soldered part become two reflowed 1812s")
parts["T3"].update(value="trigger coil MODE 90-150-0 (off board)",
                   why="Lp 3.81 uH, Ls 2.64 mH (~1:26), 170 V in, 4 kV out (RP Electronics listing, 2026-12-12; pinout, size, "
                       "temperature not published: check on the part). Sim: hair gaps to 4 kV break; 7.7 kV into open air")
change("C16, R205, R205B, D30, T3", "47 nF at 312 V, coil unsourced -> 150 nF at a 170 V tap, MODE 90-150-0",
       "the one sourced coil found is rated 170 V in; a 1 M + 1 M feed and a 150 V TVS hold it there")

# 4. Diode strings 8 x US1M -> one 12 kV microwave-oven diode each (YFW CL04-12): two parts instead of twenty.
#    Open-air trigger peak 7.7 kV (sim/hybrid.py) vs VRRM 12 kV, avalanche >= 16.5 kV; IFSM 60 A vs ~6.3 A peak for ms.
#    VFM <= 12 V at 450 mA (YFW datasheet Rev 2024M1); the drop at 6 A isn't published (sim: --rs 3.8 / 1 bounds).
#    Storage -40..130 C; operating minimum not stated: check. Axial, 22 x 7.5 mm body, hand-soldered on the head.
for k in [r for r in parts if r.startswith(("DH", "DT"))]:
    del parts[k]
put("DH1", "CL04-12 12kV (K=1)", "hybrid:D_Axial_L22_D7.5_P30mm", {"1": "OUT", "2": "HVL"}, "B9-Hybrid",
    "main-path blocking diode: keeps the trigger kV off the store", lcsc="C41382582")
put("DT1", "CL04-12 12kV (K=1)", "hybrid:D_Axial_L22_D7.5_P30mm", {"1": "OUT", "2": "TS"}, "B9-Hybrid",
    "trigger-path diode: keeps the store off the coil (and the coil's ringing off the output)", lcsc="C41382582")
change("DH, DT", "10 x US1M strings -> one CL04-12 (12 kV, 60 A surge) each",
       "a 7.7 kV open-air trigger peak; 2 parts instead of 20, and the 22 mm body is the kV spacing")

# 5. From v1's bench parts only the "store charged" lamp (a safety light). Shrink pass (2026-12-12): J2 (6-pin header)
#    and J3 (battery plug) left out; J1 (GH 6-pin) carries the same six signals, so the bench drives it with a GH pigtail.
for r in ("J2", "J3"):
    parts.pop(r, None)
change("R400-R430, D20", "the charged lamp added from v1's bench parts", "the store shows when it holds charge")
change("J2, J3", "left out (shrink pass)", "J1 carries VBAT, GND, ARM, FIRE, VCAP, HIT; bench drive by a GH pigtail")

# 6. Two boards (2026-12-12): the kV parts move to a small potted head with the coil, so the main board carries no
#    more than the store (312 V, 442 V fault ceiling) and keeps v1's spacing rules. gen/pack.py: 62 x 65 mm main board
#    this way, 62 x 120 mm with the strings on it. Both ends of the 4-wire link are wire pads, 10 mm pitch.
#    Lead inductance (~0.1 uH for 10 cm, INF) adds to L1's 6.8 uH and the coil's 3.81 uH primary: small.
HEAD = {r for r in parts if r.startswith(("DH", "DT"))} | {"T3", "E1"}
LINK = {"P1": "HVL", "P2": "TP", "S1": "TA", "S2": "GND"}
put("JH", "link to head: HVL TP TA GND", "hybrid:HV_Wire_4pad_P10mm", dict(LINK), "B9-Link",
    "main board end of the 4-wire link to the trigger head (silicone HV wire)")
put("JK", "link to main: HVL TP TA GND", "hybrid:HV_Wire_4pad_P10mm", dict(LINK), "B9-Link",
    "head end of the 4-wire link")
HEAD |= {"JK"}
change("JH, JK", "kV parts (DH, DT strings, coil, electrode 1) on a separate potted head board",
       "main board stays at <= 442 V worst case and v1's rules; the head is potted, kV spacing inside it")

for p in parts.values():
    p["variants"] = ["HYBRID1J"]
    p["fp"] = p["fp"].replace("fencecraft:", "hybrid:")   # copies of v1's custom footprints, in lib/hybrid.pretty (2026-12-12)


def check():
    errs, nets = [], defaultdict(list)
    for p in parts.values():
        for pin, net in p["pins"].items():
            nets[net].append(f"{p['ref']}.{pin}")
    for net, pins in nets.items():
        if net.startswith("NC"):
            if len(pins) != 1: errs.append(f"no-connect net {net} has {len(pins)} pins")
        elif len(pins) < 2:
            errs.append(f"net {net} has one pin only: {pins}")
    for must in ("VBAT", "GND", "ARM", "FIRE", "VCAP_ADC", "HIT", "HV", "OUT", "E2", "SW", "SWM", "TRIG", "TP", "CHGF", "CHGS"):
        if must not in nets: errs.append(f"net {must} missing")
    for p in parts.values():
        if p["fp"].startswith("hybrid:"):
            name = p["fp"].split(":")[1]
            if not os.path.exists(os.path.join(HERE, "..", "lib", "hybrid.pretty", name + ".kicad_mod")):
                errs.append(f"{p['ref']}: footprint {name} missing from lib/hybrid.pretty")
        elif p["fp"].startswith("fencecraft:"):
            errs.append(f"{p['ref']}: points at v1's library")
    return nets, errs


def main():
    os.makedirs(OUT, exist_ok=True)
    nets, errs = check()
    rows = sorted(parts.values(), key=lambda p: (p["block"], p["ref"]))
    json.dump(dict(board="hybrid-1j", changes=CHANGES, parts=rows, nets={k: sorted(v) for k, v in sorted(nets.items())}),
              open(os.path.join(OUT, "netlist.json"), "w"), indent=1)
    with open(os.path.join(OUT, "bom.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["ref", "value", "footprint", "lcsc", "block", "why"])
        for p in rows:
            if not p["dnf"]: w.writerow([p["ref"], p["value"], p["fp"], p["lcsc"], p["block"], p["why"]])
    for name, keep in (("main", lambda r: r not in HEAD), ("head", lambda r: r in HEAD)):
        sub = [p for p in rows if keep(p["ref"])]
        sn = defaultdict(list)
        for p in sub:
            for pin, n in p["pins"].items(): sn[n].append(f"{p['ref']}.{pin}")
        lone = [n for n, v in sn.items() if len(v) < 2 and not n.startswith("NC")]
        if lone: errs.append(f"{name} board: nets with one pin {lone}")
        json.dump(dict(board=f"hybrid-1j-{name}", parts=sub, nets={k: sorted(v) for k, v in sorted(sn.items())}),
                  open(os.path.join(OUT, f"netlist_{name}.json"), "w"), indent=1)
    print(f"hybrid-1j: {len(parts)} parts, {len([n for n in nets if not n.startswith('NC')])} nets, {len(errs)} errors, "
          f"{sum(not p['lcsc'] for p in parts.values() if not p['dnf'])} fitted without LCSC: "
          f"{sorted(p['ref'] for p in parts.values() if not p['lcsc'] and not p['dnf'])}")
    for c in CHANGES: print(f"  change {c['ref']}: {c['what']}")
    for e in errs: print("  ERROR", e)
    print("FAIL self-check" if errs else "PASS self-check")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
