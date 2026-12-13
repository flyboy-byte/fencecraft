# Sourcing (2026-12-12)

All fitted parts with an LCSC number were checked against JLCPCB's catalog snapshot of 2026-12-12 14:27 UTC
(`jlc_get_parts`): 53 distinct parts, **all found, all in stock, all allowed in Economic assembly**. Re-check live
stock the day of any order (`jlc_stock_check`); nothing is ordered.

**Parts: $6.97 a set at 1-piece prices** (main board + head, 2026-12-12: $5.33 with the US1M strings; $6.61 after
the two CL04-12 and the Nichicon cap; $6.97 after the shrink pass: two 1812 MLCCs for the film, J2/J3 left out). Main board: all SMD, JLC places everything (shrink pass, 2026-12-12). Head: the two
CL04-12 and the wires, by hand. Not on either board: the T3 coil (its leads land on the head).

## The new parts (everything else is v1's BOM, sourced there)
| Ref | Part | LCSC | Stock | $ (1 pc) | Notes |
|---|---|---|---|---|---|
| C15 | FOLLON EFVD450ADA100M10C0, 10 µF 450 V, D10 × 12.5 mm | C22469984 | 1,147 | 0.18 | -40..105 °C, 5,000 h at 105 °C. ESR not listed |
| C15B | Nichicon ULH2W2R2MNL1GS, 2.2 µF 450 V, D8 × 10 mm | C250885 | 1,188 | 0.57 | -40..125 °C, 4,000 h at 125 °C. Replaced the jieerrui D6.3 (C53446704): its footprint's pads sit 2.1 mm apart, under the 2.5 mm HV rule |
| Q8, Q8B, Q9 | FUXINSEMI BT151D, 600 V, 12 A, DPAK | C967628 | 22,342 | 0.20 | v1's SCR; 3 per board |
| DH1, DT1 (head) | YFW CL04-12, 12 kV, 0.5 A, 60 A surge, axial 22 × 7.5 mm (DO-722) | C41382582 | 479 | 0.54 | microwave-oven HV diode; [datasheet](https://pcbparts.dev/mcp/datasheet/C41382582) Rev 2024M1; storage -40..130 °C, operating minimum not stated. Second source: XCH CL04-12 C2982878 (71 in stock). Hand-soldered on the head |
| DU1 | MDD US1M, 1 kV, 1 A, SMA | C412437 | 1.44 M | 0.013 | basic part |
| D30 | hongjiacheng SMBJ150A, VBR 167 V min | C42371745 | 4,598 | 0.05 | preferred part. Second source C123818 (MDD) |
| C16, C16B | Murata GRM43DR72J104KW01L, 100 nF 630 V X7R, 1812 | C23743 | 26,642 | 0.24 | two in parallel; at 170 V ~75 % of nominal (INF, check SimSurfing). Replaced the 150 nF film (JURCC C47279082, through-hole) in the shrink pass |
| R205, R205B | UNI-ROYAL 1 MΩ 1206, 200 V | C17927 | 2.2 M | 0.004 | basic |
| R32U, R33U, C13U | 22 Ω, 1 kΩ, 10 nF 0805 | C17561, C17513, C1710 | millions | | basic |

Stock limits per order (one listing, one day): CL04-12 479 → 239 heads; C15 1,147; C15B 1,188. The scarce part
behind every Fencecraft pulse board is v1's charger transformer, TDK ATB322524 (C249001): 2,621 in stock, **NRND**
(Mouser lifecycle). Also NRND/obsolete per DigiKey: Samsung CL21A226MAQNNNE 22 µF (C45783, 4.2 M in stock). Both
are v1's choices, inherited.

## The trigger coil (T3): the one part JLC doesn't carry
JLC's catalog has no flash trigger coil (searches 2026-12-08 and 2026-12-12, inductors and pulse transformers).
Found elsewhere (web search 2026-12-12):
| Part | Facts found | Where | Status |
|---|---|---|---|
| **MODE 90-150-0** | 170 V in, 4 kV out; Lp 3.81 µH ±15 %, Ls 2.64 mH ±15 % (~1:26); Rp 0.12 Ω, Rs 17.75 Ω. Pinout, size, temperature, insulation not published | [RP Electronics](https://www.rpelectronics.com/90-150-1-trigger-transformer-for-xenon-flash-tube.html) (0 in stock at both stores, "contact us"); [A1 Parts](https://www.a1parts.ca/xenon-flash-tube.htm) lists it at $2.90 | **used in the sim and netlist** |
| TC-B40 (4.5 kV) and BO-02-3 (5 kV, SMD, "common in digital camera flash") | names only; the pages refuse automated reads | [xenonflashtubes.com](https://www.xenonflashtubes.com/trigger-coil-transformer_15) | unread |
| Custom trigger pulse transformers, ratio to order | spec sheet unreadable here | [Custom Coils](https://www.customcoils.com/ProductsImg/file/PDF/TriggerPulseXfmr2pg_Specification.pdf) | a production route |
| Hand-wound | a ferrite rod, ~20 primary turns, ~500 secondary (INF, scaled from the MODE part) | owner | bench only |
Next: read the BO-02-3 and TC-B40 pages in a browser (the owner, or Claude in Chrome when asked), then put each coil's
numbers into `sim/hybrid.py` (LP, LS, the clamp voltage).

## Not sourced
- Electrode leads and the potted trigger head (coil + DH/DT strings): mechanical, later.
- A KiCad layout: not started (`STATE.md`).
