# Regulatory and IP (research digest, 2026-11-26)

Not legal advice. Use this to prepare questions for an attorney and a test lab.

## FCC (US)
- Anything that intentionally transmits RF is an intentional radiator under Part 15 (Subpart C). Unintentional emissions are Subpart B.
- Two ways to ship: (1) certify your own radio design (more cost and risk), or (2) use a pre-certified radio module with modular approval and only test the host product for unintentional emissions and RF exposure per the module grant.
- Rough cost ranges from industry sources: SparkFun reported about $4,000 for FCC Part 15C testing of a Bluetooth module. A sourcing blog gives $3,000-$15,000 for full certification and $2,000-$8,000 for the modular path (treat as ballpark only).
- Changing the antenna or radio may force re-testing. Any "modifications" to a certified module need to follow the grant conditions.
- Meshtastic specifics: US users commonly run 902-928 MHz, up to 1 W conducted with a 6 dBi or lower antenna gain. Reports (Hackaday, 2026-09-17; HN discussion) say default Meshtastic and MeshCore configurations may not satisfy the actual Part 15.247 rules for the modulation and bandwidth used. Selling a certified product means a compliant configuration and a certified module.
- Action: pick a pre-certified LoRa module early, confirm its grant covers the exact antenna, and ask a lab about frequency hopping or digital modulation requirements for the chosen settings.

## Patents (US)
Findings only; a freedom-to-operate (FTO) review by a patent attorney is required.
- CSIRO holds an algorithm patent for virtual fencing with audio warning followed by an electrical stimulus (cited in Marini et al., Animals 2018). Agersens (eShepherd) commercialized CSIRO technology.
- US 7719430 "Apparatus and method for the virtual fencing of an animal" (PCT/AU2005/001056, priority July 2004). Based on its age, it is probably expired or near expiry. Verify.
- US 10918087 "Intelligent animal containment system" describes escalating stimulus across multiple virtual fence lines. Check claim scope.
- US 9101112 "Self-survey stake for a virtual fencing system" (priority 2009).
- US 12239102 B1 describes a pet fence using radar modules in a transmitter and receivers. Likely not relevant to GPS collars, but note it.
- Litigation exists in pet GPS fences (Halo Collar and SpotOn). Livestock-specific litigation not found yet.
- Early art: Peck 1973 and 1987 invisible fence devices. Expired.
- Action: commission a prior-art and FTO search on "audio warning then electrical stimulus based on GPS boundary" claims, "escape state" claims, and "multi-zone escalating stimulus" claims. Consider designing around claims or publishing a defensive disclosure (open prior art) for novel features.

## Animal welfare and rules
- NRCS and extension guidance emphasize VF as supplementary to perimeter fencing.
- State and local animal-cruelty laws vary; some jurisdictions restrict electric shock devices. Collect state-by-state rules for target regions.
- Australia has a government-commissioned literature review on VF welfare; welfare codes are further along for cattle than sheep.
- Research trials will likely need veterinary involvement and institutional animal care and use committee (IACUC) or equivalent review when partnered with a university.

## Safety and liability
- Pulse hardware is a handling hazard for people (Nofence warns about pacemakers and ICDs). Include user warnings and a safe handling mode.
- Product liability insurance and clear terms of use.
- Electrical safety: lithium cell, solar charging, enclosure ingress rating, strap failure and entanglement risks.

## FOSS licensing
- Meshtastic firmware is open source (GPL-3). Forking or distributing it brings GPL obligations for the firmware.
- Hardware: CERN-OHL variants. Software: AGPL for server and app if you want to prevent closed hosted forks, or a permissive license if you want maximum adoption.
- Avoid CC BY-NC-SA components in anything you plan to sell (for example the MUUU! design).
- Trademark the name separately from the open code.
