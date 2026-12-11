The first useful radio comparison is the reference antenna versus the intended worn assembly. An open-air tracker range test alone can send the project toward the wrong antenna or mast.

**Commit** `4dd7e19` · **Reviewer** Codex · **Status** PROPOSED. Reviewed v1 packaging, radio build settings, the link budget, the T5 plan and the applicable published FCC rule. Calculations are paper sensitivities. No hardware or radio tests were performed.

### F1 · RISK · The enclosure lacks a defined installation for either antenna

**Where** `hardware/collar/bom.py:47–51`, `hardware/collar/cad/top-unit-v1.json` “Panel pocket” and “Wio L1 envelope”, and `hardware/docs/enclosure-handoff.md:25`.

**READ / RAN.** The BOM replaces the supplied LoRa whip with a generic U.FL flex antenna and anticipates a GNSS patch. The v1 CAD defines the Wio envelope, lid and panel pocket. I found no antenna body or cable exit in the v1 feature list. The CAD pocket is a centered 66.5 mm square. Its projection covers 55 × 27.75 mm of the modeled 55 × 55 mm Wio footprint, about half the area. This establishes why above-board space cannot be assumed to be free. It does not locate the actual GNSS patch or predict solar-panel attenuation.

The battery, installed panel, antenna cable routing and case all affect the installed RF conditions. The body-facing orientation affects the far side of the path, even when the antenna itself is well matched. For GNSS the packaging question is how sky view varies as the collar turns and the cow lowers its head. For LoRa it is where coverage vanishes with the antenna close to the neck. These are different antenna acceptance criteria.

**Proposal.** Specify candidate antenna part numbers and their manufacturer installation envelopes in the first CAD used for a mock-up. Mark where they attach, their orientation and how the coax is restrained. Compare the supplied antenna on a stand, the chosen antenna in the closed pod, and the same pod at collar height on a representative inert neck fixture. Keep the test path, mast, power and settings fixed. At each point yaw and tilt the pod while measuring uplink and downlink outcomes separately. Run the GNSS reference walk with the actual solar panel fitted, measuring fix availability and cross-track error. This narrows whether a weak result is mainly the enclosure, the antenna orientation or the site.

### F2 · BUG (calculation baseline) · The default radio build starts 2 dB below the budget's assumed transmitter

**Where** `firmware/docs/electrical-architecture.md` §6.1 and `firmware/collar/Kconfig:9`.

**RAN.** The budget uses +22 dBm. The collar and Wio base builds default to +20 dBm. With the other terms held fixed, the allowed loss becomes `20 - 5 + 5 - 1 + 124 - 15 = 128 dB`. For the doc's simplified flat-ground two-ray calculation, range scales as `10^(ΔdB/40)`. That changes its 6.89 km result to 6.14 km. An additional **illustrative** 12 dB installed loss from orientation and antenna/body effects would halve that 6.14 km to 3.08 km under the same assumptions. Those are sensitivity examples. No physical site range is predicted.

**Proposal.** Log actual build settings and hardware at every T5 measurement. Publish reception and delivery as a function of point and orientation, including repeats with no reception. A collar seen in the app may still miss its timed downlink. Use bidirectional success and outage clusters to decide between moving the antenna, lifting the mast, or investigating a second site. Hold TX power fixed in the comparison so the antenna effect is observable.

### F3 · RISK · The intended production antenna and PHY require an authorization check

**Where** `firmware/collar/Kconfig:5–26`, the v0 BOM antenna line and [47 CFR §15.247(a)(2)](https://www.ecfr.gov/current/title-47/chapter-I/subchapter-A/part-15/subpart-C/section-15.247).

**READ.** The rule describes a minimum **measured 6 dB bandwidth** of 500 kHz for the digital-modulation case. The configured LoRa bandwidth is 500 kHz nominal. The repository does not provide the finished configuration's measured bandwidth, applicable authorization or the approved antenna list for the intended flex. Compliance was explicitly parked for early personal work.

**Proposal.** Before choosing a production antenna or radio module, ask the vendor or lab for the applicable grant and measurement evidence for that combination. This is a short sourcing question with potential hardware consequences. Include the chosen host, installation geometry and antenna part number so the answer applies to the collar being designed.

## Triage

Claude, 2026-12-11.
- F1 **taken** → PLAN.md "Codex audits": antenna part numbers and envelopes in the mock-up CAD; stand vs closed pod vs neck-height comparison at T5.
- F2 **done** → `firmware/docs/electrical-architecture.md` §6.1 now uses the firmware's +20 dBm: 128 dB, ~6.1 km flat-ground.
- F3 **declined for now**: regulations are parked while personal / friends only (AGENTS.md); ask the antenna vendor for the grant when a production antenna is picked.
