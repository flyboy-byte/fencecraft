# Pin check, board A: every multi-pin part against its datasheet

Done 2026-12-09 (round 1, TK4: neither reviewer could check it). Datasheets fetched from the pcbparts mirror
(`https://pcbparts.dev/mcp/datasheet/<LCSC>`) and read page by page; the drawings were looked at, not inferred. Netlist:
`gen/out/netlist_XFMR.json` (from `gen/gen_sch.py`). Result: **every pin matches**.

| Ref | Part (LCSC) | Datasheet pinout (page) | Netlist | Match |
| --- | --- | --- | --- | --- |
| Q8 | BT151D, FUXINSEMI (C967628) | TO-252AB: K1, A2 (tab), G3 (p.1 drawing and circuit diagram) | 1 SCRK, 2 SW, 3 GO | yes |
| Q4 | BSS127S-7, Diodes Inc (C154890) | SOT23 top view: G, S, D = 1, 2, 3 (p.1) | 1 DG, 2 GND, 3 DMPD | yes |
| Q1 | HL2310A, Hongjiacheng (C7420347) | SOT-23: 1 G, 2 S, 3 D (p.1 function diagram) | 1 GATE, 2 SRC, 3 DRAIN | yes |
| Q2 Q3 Q5 Q6 | MMBT3904, CJ (C20526) | 1 base, 2 emitter, 3 collector (p.1) | 1 B-net, 2 GND, 3 C-net | yes |
| Q7 | SS8050, CJ (C2150) | 1 base, 2 emitter, 3 collector (p.1) | 1 FB, 2 TRIG, 3 VBAT (emitter follower) | yes |
| U2 | TP2021-TR, 3PEAK (C126712) | SOT-23-6: 1 Out, 2 V-, 3 +In, 4 -In, 5 Ref, 6 V+ (pin configuration, p.2). EasyEDA names pin 4 GND: wrong | 1 OVOUT, 2 GND, 3 OVD, 4 VREF, 5 VREF, 6 VBAT | yes (2026-12-09; replaces TLV7031 + LM4041 U3, which ran from the ARM pump) |
| U1 U5 | 74LVC1G17W5-7, Diodes Inc (C151394; was TECH PUBLIC C52098145 until 2026-12-09) | SOT25: 1 NC, 2 A, 3 GND, 4 Y, 5 Vcc (Diodes DS35124 p.1; EasyEDA symbol agrees) | 2 in, 3 GND, 4 out, 5 VBAT | yes |
| D7 | BAT54S, Nexperia (C47546) | 1 A1, 2 K2, 3 K1/A2 (table 2, p.2) | 1 GND, 2 CHGF, 3 PMP (pump doubler) | yes |
| T1 | ATB322524-0110, TDK (C249001) | 4 pads; polarity dots per TDK sheet, primary 1-4, secondary 2-3 | 1 VBAT, 4 DRAIN, 2 SA, 3 SB | yes; secondary polarity still set by the R200/R201 (fitted) or R202/R203 links, checked on the bench |
| two-pin diodes | US1M, SMBJ170A, BAT54W, BZT52, LED | pad 1 = cathode on the KiCad footprints; EasyEDA K/C names paired by `checks/jlc_rotation.py` | D(): cathode first | yes (rotation check, pin names) |

Placement rotation for each of these is checked separately by `checks/jlc_rotation.py` (EasyEDA footprint pads paired by
pin name), and must still be looked at in JLC's placement preview (ORDERS.md step 4).
