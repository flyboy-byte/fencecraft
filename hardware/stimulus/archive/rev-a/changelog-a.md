# Board A changelog (rev A, not ordered)

| Date | Commit | Change |
| --- | --- | --- |
| 2026-12-09 | 2ac84f4 | First generated board, 95 × 75 mm: placement, hand-routed HV, Freerouting, pours, DRC clean |
| 2026-12-09 | 2c8c280 | Audit pack, round 1 (Claude + ChatGPT) |
| 2026-12-09 | ac709b7 | Round 1 fixes: J4 (GND) and J5 (SCR gate) swap/bleed pads, board 83 mm tall, J1 moved; byte-stable fab zip; `checks/rules_fire.py`; dangling router vias pruned; pin check and handling sheet |
| 2026-12-09 | d1b4ee6 | Drawn schematic, 10 block sheets, checked against the netlist |
| 2026-12-09 | d79997c | Assembly drawing, block diagram, wiring table, net voltage map |
| 2026-12-09 | 99404dd | Bring-up plan (multimeter only, owner) |
| 2026-12-09 | cab8d51 | Round 2 pack |
| 2026-12-09 | 934504a | Round 2 fixes: DRC rule bugs (LV test, exemptions on own nets, same-class rules), more fire cases, DRC record; bring-up staged at 150 V, ARM waveform, OV window; handling and swap docs; block diagram; T2 pad labels |
| 2026-12-09 | (this) | Wired schematic with volts per node, block diagram page, no PDF JavaScript |

