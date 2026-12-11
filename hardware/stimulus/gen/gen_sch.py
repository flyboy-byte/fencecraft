#!/usr/bin/env python3
"""Pulse stage schematic as code: every part, pin and net, with the reason for each value (BLOCKS.md B1-B11).

One board, two output stages by fitting (owner, #116 i):
  MARX  opto-triggered 10-stage Marx (BLOCKS.md B9, sim/marx_trigger.py A2); C_STORE not fitted, the stack is the store.
  XFMR  C_STORE 6.8 uF + an off-board output transformer on 4 pads (a fence-energiser part or hand-wound; #116 j: no
        custom-winding dependency); Marx stages 2-10 not fitted.
  DIRECT 3.3 uF store, electrode 1 on the store, low-side SCR: no step-up (stint 1, 2026-12-08).
  HYBRID kV trigger coil breaks the hair, the 3.3 uF store delivers through two 8 kV diode strings (stint 2, 2026-12-08).
  SPLIT  +-312 V on two flash chargers, 1:20 transformer, floating opto-triggered SCR (stint 3; owner reversed 600 V).
  CW     9-stage ladder off the flyback secondary, 10-SCR opto-fired output string (stint 4).
Shared: B1 interface, B2 charger, B3 OV cut + TVS, B4 ARM detect, B5 dump, B6 VCAP sense, B7 FIRE one-shot, B8 output
SCR, B11 delivery sense.

Status: PROPOSED (Claude) 2026-12-08, first pass. Pin numbers marked PINCHK are from memory of the part family and must
be checked against the datasheet before layout (they are listed by the self-check). Pins without PINCHK were checked
against the EasyEDA symbol for that LCSC part (jlc_get_pinout, 2026-12-08); the first check found the BT151 gate and
anode swapped on all 10 SCRs. LCSC numbers are filled only where
the part was looked up this session; the rest are "" (a BOM pass fills them).

Usage: python3 gen/gen_sch.py   -> gen/out/netlist_<variant>.json, gen/out/bom_<variant>.csv, a self-check (exit 1 on error)
"""
import csv, json, os, sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
FP = {  # KiCad 10 standard library footprints (checked to exist 2026-12-08) or CUSTOM:<what>
    "0805": "Resistor_SMD:R_0805_2012Metric", "1206": "Resistor_SMD:R_1206_3216Metric",
    "2512": "Resistor_SMD:R_2512_6332Metric", "C0805": "Capacitor_SMD:C_0805_2012Metric",
    "C1206": "Capacitor_SMD:C_1206_3216Metric", "F1206": "Fuse:Fuse_1206_3216Metric", "SOT23": "Package_TO_SOT_SMD:SOT-23", "2512L": "fencecraft:R_2512_FOJAN_L",
    "SOT235": "Package_TO_SOT_SMD:SOT-23-5", "SOT236": "Package_TO_SOT_SMD:SOT-23-6", "DPAK": "Package_TO_SOT_SMD:TO-252-2",
    "SMA": "Diode_SMD:D_SMA", "SMC": "Diode_SMD:D_SMC", "SMB": "Diode_SMD:D_SMB", "SOD123": "Diode_SMD:D_SOD-123",
    "ELEC10": "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm", "ELEC8": "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm", "POLY": "Capacitor_SMD:CP_Elec_6.3x7.7", "ELECSMD63": "Capacitor_SMD:CP_Elec_6.3x9.9",
    "FILM10": "Capacitor_THT:C_Rect_L13.0mm_W6.0mm_P10.00mm_FKS3_FKP3_MKS4",
    "FILM27": "Capacitor_THT:C_Rect_L31.5mm_W17.0mm_P27.50mm_MKS4",   # JURCC F4 case 31 x 16.5 x 28 mm (datasheet)
    "FILM22": "Capacitor_THT:C_Rect_L26.5mm_W11.5mm_P22.50mm_MKS4",   # JURCC E7 case 24.5 x 12 x 22.5 mm: body 0.5 mm wider than the outline, courtyard covers it
    "OPTO": "Package_DIP:SMDIP-6_W9.53mm_Clearance8mm", "GH6": "Connector_JST:JST_GH_SM06B-GHS-TB_1x06-1MP_P1.25mm_Horizontal",
    "IHLP2525": "Inductor_SMD:L_Vishay_IHLP-2525", "OPTO4": "fencecraft:OPTO_SMD4_LS10.3",
    "ATB": "fencecraft:TDK_ATB3225", "XR8": "fencecraft:XR6014D_SMD8", "PAD4": "fencecraft:HV_Wire_4pad_P10mm", "PAD3": "fencecraft:HV_Wire_3pad_P10mm", "PAD1": "fencecraft:HV_Wire_Pad",
    "HDR6": "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", "PH2": "Connector_JST:JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical",
    "LED0805": "LED_SMD:LED_0805_2012Metric",
}
PARTS = []   # (ref, value, fp, lcsc, {pin: net}, block, why, variants, pinchk)


VARIANTS = ("MARX", "XFMR", "DIRECT", "HYBRID", "SPLIT", "CW", "MARXE")


def P(ref, value, fp, pins, block, why, lcsc="", variants=VARIANTS, pinchk=False, dnf=False):
    """dnf: footprint on the board and in the netlist, not in the BOM (an option fitted by hand)."""
    lcsc = lcsc or GENERIC.get((value.split(" (")[0], fp), "")
    PARTS.append(dict(ref=ref, value=value, fp=FP[fp], lcsc=lcsc, pins=pins, block=block, why=why,
                      variants=list(variants), pinchk=pinchk, dnf=dnf))


# Generic parts: one LCSC number per (value, footprint), looked up with jlc_search 2026-12-08 (snapshot stock in the
# comment). Basic = no JLC loading fee. Picked: basic/preferred first, then the deepest stock with the rating the part needs.
GENERIC = {
    ("0", "2512"): "C2907567",           # FOJAN 0R 1 W, 273k; HV polarity/variant links
    ("0.1 1%", "2512"): "C2960832",      # FOJAN 100 mR 1 W 1 %, 500 V rated, 61k; HIT shunt
    ("0.75 1%", "1206"): "C2907360",     # FOJAN 750 mR 1 %, 100k; charger cut sense
    ("1.1M", "1206"): "C3013238",        # FOJAN 1 %, 200 V, 29k; CW sharing halves (~174 V each), SPLIT bleed (104 V each)
    ("2.49M", "1206"): "C2999533",       # FOJAN 1 %, 200 V, 19k; dump gate feed (4 in series, <= ~85 V each)
    ("2.74M 1%", "1206"): "C488718",     # YAGEO 1 %, 200 V, 5k; OV and VCAP divider tops (4 in series)
    ("1k", "1206"): "C4410",             # UNI-ROYAL basic
    ("10k", "1206"): "C17902",           # UNI-ROYAL basic
    ("22k", "1206"): "C2907375",         # FOJAN 1 %, 337k; RCD clamp bleed
    ("1k 1W", "2512"): "C54315",         # UNI-ROYAL 1 W 1 %, 200 V, 43k; Marx charge-link halves (<= 156 V each)
    ("100", "0805"): "C17408", ("100k", "0805"): "C149504", ("100k 1%", "0805"): "C149504", ("10k", "0805"): "C17414",
    ("1M", "0805"): "C17514", ("1k", "0805"): "C17513", ("2.2k", "0805"): "C17520", ("22", "0805"): "C17561",
    ("220k", "0805"): "C17556", ("4.7", "0805"): "C17675", ("47", "0805"): "C17714", ("47k", "0805"): "C17713",   # all UNI-ROYAL basic 1 %, 150 V
    ("41.2k 1%", "0805"): "C2933440", ("42.2k 1%", "0805"): "C2999591", ("33k", "0805"): "C17633", ("470", "0805"): "C17710", ("68", "0805"): "C17802",   # UNI-ROYAL preferred; opto LEDs    # FOJAN 1 %, 22k
    ("100nF", "C0805"): "C49678", ("10nF", "C0805"): "C1710", ("1nF", "C0805"): "C46653", ("1uF", "C0805"): "C28323",   # basic X7R 50 V: low-voltage nodes only
    ("1nF C0G", "C0805"): "C62774", ("1.8nF C0G", "C0805"): "C105923",       # 1 nF: Yageo NP0 50 V, 619k (Samsung C1791 went EOL, Mouser 2026-12-08)
    ("22nF 100V", "C0805"): "C107137",   # YAGEO X7R 100 V, 79k; clamp cap
    ("22uF 16V X5R", "C0805"): "C45783", # Samsung 22 uF 25 V X5R basic (better than the 16 V asked); loses capacitance at 3.7 V bias
    ("220uF 6.3V polymer", "POLY"): "C46550458",   # jieerrui 220 uF 10 V polymer, 6.3 x 7.7, 28 mR, -55..105 C, 66k
    ("0.15uF 630V film", "FILM10"): "C47279082",   # JURCC PP 630 V P10, 900 in stock (18 per CW board: 50 boards)
    ("47nF 630V film", "FILM10"): "C47279025",     # JURCC PP 1 kV P10, 1.4k
    ("US1M", "SMA"): "C412437",          # MDD basic, 1 kV 1 A, 30 A surge, 1.5M
    ("BAT54", "SOD123"): "C7502705",     # BAT54W preferred, 102k
    ("BZT52C15", "SOD123"): "C19077412", ("BZT52C3V0", "SOD123"): "C19077395",   # hongjiacheng preferred
    ("MMBT3904", "SOT23"): "C20526",     # basic, 3.6M
    ("JST GH 6p", "GH6"): "C225129",  # CJT A1257WR-S-6P, GH-compatible right angle, -40..105 C, 5.1k (2026-12-09, P8). Was JST SM06B-GHS-TB C133065 (-25 C). Same land pattern as the KiCad SM06B footprint (signal pads identical; MP pads 0.1 mm further out on CJT's, inside its pad)
}


def R(ref, value, a, b, block, why, fp="0805", **k): P(ref, value, fp, {"1": a, "2": b}, block, why, **k)
def C(ref, value, a, b, block, why, fp="C0805", **k): P(ref, value, fp, {"1": a, "2": b}, block, why, **k)
def D(ref, value, anode, cathode, block, why, fp="SOD123", **k):   # pin 1 = cathode on KiCad diode footprints
    P(ref, value + " (K=1)", fp, {"1": cathode, "2": anode}, block, why, **k)
def NPN(ref, b, e, c, block, why, **k): P(ref, "MMBT3904", "SOT23", {"1": b, "2": e, "3": c}, block, why, **k)


# ---- B1 interface
P("J1", "JST GH 6p", "GH6", {"1": "VBAT", "2": "GND", "3": "ARM", "4": "FIRE", "5": "VCAP_ADC", "6": "HIT", "MP": "GND"},
  "B1", "to the collar MCU board; pins per pinmap.csv")
# Bench board additions (2026-12-08, owner: "just make the pulse board"; PROPOSED, Claude): A only.
P("J2", "header 1x6 2.54", "HDR6", {"1": "VBAT", "2": "GND", "3": "ARM", "4": "FIRE", "5": "VCAP_ADC", "6": "HIT"}, "B1",
  "bench: same pins as J1 on 2.54 mm for jumper wires and multimeter probes; owner solders", lcsc="C492405", variants=("XFMR",))
P("J3", "JST PH 2p", "PH2", {"1": "VBAT", "2": "GND"}, "B1",
  "bench: one Li-ion cell straight in (pin 1 +). Only one battery at a time: not both this and the collar's VBAT on J1/J2. CJT A2001WV-2P, PH-compatible, -40..105 C (2026-12-09, P8; was JST B2B-PH-K C131337, -25 C)",
  lcsc="C48580004", variants=("XFMR",))
P("F1", "1A fast fuse", "F1206", {"1": "VBAT", "2": "VBAT_T1"}, "B1",
  "charger branch fuse (E4-1, owner 2026-12-09 \"Add a ~1 A fuse\"): a shorted Q1 would put T1 + R3 across the cell (~2.8 A, ~6 W in R3) "
  "with nothing to stop it; the cut works by turning Q1 off. Littelfuse 0466001.NRHF: 1 A, 0.075 ohm cold, opens <= 5 s at 200 %, "
  "<= 0.2 s at 300 %, I2t 0.0423, -55..90 C (datasheet). After C3 so the plug-in inrush into C3 doesn't age it; C1/C2's inrush is ~5 % of its I2t",
  lcsc="C151135")
C("C1", "22uF 16V X5R", "VBAT_T1", "GND", "B1", "flyback primary current loop, close to T1 (after F1)")
C("C2", "22uF 16V X5R", "VBAT_T1", "GND", "B1", "second; ESR shared")
P("C3", "220uF 6.3V polymer", "POLY", {"1": "VBAT", "2": "GND"}, "B1", "bulk: ~1 A pulses without browning out the MCU")
# ---- B2 charger (sim/charger.py)
C("C4", "1nF C0G", "ARM", "ACIN", "B2", "AC coupling: a held ARM level gives no switching; sets the longest on-time with R1")
R("R1", "2.2k", "ACIN", "GND", "B2", "AC coupling tau 2.2 us")
D("D1", "BAT54", "GND", "ACIN", "B2", "DC restore: keeps peak current from falling at high ARM frequency")
P("U1", "74LVC1G17", "SOT235", {"1": "NC_U1", "2": "ACIN", "3": "GND", "4": "GBUF", "5": "VBAT"}, "B2",
  "Schmitt buffer on VBAT: full VBAT gate drive", lcsc="C151394")
R("R2", "4.7", "GBUF", "GATE", "B2", "gate resistor")
P("Q1", "AO3422 55V", "SOT23", {"1": "GATE", "2": "SRC", "3": "DRAIN"}, "B2", "flyback switch; Vds <= 37 V in sim. AOS AO3422 (2026-12-11, owner; Codex CP3): RDS(on) 200 mOhm max at Vgs 2.5 V, so it switches from a 3.0 V cell with R3's 0.6 V under its source. Was HL2310A, specified only at 4.5/10 V",
  lcsc="C37130")
R("R3", "0.75 1%", "SRC", "GND", "B2", "current sense: NPN at ~0.6 V -> ~0.8 A cut (sim/charger.py)", fp="1206")
R("R4", "22", "SRC", "QB", "B2", "base resistor of the cut")
NPN("Q2", "QB", "GND", "ACIN", "B2", "peak-current cut: pulls the buffer input low at ~0.8 A")
P("T1", "TDK ATB322524-0110", "ATB", {"1": "VBAT_T1", "4": "DRAIN", "2": "SA", "3": "SB"}, "B2",
  "1:10.2 flash transformer; primary 1-4, secondary 2-3 (datasheet circuit diagram); NRND at Mouser, fallback Coilcraft DA2032 (#116 j)",
  lcsc="C249001")
# Secondary polarity is not on the datasheet (no dots): both orientations on 2512 links, one pair fitted, confirmed on the first board.
# Second source (2026-12-08, options/README.md shared front end): XR6014D-S251018, not fitted; fit it and C4B instead of T1
# and the R200-R203 links. Dots on its sheet: primary start 8, secondary start 4 -> 8 to VBAT, 4 to GND (flyback). Its
# 14.5 uH primary needs the longer on-time: C4 + C4B = 2.8 nF (sim: 2.7 nF passes, charger.py run 2026-12-08).
P("T1B", "XR6014D-S251018", "XR8", {"8": "VBAT_T1", "5": "DRAIN", "4": "GND", "1": "SEC", "2": "NC_T1B2", "3": "NC_T1B3", "6": "NC_T1B6", "7": "NC_T1B7"}, "B2",
  "second-source charger transformer 14.5 uH 1:10; saturation current and temperature range not on its sheet", lcsc="C52766632", dnf=True)
C("C4B", "1.8nF C0G", "ARM", "ACIN", "B2", "fitted only with T1B: longer on-time for its 14.5 uH primary", dnf=True)
R("R200", "0", "SA", "GND", "B2", "secondary polarity option A (fitted): pin 2 to GND", fp="2512")
R("R201", "0", "SB", "SEC", "B2", "secondary polarity option A (fitted): pin 3 to the rectifier", fp="2512")
R("R202", "0", "SA", "SEC", "B2", "secondary polarity option B (not fitted)", fp="2512", dnf=True)
R("R203", "0", "SB", "GND", "B2", "secondary polarity option B (not fitted)", fp="2512", dnf=True)
D("D2", "US1M", "DRAIN", "CLP", "B2", "drain clamp diode", fp="SMA")
C("C5", "22nF 100V", "CLP", "VBAT_T1", "B2", "clamp cap")
R("R5", "22k", "CLP", "VBAT_T1", "B2", "clamp: 22k so it takes the leakage spike, not the flyback (sim/charger.py)", fp="1206")
D("D3", "US1M", "SEC", "HV", "B2", "HV rectifier, 1 kV (CW: the ladder rectifies)", fp="SMA",
  variants=("MARX", "XFMR", "DIRECT", "HYBRID", "SPLIT"))
# ---- B3 storage and ceiling
P("C6", "10uF 500V PP film", "FILM27", {"1": "HV", "2": "GND"}, "B3", "store 1 of 2. C6 + C6B = 15 uF (owner 2026-12-10, #121: both pulse-rated, in stock; was 10 + 6.8 = 16.8 uF): 0.73 J at 312 V, 0.82 J at the 330 V OV cut, 0.89 J at the 345 V worst cut, 0.98 J with +10 % tolerance (under 1 J stored, #113). Film, not electrolytic (ESR cuts the transformer's output 58-90 %, BLOCKS.md B9). KNSCHA MPD106K2HFSKN5V8P0, 27.5 mm pitch, 31 x 15 x 24.5 mm, -40..105 C, peak current C x 65 V/us = 650 A (KNSCHA datasheet, C55250713). Not reflow-safe (hand/wave solder)",
  lcsc="C55250713", variants=("XFMR",))
P("C6B", "5uF 600V PP film", "FILM27", {"1": "HV", "2": "GND"}, "B3", "store 2 of 2 (see C6): KNSCHA MPD505K1UFEKN5V8P0, 27.5 mm pitch, 32 x 20 x 11 mm, -40..105 C, peak current C x 65 V/us = 325 A (KNSCHA datasheet, C55250715); 1512 in stock. Replaced JURCC 6.8 uF C47279143 (no pulse rating, 28 mm tall; owner 2026-12-10, #121)",
  lcsc="C55250715", variants=("XFMR",))
D("D4", "S5MC", "GND", "HV", "B3", "reverse clamp: the store can't go negative, so after the pulse the primary current freewheels through D4 and Q8. Sim (E7-1, XFMRC, 2026-12-09): 188 A peak at 400 ohm, 262 A at 25 ohm, and with open electrodes 28 A for ~24 ms (3.7 A2s, the US1M's whole 30 A surge rating). S5MC (owner 2026-12-09, \"Swap to S5MC\"): 1 kV, 5 A, 150 A surge (~93 A2s), -55..150 C (hongjiacheng datasheet). Slow recovery is fine: the current decays to zero, it is never commutated", fp="SMC", lcsc="C18199106")
D("D5", "SMBJ180A", "TVM", "HV", "B3", "TVS backup, 2 x VBR 200-221 V = 400-442 V; above the 345 V worst-case cut (each holds <= 172.5 V of its 180 V stand-off). Ruilon C28657 (hongjiacheng C41376103 has no EasyEDA footprint for the rotation check). Was SMBJ170A (C78411) until the cut was raised (owner, 2026-12-09)", fp="SMB", lcsc="C28657")
D("D6", "SMBJ180A", "GND", "TVM", "B3", "second TVS in series", fp="SMB", lcsc="C28657")
for i, (a, b) in enumerate([("HV", "OV1"), ("OV1", "OV2"), ("OV2", "OV3"), ("OV3", "OVD")]):
    R(f"R{6+i}", "2.74M 1%", a, b, "B3", "OV divider top, 4 x 1206 (each <= ~85 V)", fp="1206")
R("R10", "41.2k 0.1%", "OVD", "GND", "B3", "OV divider bottom: cut at 333 V nominal (1.248 V ref), 322-345 V worst case (ref +-2.2 % incl. drift, offset, chain 1 %, this 0.1 %), so the 312 V firmware target always fits (STATE.md P12; owner chose raising the cut, 2026-12-09). 1.10 J at 345 V with 16.8 uF +10 %. Was 42.2k 1 %: 311-340 V", lcsc="C153308")
# OV cut on VBAT (parts stage P1/P2, owner "Apply all" 2026-12-09): was TLV7031 on CHG_FAST + LM4041 biased from CHG_FAST
# through 47k; the real ARM pump gives CHG_FAST ~1-1.7 V (sim/pump_chgf.cir), under both parts' minimum, so the cut never worked.
P("U2", "TP2021", "SOT236", {"1": "OVOUT", "2": "GND", "3": "OVD", "4": "VREF", "5": "VREF", "6": "VBAT"}, "B3",
  "OV comparator with its own 1.248 V reference (1.230-1.265 V), on VBAT: 0.39 uA typ, 1.8-5.5 V, -40..85 C (3PEAK datasheet; "
  "pins 1 Out, 2 V-, 3 +In, 4 -In, 5 Ref, 6 V+; Ref tied to -In). EasyEDA names pin 4 GND: wrong, the datasheet says -In", lcsc="C126712")
C("C20", "100nF", "VBAT", "GND", "B3", "U2 supply bypass, as close as the layout allows (3PEAK datasheet, application notes)")
R("R12", "10k", "OVOUT", "QOVB", "B3", "OV transistor base")
NPN("Q3", "QOVB", "GND", "ACIN", "B3", "OV cut: comparator high -> buffer input low -> no switching")
# ---- B4 ARM detect
R("R13", "1k", "ARM", "PMA", "B4", "limits the pump's load on the MCU pin")
C("C7", "100nF", "PMA", "PMP", "B4", "charge pump coupling")
P("D7", "BAT54S", "SOT23", {"1": "GND", "3": "PMP", "2": "CHGF"}, "B4", "pump doubler -> CHG_FAST (1 A, 2 K, 3 common; Nexperia symbol. The cheaper C7420333 symbol reads as common-anode: not used)", lcsc="C47546")
C("C8", "10nF", "CHGF", "GND", "B4", "CHG_FAST tau ~1 ms with R14 (was 100nF/10k: a tenth of the load on the pump, P2-P3 fix 2026-12-09)")
R("R14", "100k", "CHGF", "GND", "B4", "CHG_FAST bleed")
D("D8", "BAT54", "CHGF", "CHGS", "B4", "into CHG_SLOW")
C("C9", "1uF", "CHGS", "GND", "B4", "CHG_SLOW tau ~0.22 s with R15")
R("R15", "220k", "CHGS", "GND", "B4", "CHG_SLOW bleed")
# ---- B5 dump
NOT_E = tuple(v for v in VARIANTS if v != "MARXE")
R("R16", "10k 2W", "HV", "DM1", "B5", "dump resistor 1 of 2: 170 V at 340 V, 209 V at the 418 V fault ceiling. UNI-ROYAL HP12: 300 V working, 500 V overload (P5, 2026-12-09; was FOJAN FRP2512, 200 V)", fp="2512", lcsc="C2765765", variants=NOT_E)
R("R17", "10k 2W", "DM1", "DMPD", "B5", "dump resistor 2 of 2 (as R16)", fp="2512", lcsc="C2765765", variants=NOT_E)
# MARXE (22 uF, ~1 J): 3 x 2.2k keeps the dump tau ~0.15 s (6.8 uF x 20k = 0.14 s); each <= 104 V and ~0.36 J per dump,
# ~5 W for ~0.1 s against a 2 W pulse-rated part (TE CRGP, 500 V). sim/system.py --variant MARXE, 2026-12-08.
for i, (a, b) in enumerate([("HV", "DM1"), ("DM1", "DM2"), ("DM2", "DMPD")]):
    R(f"R16{'ABC'[i]}", "2.2k 2W", a, b, "B5", "MARXE dump resistor, pulse-rated", fp="2512", lcsc="C2075262", variants=("MARXE",))
P("Q4", "BSS127S 600V", "SOT23", {"1": "DG", "2": "GND", "3": "DMPD"}, "B5", "dump FET, self-biased", lcsc="C154890")
for i, (a, b) in enumerate([("HV", "GF1"), ("GF1", "GF2"), ("GF2", "GF3"), ("GF3", "DG")]):
    R(f"R{18+i}", "2.49M", a, b, "B5", "dump gate feed from the store, 4 x 1206", fp="1206")
D("D9", "BZT52C15", "GND", "DG", "B5", "gate clamp 15 V")
C("C10", "1nF", "DG", "GND", "B5", "gate tau ~10 ms")
R("R22", "100k", "CHGS", "HB", "B5", "hold-off base")
NPN("Q5", "HB", "GND", "DG", "B5", "holds the dump off while CHG_SLOW is up")
# ---- bench: "store charged" lamp, its own chain so it works with the MCU off (also a ~32 s passive bleed of 16.8 uF)
for i, (a, b) in enumerate([("HV", "LC1"), ("LC1", "LC2"), ("LC2", "LC3"), ("LC3", "LEDA")]):
    R(f"R4{i}0", "1M", a, b, "B5", "charged-lamp chain, 4 x 1206 (~78 V each at 312 V), ~78 uA", fp="1206", lcsc="C17927", variants=("XFMR",))
P("D20", "LED red", "LED0805", {"1": "GND", "2": "LEDA"}, "B5", "lit = the store holds charge: don't touch HV (bench safety). Faint at 78 uA: look in shade. Lite-On LTST-C170KRKT, -55..85 C (2026-12-09, P8; was C84256, -30 C)",
  lcsc="C94868", variants=("XFMR",))
# ---- B6 VCAP sense
for i, (a, b) in enumerate([("HV", "VS1"), ("VS1", "VS2"), ("VS2", "VS3"), ("VS3", "VCAP_ADC")]):
    R(f"R{23+i}", "2.74M 1%", a, b, "B6", "VCAP divider top, independent of the OV divider", fp="1206")
R("R27", "82.5k 1%", "VCAP_ADC", "GND", "B6", "store / 133.8: 312 V -> 2.33 V, 442 V (TVS fault ceiling) -> 3.30 V, under the MCU pin limit (P13, owner 2026-12-09; was 100k: 3.78 V at 418 V)", lcsc="C3013228")
C("C11", "100nF", "VCAP_ADC", "GND", "B6", "low source impedance for the ADC")
# ---- B7 FIRE one-shot and interlock
R("R28", "100k", "FIRE", "GND", "B7", "FIRE pull-down (pinmap.csv)")
R("R290", "10k", "FIRE", "FX", "B7", "limits the FIRE edge current so Q6 can hold FT low against it (P3 fix, 2026-12-09: without it FT reached 3.1 V while charging, sim/interlock_fix.cir)")
C("C12", "1nF", "FX", "FT", "B7", "edge coupling: one edge, one pulse; a held level does nothing")
R("R29", "100k", "FT", "GND", "B7", "one-shot tau 100 us (1nF x 100k)")
R("R30", "33k", "CHGF", "IB", "B7", "interlock base: ~25 uA at CHG_FAST 1.57 V (-40 C sim); was 100k")
NPN("Q6", "IB", "GND", "FT", "B7", "interlock: no FIRE while CHG_FAST is up")
# FIRE drive, reworked 2026-12-08 (cold margins, BLOCKS.md B9 depth round 2): the FIRE edge through a Schmitt buffer on
# VBAT gives a clean pulse at battery level (tau 10 nF x 10k; ends when FT falls through the buffer's lower threshold,
# ~1 V: ~120 us, INF from typical thresholds). Before, the SCR gate and opto LEDs hung off an emitter follower whose base
# was the decaying FIRE edge itself.
P("U5", "74LVC1G17", "SOT235", {"1": "NC_U5", "2": "FT", "3": "GND", "4": "LEDG", "5": "VBAT"}, "B7",
  "Schmitt buffer: clean ~120 us FIRE pulse at VBAT level; Q6 still holds FT low while CHG_FAST is up. Diodes Inc 74LVC1G17W5-7 (2026-12-09, P9: was the TECH PUBLIC clone C52098145, image-only datasheet); VT+ 1.50-2.00 V at 3 V, 2.16-2.74 V at 4.5 V (DS35124 p.3)", lcsc="C151394")
R("R31", "470", "LEDG", "FB", "B7", "driver base: ~0.25 mA base at 50 mA (hFE 200) drops ~0.1 V", variants=("MARX", "XFMR", "DIRECT", "HYBRID"))
P("Q7", "SS8050", "SOT23", {"1": "FB", "2": "TRIG", "3": "VBAT"}, "B7",
  "emitter follower for SCR gates: TRIG ~ VBAT - 0.1 - Vbe (pins 1 B, 2 E, 3 C: EasyEDA C2150); 1.5 A part for 2 gates at ~130 mA hot",
  lcsc="C2150", variants=("MARX", "XFMR", "DIRECT", "HYBRID"))
# Opto LED drive (MARX, CW, SPLIT): Q11 switches every opto LED cathode on the same pulse. Why: from TRIG the LEDs got a
# few tens of us at ~10 mA; the MOC3052 (UMW datasheet Fig. 3, 4, scaled) needs 10 mA x 1.25 at -40 C for pulses >= 100 us.
OPTO = ("MARX", "CW", "SPLIT")
P("Q11", "HL2310A", "SOT23", {"1": "LEDG", "2": "GND", "3": "LEDN"}, "B7",
  "low-side switch for all opto LEDs (9 x 44 mA worst case ~0.4 A; 3 A part)", lcsc="C7420347", variants=OPTO)
R("R271", "100k", "LEDG", "GND", "B7", "holds LEDG low when U5 is unpowered")
# ---- B8 output SCR (both variants)
NOSPLIT = ("MARX", "XFMR", "DIRECT", "HYBRID")   # SPLIT (Q10) and CW (QC string) have their own output switches
R("R32", "22", "TRIG", "GO", "B8", "SCR gate: ~60 mA at -40 C / 3.3 V (2 x IGT there, FUXINSEMI Fig. 6 x2.4, scaled: the di/dt test condition), ~130 mA at 4.2 V, 25 C; 0.13 W against PGM 1 W", variants=NOSPLIT)
P("Q8", "BT151D", "DPAK", {"1": "SCRK", "2": "SW", "3": "GO"}, "B8",
  "output SCR: Marx load return / transformer primary switch (pins 1 K, 2 A tab, 3 G: EasyEDA C967628 = KiCad TO-252-2)",
  lcsc="C967628", variants=NOSPLIT)
R("R33", "1k", "GO", "SCRK", "B8", "gate-cathode", variants=NOSPLIT)
C("C13", "10nF", "GO", "SCRK", "B8", "gate dv/dt", variants=NOSPLIT)
R("R34", "0", "SCRK", "RET", "B8", "MARX, DIRECT, HYBRID: SCR cathode through the shunt (load current = SCR current)", fp="2512", variants=("MARX", "DIRECT", "HYBRID"))
R("R35", "2m 1%", "SCRK", "GND", "B8", "XFMR: SCR cathode to ground (primary current is not delivery). Metal-alloy 2 mOhm, not a 0 Ohm jumper: it carries the 207-245 A primary pulse (thick-film jumper max 10 A, STATE.md P14); 0.4 V, ~0.6 mJ per pulse", fp="2512L", lcsc="C7420017", variants=("XFMR",))
# ---- B11 delivery sense
R("R36", "0.1 1%", "RET", "GND", "B11", "shunt: XFMR secondary ~6-6.5 A at 25-400 ohm (sim/out/capability.json; the transformer limits a wet load) -> 0.65 V. The 48 A wet figure was the Marx. Was 0.5 ohm in sim/system.py", fp="2512")
D("D10", "BAT54", "RET", "HPK", "B11", "peak detector")
R("R37", "1k", "HPK", "HIT", "B11", "limits clamp current")
C("C14", "100nF", "HPK", "GND", "B11", "peak hold")
R("R38", "1M", "HPK", "GND", "B11", "hold decay ~0.1 s")
D("D11", "BZT52C3V0", "GND", "HIT", "B11", "keeps HIT under 3.3 V for the MCU ADC")
# ---- electrodes and the two output stages
P("E1", "electrode 1", "PAD1", {"1": "OUT"}, "B9", "HV wire to electrode 1. Not in XFMR/SPLIT: their electrode 1 is ~21-24 kV in open air (sim/xfmr_sat.py), so the transformer's hot lead goes straight to the electrode and never lands on the board", variants=("MARX", "DIRECT", "HYBRID", "CW"))
P("E2", "electrode 2", "PAD1", {"1": "E2"}, "B9", "HV wire to electrode 2")
R("R39", "0", "E2", "SW", "B9", "MARX, DIRECT: electrode 2 is the load return into the output SCR", fp="2512", variants=("MARX", "DIRECT", "HYBRID"))
# DIRECT (stint 1, 2026-12-08): no step-up; electrode 1 on the store, the low-side SCR fires the store through the animal.
P("C15", "3.3uF 450V", "ELEC8", {"1": "HV", "2": "GND"}, "B9-Direct", "0.16 J at 312 V: ~0.14 J into 400 ohm like the transformer (sim/output_compare.py --only DIRECT); Yunxing -40..105 C",
  lcsc="C783491", variants=("DIRECT", "HYBRID"))
P("C18", "3.3uF 500V PP film", "FILM22", {"1": "HV", "2": "GND"}, "B9-Split", "positive store, film for low ESR into the transformer (as C6); JURCC E7 case, 90 in stock",
  lcsc="C47279117", variants=("SPLIT",))
P("L1", "6.8uH 8A", "IHLP2525", {"1": "HV", "2": "HVL"}, "B9-Direct",
  "di/dt limit for Q8: 312 V / ~1 uH wiring would be ~312 A/us against the BT151D's 50 A/us (FUXINSEMI datasheet); 6.8 uH + 1 uH gives ~40 A/us. Peak 6 A at 50 ohm, under Isat 8 A (Vishay IHLP-2525CZ)",
  lcsc="C506575", variants=("DIRECT", "HYBRID"))
R("R204", "0", "HVL", "OUT", "B9-Direct", "electrode 1 on the store through L1", fp="2512", variants=("DIRECT",))
R("R40", "2m 1%", "E2", "GND", "B9", "XFMR: electrode 2 to GND (2 mOhm alloy as R35: carries the delivery pulse, ~6.5 A, against a 0 Ohm jumper's 10 A max; P14); the transformer's S2 returns through the shunt R36 (RET), so shunt current = delivery. Fixed 2026-12-08: S2 and electrode 2 were both on E2, which bypassed the shunt (HIT would read 0); the sim (system.py RLOAD s 0, LSEC shn) had it right", fp="2512", lcsc="C7420017", variants=("XFMR",))
P("T2", "output transformer (off board)", "PAD3", {"P1": "HV", "P2": "SW", "S2": "RET"}, "B9",
  "XFMR: fence-energiser or hand-wound part on wire pads; S2 at the end that swings positive (sim/system.py note)",
  variants=("XFMR",))
P("J4", "GND wire pad", "PAD1", {"1": "GND"}, "B9", "XFMR bench pad (round 1, CL3/CL5): bleed the store from P1 (HV) to here with a resistor; cathode of a swap-in SCR; anode of a swap-in freewheel diode (lift D4 first)", variants=("XFMR",))
P("J5", "SCR gate wire pad", "PAD1", {"1": "GO"}, "B9", "XFMR bench pad (round 1, CL3): gate of a swap-in SCR (anode on P2, cathode on J4; fit 1k + 10nF G-K at the part, R33/C13 stay on Q8's cathode). Not for an IGBT: the ~120 us FIRE pulse would turn one off mid-pulse (round 2 F4). Lift R35 first: Q8's cathode then floats and Q8 can't conduct", variants=("XFMR",))
# SPLIT (stint 3, 2026-12-08; owner reversed 600 V, #116 c, designed for completeness): +-312 V, 624 V across a
# 1:20 transformer. Second ATB on the same NMOS (sim/charger_split.py), its secondary wound the other way.
P("T4", "TDK ATB322524-0110", "ATB", {"1": "VBAT", "4": "DRAIN", "2": "NA", "3": "NB"}, "B9-Split",
  "second flash transformer, primaries in parallel (cut resistor must drop to ~0.43 ohm: sim/charger_split.py)", lcsc="C249001", variants=("SPLIT",))
R("R208", "0", "NA", "GND", "B9-Split", "polarity option A (fitted)", fp="2512", variants=("SPLIT",))
R("R209", "0", "NB", "NSEC", "B9-Split", "polarity option A (fitted)", fp="2512", variants=("SPLIT",))
R("R210", "0", "NA", "NSEC", "B9-Split", "polarity option B", fp="2512", variants=("SPLIT",), dnf=True)
R("R211", "0", "NB", "GND", "B9-Split", "polarity option B", fp="2512", variants=("SPLIT",), dnf=True)
D("D12", "US1M", "NEG", "NSEC", "B9-Split", "negative rectifier", fp="SMA", variants=("SPLIT",))
P("C17", "3.3uF 500V PP film", "FILM22", {"1": "GND", "2": "NEG"}, "B9-Split", "negative store, film (as C18)", lcsc="C47279117", variants=("SPLIT",))
for i, (a, b) in enumerate([("GND", "NB1"), ("NB1", "NB2"), ("NB2", "NEG")]):
    R(f"R{212+i}", "1.1M", a, b, "B9-Split", "negative-rail passive bleed, tau ~11 s (the dump and OV cut below are the active safety; sense on this rail still none)", fp="1206", variants=("SPLIT",))
# SPLIT negative-rail safety (designed 2026-12-08, depth round 3; was a recorded GAP): a dump and an OV cut mirroring
# B5 and B3, referenced to NEG. The hold-off crosses from GND to -312 V through a phototransistor opto.
for i, (a, b) in enumerate([("GND", "NGF1"), ("NGF1", "NGF2"), ("NGF2", "NGF3"), ("NGF3", "NDG")]):
    R(f"R{273+i}", "2.49M", a, b, "B9-Split", "negative dump gate feed from GND (gate pulled above NEG), 4 x 1206", fp="1206", variants=("SPLIT",))
D("D13", "BZT52C15", "NEG", "NDG", "B9-Split", "gate clamp 15 V above NEG", variants=("SPLIT",))
C("C19", "1nF", "NDG", "NEG", "B9-Split", "gate tau ~10 ms, as C10", variants=("SPLIT",))
P("Q12", "BSS127S 600V", "SOT23", {"1": "NDG", "2": "NEG", "3": "NDM"}, "B9-Split",
  "negative dump FET: source at NEG, on unless held off (fail-safe: no battery, no hold-off, dump on)", lcsc="C154890", variants=("SPLIT",))
R("R277", "10k 2W", "NDM", "NDM1", "B9-Split", "negative dump resistor 1 of 2 (as R16)", fp="2512", lcsc="C52033501", variants=("SPLIT",))
R("R278", "10k 2W", "NDM1", "GND", "B9-Split", "negative dump resistor 2 of 2", fp="2512", lcsc="C52033501", variants=("SPLIT",))
P("U7", "PC817C", "OPTO4", {"1": "NHA", "2": "NHK", "3": "NEG", "4": "NDG"}, "B9-Split",
  "negative dump hold-off across the 312 V gap (5 kV rms isolation, CTR >= 200 %, -55..110 C: GOODWORK listing); output only has to sink the ~31 uA gate feed",
  lcsc="C3025164", variants=("SPLIT",))
R("R279", "2.2k", "VBAT", "NHA", "B9-Split", "hold-off LED ~1 mA while charging only (CTR 200 % -> 2 mA sink, 60 x the gate feed)", variants=("SPLIT",))
R("R280", "100k", "CHGS", "NHB", "B9-Split", "hold-off base from CHG_SLOW, as R22", variants=("SPLIT",))
NPN("Q13", "NHB", "GND", "NHK", "B9-Split", "switches the hold-off LED while CHG_SLOW is up", variants=("SPLIT",))
for i, (a, b) in enumerate([("NEG", "NOV1"), ("NOV1", "NOV2"), ("NOV2", "NOV3"), ("NOV3", "NOVD")]):
    R(f"R{281+i}", "2.74M 1%", a, b, "B9-Split", "negative OV divider, 4 x 1206 (as R6-R9)", fp="1206", variants=("SPLIT",))
R("R285", "41.2k 1%", "VREF", "NOVD", "B9-Split", "NOVD = VREF - (VREF - NEG) x 41.2k/11M: crosses 0 V at NEG = -326 V (same cut as + rail)", variants=("SPLIT",))
D("D14", "BAT54", "NOVD", "GND", "B9-Split", "keeps NOVD from going more than ~0.2 V below GND past the threshold (TLV7031 input range)", variants=("SPLIT",))
P("U6", "TLV7031", "SOT235", {"1": "NOVOUT", "2": "GND", "3": "GND", "4": "NOVD", "5": "CHGF"}, "B9-Split",
  "negative OV comparator: IN+ GND, IN- NOVD; high when NEG passes -326 V", lcsc="C2869832", variants=("SPLIT",))
R("R286", "10k", "NOVOUT", "QOVB", "B9-Split", "ORs into the OV cut transistor Q3 with R12 (0.3 mA base with U2 low)", variants=("SPLIT",))
R("R287", "47k", "CHGF", "VREF", "B9-Split", "extra reference bias: the negative divider draws up to 30 uA from VREF", variants=("SPLIT",))
P("T5", "output transformer 1:20 (off board)", "PAD3", {"P1": "HV", "P2": "SP", "S2": "RET"}, "B9-Split",
  "custom 1:20, 30 uH series (sim/output_compare.py --only SPLIT)", variants=("SPLIT",))
P("Q10", "BT151D", "DPAK", {"1": "NEG", "2": "SP", "3": "GS"}, "B9-Split", "SCR between the rails (cathode at -312 V)", lcsc="C967628", variants=("SPLIT",))
R("R215", "1k", "GS", "NEG", "B9-Split", "gate-cathode", variants=("SPLIT",))
R("R216", "1k", "SP", "SA1", "B9-Split", "opto gate feed from the anode", fp="1206", variants=("SPLIT",))
P("U4", "MOC3052SM", "OPTO", {"1": "SL", "2": "LEDN", "3": "NC_U4", "4": "GS", "5": "NC5_U4", "6": "SA1"}, "B9-Split",
  "floating trigger: LED at GND, output at -312 V", lcsc="C3014301", variants=("SPLIT",))
R("R217", "68", "VBAT", "SL", "B9-Split", "opto LED from VBAT: 27 mA cold/low battery, 44 mA at 4.2 V (see U5)", variants=("SPLIT",))
R("R218", "0", "E2", "GND", "B9-Split", "electrode 2 to GND, S2 through the shunt (RET), like XFMR (same fix 2026-12-08)", fp="2512", variants=("SPLIT",))
# CW (stint 4, 2026-12-08): half-wave ladder fed straight from the flyback secondary (~-37..+312 V): ~350 V per stage,
# 9 stages ~3.1 kV (sim/output_compare.py --only CWF). Stage 1's smoothing cap is HV (sense, dump, OV act on it).
# OV: the 330 V cut stops stage 1 at 330 V (top ~2.97 kV, BLOCKS.md depth round 3; raising it needs the TVS raised).
# OPEN for this variant: no dump for stages 2-9 beyond the
# output bleed; the switch string's sharing resistors leak ~0.14 mA DC into the animal while charged (a standing kV
# behind the electrodes is inherent to a ladder).
CWN = 9
prev_o, prev_s = "SEC", "GND"
for k in range(1, CWN + 1):
    o, sk = f"CWO{k}", ("HV" if k == 1 else ("CWTOP" if k == CWN else f"CWS{k}"))
    P(f"CC{k}", "0.15uF 630V film", "FILM10", {"1": prev_o, "2": o}, "B9-CW", "oscillating column", variants=("CW",))
    P(f"CS{k}", "0.15uF 630V film", "FILM10", {"1": prev_s, "2": sk}, "B9-CW", "smoothing column", variants=("CW",))
    D(f"DCA{k}", "US1M", prev_s, o, "B9-CW", "ladder diode (sees ~700 V)", fp="SMA", variants=("CW",))
    D(f"DCB{k}", "US1M", o, sk, "B9-CW", "ladder diode", fp="SMA", variants=("CW",))
    prev_o, prev_s = o, sk
for j in range(1, 11):   # output switch string: 10 x BT151, each blocks ~310 V, each opto-fired from its own anode
    a = "CWTOP" if j == 1 else f"CWN{j-1}"
    k_ = "OUT" if j == 10 else f"CWN{j}"
    P(f"QC{j}", "BT151D", "DPAK", {"1": k_, "2": a, "3": f"CWG{j}"}, "B9-CW", "switch string stage", lcsc="C967628", variants=("CW",))
    R(f"R{219+5*(j-1)}", "1k", f"CWG{j}", k_, "B9-CW", "gate-cathode", variants=("CW",))
    R(f"R{220+5*(j-1)}", "1k", a, f"CWA{j}", "B9-CW", "opto gate feed", fp="1206", variants=("CW",))
    P(f"UC{j}", "MOC3052SM", "OPTO", {"1": f"CWL{j}", "2": "LEDN", "3": f"NC_UC{j}", "4": f"CWG{j}", "5": f"NC5_UC{j}", "6": f"CWA{j}"},
      "B9-CW", "string opto", lcsc="C3014301", variants=("CW",))
    R(f"R{221+5*(j-1)}", "68", "VBAT", f"CWL{j}", "B9-CW", "opto LED from VBAT (see U5)", variants=("CW",))
    R(f"R{222+5*(j-1)}", "1.1M", a, f"CWM{j}", "B9-CW", "static sharing half (GAP: leaks into the animal)", fp="1206", variants=("CW",))
    R(f"R{223+5*(j-1)}", "1.1M", f"CWM{j}", k_, "B9-CW", "static sharing half", fp="1206", variants=("CW",))
R("R270", "0", "E2", "RET", "B9-CW", "return through the shunt", fp="2512", variants=("CW",))
# HYBRID (stint 2, 2026-12-08): a small kV trigger pulse breaks the hair, then the 3.3 uF store delivers through it.
for i in range(8):   # main path: store -> 8 x US1M (8 kV) -> electrode 1; blocks the trigger pulse from the store
    D(f"DH{i+1}", "US1M", "HVL" if i == 0 else f"HM{i}", "OUT" if i == 7 else f"HM{i+1}", "B9-Hybrid",
      "main-path blocking string, 8 x 1 kV (trigger reaches ~5.4 kV into air)", fp="SMA", variants=("HYBRID",))
R("R205", "10k", "HV", "TP", "B9-Hybrid", "charges the trigger cap with the store", fp="1206", variants=("HYBRID",))
P("C16", "47nF 630V film", "FILM10", {"1": "TP", "2": "GND"}, "B9-Hybrid", "trigger energy 2.3 mJ at 312 V", variants=("HYBRID",))
P("T3", "trigger coil 1:20 (off board)", "PAD4", {"P1": "TP", "P2": "TA", "S1": "TS", "S2": "GND"}, "B9-Hybrid",
  "xenon-style trigger coil; no catalog part found 2026-12-08 (source open); sim: Lp 20 uH, k 0.95", variants=("HYBRID",))
P("Q9", "BT151D", "DPAK", {"1": "GND", "2": "TA", "3": "GT"}, "B9-Hybrid", "trigger SCR", lcsc="C967628", variants=("HYBRID",))
R("R206", "22", "TRIG", "GT", "B9-Hybrid", "trigger SCR gate, same pulse as Q8 (sized as R32)", variants=("HYBRID",))
R("R207", "1k", "GT", "GND", "B9-Hybrid", "gate-cathode", variants=("HYBRID",))
for i in range(8):   # trigger path: coil secondary -> 8 x US1M -> electrode 1
    D(f"DT{i+1}", "US1M", "TS" if i == 0 else f"TM{i}", "OUT" if i == 7 else f"TM{i+1}", "B9-Hybrid",
      "trigger-path string, 8 x 1 kV", fp="SMA", variants=("HYBRID",))
# Marx: stage k cap between T_k and B_k (T_1 = HV, B_1 = GND, T_10 = OUT). Charge links 2 x 1k 2512 (200 V parts).
N = 10
T = lambda k: "HV" if k == 1 else ("OUT" if k == N else f"MT{k}")
B = lambda k: "GND" if k == 1 else f"MB{k}"
r = 41
for k in range(1, N + 1):
    P(f"CM{k}", "0.33uF 450V film", "FILM10", {"1": T(k), "2": B(k)}, "B9-Marx",
      "stage cap: 10 x 0.16 J total at 312 V (sim/marx_trigger.py)", lcsc="C47279112", variants=("MARX",))
    if k > 1:
        for top in (True, False):
            a, b = (T(k - 1), T(k)) if top else (B(k - 1), B(k))
            mid = f"{'MTL' if top else 'MBL'}{k}"
            R(f"R{r}", "1k 1W", a, mid, "B9-Marx", "charge link half (2 x 1k: each <= 156 V)", fp="2512", variants=("MARX",)); r += 1
            R(f"R{r}", "1k 1W", mid, b, "B9-Marx", "charge link half", fp="2512", variants=("MARX",)); r += 1
for k in range(1, N):
    g, cath = f"MG{k}", B(k + 1)
    P(f"QM{k}", "BT151D", "DPAK", {"1": cath, "2": T(k), "3": g}, "B9-Marx", f"stage {k} switch", lcsc="C967628", variants=("MARX",))
    R(f"R{r}", "1k", g, cath, "B9-Marx", "gate-cathode", variants=("MARX",)); r += 1
    R(f"R{r}", "1k", T(k), f"MA{k}", "B9-Marx", "opto gate feed from the stage's own anode", fp="1206", variants=("MARX",)); r += 1
    P(f"UM{k}", "MOC3052SM", "OPTO", {"1": f"ML{k}", "2": "LEDN", "3": f"NC_UM{k}", "4": g, "5": f"NC5_UM{k}", "6": f"MA{k}"},
      "B9-Marx", "opto triac: LED at GND, output fires this stage (5 kV rms test isolation; continuous rating to check)",
      lcsc="C3014301", variants=("MARX",))
    R(f"R{r}", "68", "VBAT", f"ML{k}", "B9-Marx", "opto LED from VBAT: 27 mA at 3.3 V and -40 C (VF 1.45 V), 44 mA at 4.2 V (abs max 60 mA)", variants=("MARX",)); r += 1
# MARXE (2026-12-08): the same Marx with SMD electrolytic stages at ~1 J (owner: multipliers should be more compact).
# Every MARX part except the film stage caps is shared; the stage caps below replace them. Why and limits: options/B-marx.md
# (sim/marx_esr.py: delivery ~ R / (R + 10 x ESR); warm ~65-75 % into 400 ohm, a fraction at -40 C per datasheet
# Z(-40)/Z(20) limits of 10-20). 10 x 2.2 uF x 312 V^2 / 2 = 1.07 J stored, which with the shared OV cut (330 V) is
# 1.20 J and on the TVS backup (~420 V) 1.94 J: ABOVE the 1 J stored cap (#113) in those faults. Not resolved here.
for p in PARTS:
    if "MARX" in p["variants"] and not p["ref"].startswith("CM"):
        p["variants"].append("MARXE")
for k in range(1, N + 1):
    P(f"CME{k}", "2.2uF 450V", "ELECSMD63", {"1": T(k), "2": B(k)}, "B9-Marx",
      "stage cap, SMD electrolytic: jieerrui JVL450V2R2M6X10, 6.3 x 10.5 mm, -40..105 C, ESR not listed; reflow-safe",
      lcsc="C53446704", variants=("MARXE",))


def check(variant):
    errs, warn = [], []
    nets = defaultdict(list)
    refs = set()
    for p in PARTS:
        if variant not in p["variants"]: continue
        if p["ref"] in refs: errs.append(f"duplicate ref {p['ref']}")
        refs.add(p["ref"])
        for pin, net in p["pins"].items():
            nets[net].append(f"{p['ref']}.{pin}")
        if p["pinchk"]: warn.append(f"PINCHK {p['ref']} {p['value']}")
        if p["fp"].startswith("fencecraft:"):
            fpf = os.path.join(HERE, "..", "lib", "fencecraft.pretty", p["fp"].split(":")[1] + ".kicad_mod")
            if not os.path.exists(fpf): errs.append(f"{p['ref']}: footprint file missing {fpf}")
    for net, pins in nets.items():
        if net.startswith("NC"):
            if len(pins) != 1: errs.append(f"no-connect net {net} has {len(pins)} pins")
        elif len(pins) < 2:
            errs.append(f"net {net} has one pin only: {pins}")
    extra = {"SPLIT": ("SP", "NEG"), "CW": ("CWTOP",)}.get(variant, ("SW",))
    for must in ("VBAT", "GND", "ARM", "FIRE", "VCAP_ADC", "HIT", "HV", "E2", "CHGF", "CHGS") + (() if variant in ("XFMR", "SPLIT") else ("OUT",)) + extra + (("LEDN",) if variant in OPTO else ("TRIG",)):
        if must not in nets: errs.append(f"net {must} missing")
    return nets, refs, errs, warn


def main():
    os.makedirs(OUT, exist_ok=True)
    bad = False
    for v in VARIANTS:
        nets, refs, errs, warn = check(v)
        parts = [p for p in PARTS if v in p["variants"]]
        json.dump(dict(variant=v, parts=parts, nets={k: sorted(x) for k, x in sorted(nets.items())}),
                  open(os.path.join(OUT, f"netlist_{v}.json"), "w"), indent=1)
        with open(os.path.join(OUT, f"bom_{v}.csv"), "w", newline="") as f:
            w = csv.writer(f); w.writerow(["ref", "value", "footprint", "lcsc", "block", "why"])
            for p in parts:
                if not p["dnf"]: w.writerow([p["ref"], p["value"], p["fp"], p["lcsc"], p["block"], p["why"]])
        print(f"{v}: {len(parts)} parts, {len([n for n in nets if not n.startswith('NC')])} nets, "
              f"{len(errs)} errors, {sum(w.startswith('PINCHK') for w in warn)} pins to check, "
              f"{sum(not p['lcsc'] for p in parts)} without LCSC")
        for e in errs: print("  ERROR", e)
        bad |= bool(errs)
    print("open before layout:", sorted({w for v in VARIANTS for w in check(v)[3]}))
    print("FAIL schematic self-check" if bad else "PASS schematic self-check")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
