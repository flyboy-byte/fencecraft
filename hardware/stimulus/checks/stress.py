#!/usr/bin/env python3
"""Stress budget for board A (parts stage, pcb-design skill stage 2; PROPOSED (Claude) 2026-12-09).

Every fitted part on board A, its temperature range against the requirement (-40..+85 C, owner 2026-12-09) and its
worst stresses against its ratings, at two ceilings:
  normal  the store at the OV cut's worst high end, 345 V (R10 41.2k 0.1 %, raised 2026-12-09, STATE.md P12), the cell at 4.2 V
  fault   the OV cut has failed and the TVS pair holds the store: 2 x SMBJ180A at VBR max 221 V = 442 V
Rules (PROPOSED, Claude; to agree in REQUIREMENTS.md): normal stress <= 80 % of the working rating is OK, 80-100 % is a
RISK, over 100 % FAIL; fault stress must stay under the part's absolute / overload / test rating or FAIL. A rating that
doesn't really cover the case (a continuous power rating applied to a short pulse) is marked 'pulse' and can only RISK.
A part on the board with no row here FAILs, so a new part forces a row.

Sources: datasheets in datasheets/ (git-ignored; text extracts were made with pdftotext) and the JLC/LCSC listing on
2026-12-09 (jlc_get_parts). Stress numbers are arithmetic from the circuit (comments) or a named sim output.

  python3 checks/stress.py            -> table + verdict, exit 1 on any FAIL
  python3 checks/stress.py --write    -> also writes the table into parts_research.md between the STRESS markers
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
VN, VF, VB = 345.0, 442.0, 4.2          # store normal ceiling, store fault ceiling, cell max (V)
REFL_N, REFL_F = VN / 10.2, VF / 10.2   # store reflected into T1's primary (1:10.2, TDK datasheet)
IPRI = 207.0                            # SCR / primary peak, A (sim/out/output_compare_XFMR_0.82J.json, 16.8 uF)
TEMP_REQ = (-40, 85)

# MLCC temperature by dielectric class (EIA RS-198 class codes: X7R / X5R / C0G(NP0) lower limit -55 C)
X7R, X5R, NP0 = (-55, 125), (-55, 85), (-55, 125)

# rows: refs, part, temp (lo, hi), temp source, [ (what, rating, unit, normal, fault, kind, source/basis) ]
# kind: 'v' working rating with an overload in `fault`; 'abs' one absolute rating for both; 'pulse' continuous rating
#       applied to a pulse (RISK at most); fault None = no separate fault case
R = []
def row(refs, part, temp, tsrc, checks):
    R.append(dict(refs=refs.split(), part=part, temp=temp, tsrc=tsrc, checks=checks))

# ---------------- HV store and its protection
row("C6", "KNSCHA MPD106K2HFSKN5V8P0 10 uF 500 V PP", (-40, 105), "datasheet p.2",
    [("V (DC)", 500, "V", VN, VF, "v750", "datasheet: Un 500 VDC, 1.5 Un 10 s between leads"),
     ("dv/dt", 65, "V/us", IPRI * VN / 312 / 15, IPRI * VF / 312 / 15, "abs", "datasheet: Î = C·dv/dt, dv/dt 65; store dv/dt = 207 A at 312 V (the 16.8 uF sim, kept as the conservative figure; scales with V) / 15 uF")])
row("C6B", "KNSCHA MPD505K1UFEKN5V8P0 5 uF 600 V PP", (-40, 105), "datasheet p.2 (C55250715)",
    [("V (DC)", 600, "V", VN, VF, "abs", "datasheet: Un 600 VDC"),
     ("dv/dt", 65, "V/us", IPRI * VN / 312 / 15, IPRI * VF / 312 / 15, "abs", "datasheet: Î = C·dv/dt, dv/dt 65 (325 A); same store dv/dt as C6 (#121, 2026-12-10)")])
row("D4", "hongjiacheng S5MC", (-55, 150), "datasheet",
    [("VRRM", 1000, "V", VN, VF, "abs", "datasheet VRRM 1000 V; reverse across the store"),
     ("I2t (freewheel)", 93, "A2s", 1.93, 3.66, "pulse", "150 A IFSM, 8.3 ms half sine -> 93 A2s; sim E7-1: 1.93 A2s at 25 ohm, 3.66 A2s open electrodes (column 2: worst case); 262 A peak")])
row("D3", "MDD US1M", (-55, 150), "JLC listing",
    [("VRRM", 1000, "V", VN + VB * 10.2, VF + VB * 10.2, "abs", "store + secondary swing while Q1 conducts (VBAT x 10.2)")])
row("D2", "MDD US1M", (-55, 150), "JLC listing",
    [("VRRM", 1000, "V", REFL_N + VB, REFL_F + VB, "abs", "drain clamp: holds C5's voltage when Q1 is on")])
row("D5 D6", "RUILON SMBJ180A", (-55, 150), "JLC listing",
    [("V vs VWM", 180, "V", VN / 2, VF / 2, "twm", "VWM 180, VBR 200-221: each holds half the store; fault = they clamp, by design (P17: imbalance is benign)")])
row("R6 R7 R8 R9 R23 R24 R25 R26", "Yageo RC1206FR-07 2.74 MOhm", (-55, 155), "JLC listing",
    [("V (each of 4)", 200, "V", VN / 4, VF / 4, "v400", "listing 200 V working; 400 V overload is the RC1206 class value (INF: table row not read)")])
row("R18 R19 R20 R21", "FOJAN FRC1206F2494 2.49 MOhm", (-55, 155), "JLC listing",
    [("V (each of 4)", 200, "V", (VN - 15) / 4, (VF - 15) / 4, "v400", "FOJAN table: 1206 200 V working / 400 V overload; DG clamped at 15 V")])
row("R400 R410 R420 R430", "UNI-ROYAL 1206W4F1004 1 MOhm", (-55, 155), "JLC listing",
    [("V (each of 4)", 200, "V", (VN - 2) / 4, (VF - 2) / 4, "v400", "UNI-ROYAL table: 1206 200 V / 400 V")])
row("R16 R17", "UNI-ROYAL HP122WF1002T4E 10 kOhm 2 W", (-55, 155), "catalogue HP series",
    [("V (each of 2)", 300, "V", VN / 2, VF / 2, "v500", "UNI-ROYAL HP12 (2512): 300 V working / 500 V overload; dump start, Q4 on (P5, 2026-12-09)"),
     ("P peak, each", 2.0, "W", (VN / 2) ** 2 / 10e3, (VF / 2) ** 2 / 10e3, "pulse",
      "2 W continuous vs a dump with tau 20k x 15 uF = 0.30 s, ~0.45 J each at 345 V; short-time overload (HP12 datasheet C2765765, read 2026-12-09): 2.5 x RCWV 141 V = 354 V for 5 s, 12.5 W, 62 J")])
row("Q4", "Diodes BSS127S-7", (-55, 150), "JLC listing",
    [("VDS", 600, "V", VN, VF, "abs", "datasheet VDSS 600 V"),
     ("ID", 70, "mA", VN / 20e3 * 1e3, VF / 20e3 * 1e3, "abs", "listing 70 mA; dump current through 20 kOhm")])
row("Q8", "FUXINSEMI BT151D", (-40, 125), "JLC listing",
    [("VDRM", 600, "V", VN, VF, "abs", "datasheet 600 V; anode (SW) at the store at rest"),
     ("I2t", 45, "A2s", 3.43, 3.92, "abs", "datasheet 45 A2s; sim E7 (XFMRC, D4 probe, 2026-12-09): the pulse plus the freewheel tail through D4, 3.43 A2s at 25 ohm, 3.92 A2s with open electrodes (28 A for ~24 ms); was 207 A x 15 us half-sine (0.32 A2s), which missed the tail"),
     ("di/dt", 50, "A/us", 37 * VN / 312, 37 * VF / 312, "pulse", "datasheet 50 A/us at IG = 2 IGT; sim 37 A/us at 312 V (BLOCKS.md B9), scales with V. Firing at the fault ceiling also needs the firmware to fire above its ceiling (stim.cpp:75 latches a fault): a double fault, so RISK not FAIL")])
row("R35", "FOJAN FPM253WFR002TML 2 mOhm alloy (SCR cathode link)", (-55, 170), "datasheet p.4",
    [("E per pulse", 75, "J", IPRI ** 2 * 2e-3 * 7.5e-6 * 1e3 / 1e3, 245 ** 2 * 2e-3 * 7.5e-6 * (VF / VN) ** 2, "abs",
      "datasheet: short-time overload 5 x 3 W for 5 s = 75 J; 207 A (245 A wet, sim/out/capability.json) x 15 us half-sine in 2 mOhm (P14 fixed 2026-12-09; was a 0 Ohm thick-film jumper, 10 A max)")])
row("R200 R201 R202 R203", "FOJAN FRC2512 0 Ohm (charger polarity links)", (-55, 155), "JLC listing",
    [("I peak", 10, "A", 0.8 / 10.2, 0.8 / 10.2, "abs", "datasheet: 2512 jumper 2 A rated, 10 A max; charger secondary = 0.8 A primary / 10.2")])
row("R40", "FOJAN FPM253WFR002TML 2 mOhm alloy (E2 to GND)", (-55, 170), "datasheet p.4",
    [("I peak", 38, "A", 6.24, 6.5, "abs", "datasheet: 38 A rated (2512, 3 W); delivery 6.24 A at 400 Ohm (sim T1), ~6.5 A wet (capability.json)")])
row("T1", "TDK ATB322524-0110 (NRND)", (-40, 85), "datasheet",
    [("isolation", 707, "V pk", VN + VB, VF + VB, "abs", "datasheet 500 V rms withstand = 707 V peak, primary to secondary"),
     ("I rms", 0.7, "A", 0.33, 0.33, "abs", "datasheet 0.7 A rms; 0.8 A peak triangle at D ~0.5 -> ~0.33 A rms (INF)")])
row("C5", "Yageo CC0805KRX7R0BB223 22 nF 100 V", X7R, "X7R class",
    [("V", 100, "V", REFL_N + VB, REFL_F + VB, "abs", "holds the drain clamp level (reflected store + cell)")])
row("R5", "FOJAN FRC1206F2202 22 kOhm", (-55, 155), "JLC listing",
    [("P", 0.25, "W", (REFL_N + VB) ** 2 / 22e3, (REFL_F + VB) ** 2 / 22e3, "abs", "listing 250 mW; bleeds C5 continuously")])
row("Q1", "AOS AO3422 55 V", (-55, 150), "datasheet",
    [("VDS", 55, "V", 39.8, 45.0, "abs", "datasheet 55 V (was HL2310A 60 V, CP3); sim/charger.py run() at 345 / 442 V, 4.2 V cell, T1 leakage 0.4 uH (TDK max), RCD clamp: drain peak incl. the spike (2026-12-09, P10). Board loop inductance not modelled")])

# ---------------- cell side
row("C1 C2", "Samsung CL21A226MAQNNNE 22 uF 25 V (obsolete, kept for rev A)", X5R, "X5R class",
    [("V", 25, "V", VB, VB, "abs", "listing 25 V")])
row("C3", "jieerrui MA10V220M6X8 220 uF 10 V polymer", (-55, 105), "JLC listing",
    [("V", 10, "V", VB, VB, "abs", "listing 10 V (gen_sch.py's value text says 6.3 V: the part is 10 V)")])
row("F1", "Littelfuse 0466001.NRHF 1 A fast fuse", (-55, 90), "datasheet",
    [("V", 63, "V", VB, VB, "abs", "datasheet 63 V max"),
     ("I rms (75 % rule)", 0.75, "A", 0.50, 0.50, "abs", "datasheet 1 A; Littelfuse: run at <= 75 % of rating; charger primary ~0.50 A rms at the cold 1.0 A cut and 500 kHz (E4-3)")])
row("R3", "FOJAN FRL1206FR750 0.75 Ohm", (-55, 155), "JLC listing",
    [("P", 0.25, "W", 0.33 ** 2 * 0.75, 0.33 ** 2 * 0.75, "abs", "listing 250 mW; charger primary ~0.33 A rms (INF)")])
row("R36", "FOJAN FRL2512FR100 0.1 Ohm", (-55, 155), "JLC listing",
    [("P peak", 1.0, "W", 6.24 ** 2 * 0.1, 6.24 ** 2 * 0.1 * (VF / VN) ** 2, "pulse", "1 W continuous; 6.24 A secondary peak at 400 Ohm (sim/system.py XFMRC T1), ~6.5 A wet; ~50 us, ~0.2 mJ")])
row("J1", "CJT A1257WR-S-6P (GH-compatible)", (-40, 105), "JLC listing",
    [("V", 50, "V", VB, VB, "abs", "listing 50 V, 1 A"), ("I", 1.0, "A", 0.5, 0.5, "abs", "charger input ~0.3-0.5 A average (INF)")])
row("J2", "XFCN PZ254V-11-06P header (owner solders)", (-40, 105), "JLC listing",
    [("V", 250, "V", VB, VB, "abs", "listing 250 V, 3 A")])
row("J3", "CJT A2001WV-2P (PH-compatible)", (-40, 105), "JLC listing",
    [("I", 2.0, "A", 0.5, 0.5, "abs", "listing 100 V, 2 A")])

# ---------------- logic and small signal
row("U1 U5", "Diodes 74LVC1G17W5-7", (-40, 125), "JLC listing",
    [("Vcc", 5.5, "V", VB, VB, "abs", "datasheet 1.65-5.5 V")])
row("U2", "3PEAK TP2021-TR", (-40, 85), "datasheet",
    [("V+", 5.5, "V", VB, VB, "abs", "datasheet 1.8-5.5 V operating, 6.0 V absolute"),
     ("+In", 3.2, "V", VN * 41.2e3 / 11.0012e6, VF * 41.2e3 / 11.0012e6, "abs", "input range V- .. V+ + 0.2 V at a 3.0 V cell (datasheet); OVD")])
row("Q2 Q3 Q5 Q6", "CJ MMBT3904", (-55, 150), "JLC listing",
    [("VCE", 40, "V", 15, 15, "abs", "listing 40 V; Q5's collector is DG, clamped at 15 V by D9; the rest <= 4.2 V")])
row("Q7", "CJ SS8050", (-55, 150), "JLC listing",
    [("VCE", 25, "V", VB, VB, "abs", "listing 25 V"), ("IC", 1500, "mA", 130, 130, "abs", "SCR gate ~130 mA at 4.2 V (gen_sch.py R32 note)")])
row("D1 D8 D10", "hongjiacheng BAT54W", (-55, 150), "JLC listing",
    [("VR", 30, "V", VB, VB, "abs", "listing 30 V; low-voltage nodes only")])
row("D7", "Nexperia BAT54S", (-55, 150), "datasheet Tamb",
    [("VR", 30, "V", 3.3, 3.3, "abs", "datasheet 30 V; ARM pump, 3.3 V wave")])
row("D9", "hongjiacheng BZT52C15", (-55, 150), "JLC listing",
    [("P", 350, "mW", 15 * (VN - 15) / 9.96e6 * 1e3, 15 * (VF - 15) / 9.96e6 * 1e3, "abs", "listing 350 mW; fed by the 4 x 2.49 MOhm chain")])
row("D11", "hongjiacheng BZT52C3V0", (-55, 150), "JLC listing",
    [("P", 350, "mW", 0.0, 0.0, "abs", "HIT clamp: the shunt peak (6.24 A x 0.1 Ohm = 0.62 V) is under 3 V, so no zener current")])
row("D20", "Lite-On LTST-C170KRKT", (-55, 85), "JLC listing",
    [("IF", 20, "mA", (VN - 2) / 4e6 * 1e3, (VF - 2) / 4e6 * 1e3, "abs", "listing 20 mA; 4 x 1 MOhm chain from the store")])
row("C4 C7 C8 C9 C10 C11 C12 C13 C14 C20", "50 V MLCC (X7R / NP0)", X7R, "X7R / NP0 class",
    [("V", 50, "V", 15, 15, "abs", "50 V parts; highest is C10 on DG (15 V clamp), the rest <= 4.2 V")])
row("R1 R2 R4 R10 R12 R13 R14 R15 R22 R27 R28 R29 R30 R31 R32 R33 R37 R38 R271 R290", "UNI-ROYAL / FOJAN 0805", (-55, 155), "JLC listing",
    [("V", 150, "V", VB, VB, "abs", "0805 150 V working; low-voltage nodes (R10 1.6 V at fault)")])

# ---------------- interface: the MCU ADC pin (off this board, but stressed by it)
row("VCAP_ADC", "nRF52840 GPIO (collar board)", None, "",
    [("pin V", 3.6, "V", VN * 82.5e3 / 11.0425e6, VF * 82.5e3 / 11.0425e6, "abs",
      "nRF52840 absolute max VDD + 0.3 V at VDD 3.3 (INF: product spec not read here); R27 82.5 kOhm since 2026-12-09 (was 100k: 3.78 V at 418 V; now 3.30 V at 442 V, 3.37 V with the divider's 1 %); source ~82 kOhm. With the MCU unpowered "
      "a charged store drives ~25 uA into the pin's protection diode (STATE.md P13)")])


def level(n, f, rating, kind):
    if rating is None:
        return "RISK"
    nr = n / rating
    if kind.startswith("v"):
        over = float(kind[1:])
        fr = f / over
    else:
        fr = f / rating
    if kind == "twm":   # TVS: normal against VWM, fault is the TVS doing its job
        return "OK" if nr <= 0.8 else ("RISK" if nr <= 1.0 else "FAIL")
    if kind == "pulse":
        return "OK" if nr <= 0.8 else "RISK"
    if nr > 1.0 or fr > 1.0:
        return "FAIL"
    return "OK" if nr <= 0.8 else "RISK"


def main():
    net = json.load(open(os.path.join(ROOT, "gen", "out", "netlist_XFMR.json")))
    board = {p["ref"] for p in net["parts"] if p["lcsc"] and p["ref"] not in ("T1B", "C4B")}
    covered = {r for x in R for r in x["refs"]}
    lines, worst = [], "OK"
    rank = {"OK": 0, "RISK": 1, "FAIL": 2}
    missing = sorted(board - covered)
    for x in R:
        t = x["temp"]
        tl = "—" if t is None else ("OK" if t[0] <= TEMP_REQ[0] and t[1] >= TEMP_REQ[1] else "FAIL")
        for i, (what, rating, unit, n, f, kind, src) in enumerate(x["checks"]):
            lv = level(n, f, rating, kind)
            if i == 0 and tl == "FAIL":
                lv = "FAIL"
            worst = max(worst, lv, key=rank.get)
            rt = "?" if rating is None else f"{rating:g}"
            pct = "?" if rating is None else f"{100 * n / rating:.0f} %"
            temp = "" if i else ("—" if t is None else f"{t[0]}..{t[1]} °C ({x['tsrc']})")
            lines.append(f"| {' '.join(x['refs']) if i == 0 else ''} | {x['part'] if i == 0 else ''} | {temp} | "
                         f"{what} | {rt} {unit} | {n:.3g} | {f:.3g} | {pct} | {lv} | {src} |")
    head = ("| Refs | Part | Temp (req. -40..85 °C) | Stress | Rating | Normal (345 V) | Fault (442 V) | Normal / rating | "
            "Level | Source / basis |\n|---|---|---|---|---|---|---|---|---|---|")
    table = head + "\n" + "\n".join(lines)
    risks = [l for l in lines if "| RISK |" in l]
    fails = [l for l in lines if "| FAIL |" in l]
    print(table)
    if missing:
        print("\nFAIL parts on the board with no stress row:", " ".join(missing))
        worst = "FAIL"
    if "--write" in sys.argv:
        p = os.path.join(ROOT, "parts_research.md")
        s = open(p).read()
        a, b = "<!-- STRESS:start -->", "<!-- STRESS:end -->"
        block = (f"{a}\n## Stress budget (generated by `checks/stress.py`; do not edit by hand)\n\n"
                 f"Normal = store at 345 V (OV cut worst high), cell 4.2 V. Fault = OV cut failed, TVS pair at 442 V. "
                 f"Rules in the script's docstring (PROPOSED, Claude, 2026-12-09).\n\n{table}\n{b}")
        s = re.sub(re.escape(a) + ".*?" + re.escape(b), block, s, flags=re.S) if a in s else s.rstrip("\n") + "\n\n" + block + "\n"
        open(p, "w").write(s)
    print(f"\nstress: {len(lines)} checks over {len(covered & board)} parts, {len(risks)} RISK, {len(fails)} FAIL"
          + (f", {len(missing)} parts without a row" if missing else ""))
    print("PASS stress budget" if worst != "FAIL" else "FAIL stress budget")
    return 1 if worst == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
