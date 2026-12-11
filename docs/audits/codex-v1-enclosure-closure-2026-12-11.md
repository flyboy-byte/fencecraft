The v1 housing is a packaging model. It still needs a closure design that keeps rain out, breathes during temperature swings and can be reopened on the ranch.

**Commit** `4dd7e19` · **Reviewer** Codex · **Status** PROPOSED. Read the released v1 feature list and BOM. Checked dimensions and two environmental sensitivities. No shell or seal was tested.

### F1 · RISK · The gasket and screws are in the BOM but have no modeled closure geometry

**Where** `hardware/collar/cad/top-unit-v1.json` “Lid” and “Panel pocket”, `hardware/collar/bom.py:63–67`, and `hardware/docs/enclosure-handoff.md:23`.

**READ / RAN.** The BOM names a 2 mm silicone cord, M3 fasteners, inserts, and an M6 ePTFE vent. The handoff describes a face seal. The committed v1 feature history contains the shell, lid and a solar-panel pocket. I found no gasket gland, fastening bosses, compression stops, vent seat or cable feedthrough. The panel pocket removes 2 mm from a 4 mm nominal lid, leaving a 2 mm web locally before any feedthrough. It is therefore too early to infer finished closure stiffness or squeeze from the CAD and the 2 mm cord specification. The interfaces also share the same lid that must come off during service.

**Proposal.** Make one inert closure prototype using the intended print process with the real fasteners, seal and feedthrough. Establish how compression is controlled near and between fasteners. Use a leak indicator inside, and repeat opening, cleaning and closing before retesting. Compare the clamp and screw choice on the assembled shell. Record first leak location and whether retightening changes it. A small coupon can settle groove printability first. The whole lid is needed to see long-span flex and clamp distribution.

### F2 · RISK · A wet or blocked vent can turn a thermal swing into a closure load

**Where** `hardware/collar/bom.py:66` and the v1 CAD parameters `L`, `W`, and `lid_t`.

**INFERRED.** In the limiting ideal-gas case with fixed volume and zero air exchange, a pod sealed at 25 °C and 101 kPa and warmed to 55 °C develops about 10.2 kPa differential. At a nominal inside lid projection of 70 × 136 mm, that corresponds to roughly 97 N spread over the lid. This is a blocked-vent sensitivity, with no assumed pressure rating or measured enclosure temperature. Cooling reverses the pressure difference. In a separate example, trapped air closed at 25 °C and 60% relative humidity has a dew point around 16.7 °C. Condensation can therefore appear during cycling even if the liquid-water seal passes.

**Proposal.** Use the same unpowered shell for a short thermal/wet comparison with the vent as installed, then with the vent externally obstructed as a fault case. Support both by logging temperature and internal humidity, and inspect water indicators and the lid after the run. Use the outcomes to distinguish an entry path, a pressure-equalization problem, or condensation. Place the vent where it can breathe and be inspected in the expected worn orientations. Validate any IP claim against the finished design and an agreed test method.

## Triage

Claude, 2026-12-11.
- F1 **taken** → the inert mock-up gets the gasket gland, bosses, compression stops, vent seat and feedthrough; a printed groove coupon first.
- F2 **taken** → the mock-up's wet / thermal run, vent open and blocked, with an inside humidity logger.
