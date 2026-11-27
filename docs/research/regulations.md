# Regulatory scope (2026-11-26)

> **Status (2026-11-26, owner decision): PARKED.** Personal use and friends only for now; target region Texas and New Mexico. Revisit this doc only before selling beyond that circle.

Not legal advice. This is the map of what applies, what is unknown, and who to ask. Patents and licensing stay in regulatory-and-ip.md.

## Summary table
| Area | Applies to us? | Status in US | Action |
|---|---|---|---|
| FCC radio (Part 15) | Yes, every collar and gateway | Required before sale or marketing | Pre-certified LoRa module; lab for host testing |
| Virtual-fence-specific law | Not in US today | No federal or state law expressly covers VF (Drake Ag Law Journal 2024) | Watch legislation; follow welfare codes voluntarily |
| Animal cruelty statutes | Yes (misuse exposure) | Every state has one; some exempt standard livestock practices | Built-in welfare limits, logs, training material |
| Fence law (lawful fence, open vs closed range) | Yes, for customers | VF alone may not be a "lawful fence" | Sell as interior/cross-fence; keep physical perimeter; customer guidance |
| Electric fence energizer rules | Partly (design reference) | IEC 60335-2-76 for energizers; some state statutes (e.g. Virginia) on controllers | Design stimulus well inside energizer limits |
| Electrical / product safety | Yes | No single mandatory US standard for this product; liability-driven | Use IEC 60335-2-76 limits as reference, IP rating, battery safety |
| Lithium battery transport | Yes, shipping collars | DOT/PHMSA 49 CFR 173.185, UN 38.3 | Buy UN 38.3-tested cells; ship as UN3481 |
| NRCS / EQIP | Customer funding | VF covered under Practice 382 since 2024 | Ask NRCS if open/self-built systems qualify |
| Data and privacy | Yes (hosted service) | No ag-specific federal law; state privacy laws vary | Privacy policy; customer owns their data; export |
| International | Later | Many EU countries ban VF; Australia regulated by state | Out of scope for launch |

## 1. FCC (radio)
See regulatory-and-ip.md for detail. Short version: Part 15 Subpart C (intentional radiator) and Subpart B (unintentional). Use a module with modular approval, confirm the antenna is covered by its grant, and check that the Meshtastic settings used are compliant. Budget roughly $2,000-$8,000 for the modular path (industry ballpark).

## 2. Virtual fencing and animal welfare law (US)
- No US state or federal law deals expressly with virtual fencing, and there are no VF-specific welfare regulations, so it can currently be sold and used nationwide (Orngard, Drake Journal of Agricultural Law, 2024).
- Every state has an animal anti-cruelty statute. Some states exclude standard livestock practices or, like Nebraska, Iowa and Texas, handle livestock under separate laws (Animal Welfare Institute).
- No US state has a statewide ban on electronic dog training collars; restrictions where they exist are local (secondary summaries; verify for target states). Cruelty law still applies to misuse.
- Risk: welfare groups argue for restricting electric shock devices on farms, and most VF vendors don't publish shock levels (Faunalytics summary of a welfare review). Publishing our limits openly is a differentiator.
- Product design consequences: hard energy cap, per-day pulse caps, escape state, full cue logs, minimum age guidance, user training.

## 3. Fence law (customer liability)
- Western open-range / fence-out states: landowners fence livestock out. Closed-range / fence-in: owners must fence animals in. Many Midwest states use conditional fence-out with shared partition fences (Orngard 2024).
- It is unclear whether VF meets state "lawful fence" definitions. A neighbor may be able to compel a physical fence (Orngard 2024).
- Example definitions: Colorado's lawful fence is a well-constructed three-barbed-wire fence with posts about 20 ft apart (Colorado Dept of Agriculture). Texas highways are closed range even in open-range counties (TSCRA).
- Risks: trespass from GPS drift or unclear lines, animals bolting through, animals reaching roads or cliffs (Orngard 2024).
- Recommendations to pass to customers: written fencing agreements with neighbors (recorded with the county), keep physical fence along roads and high-risk areas (Orngard 2024). NRCS also treats VF as interior/cross-fencing, not perimeter.
- Our product: market as interior/rotational fencing, require a physical perimeter in terms of use, keep boundary buffers from roads.

## 4. Electric fence energizer standard (stimulus design reference)
- IEC 60335-2-76 covers electric fence energizers up to 250 V rated supply for agricultural, domestic and animal-control fences. It sets output limits on energy per impulse, repetition rate and peak current.
- Limits from the 2002+A1:2006 text (as quoted in a public exhibit): impulse repetition rate not over 1 Hz; impulse duration not over 10 ms; energy-limited energizers not over 5 J per impulse into the standard load.
- Our collar is not a fence energizer, but this is the closest established safety standard. Design target: orders of magnitude lower (Nofence 0.34 J sheep, 0.7 J cattle), repetition well under 1 Hz, short pulses.
- Some states regulate fence controllers directly. Virginia bars controllers that allow uninterrupted current for longer than one second (Va. Code 55.1-2801).
- Action: buy the current IEC 60335-2-76 edition before finalizing the stimulus stage; check state controller statutes for target states.

## 5. Product safety and liability
- Lithium cell in a wearable on an animal: thermal runaway, crush, water. Use protected cells, charge cutoff below 0 °C, IP67 enclosure.
- Human handling hazard: pulse warning labels; Nofence warns against testing by people with pacemakers or ICDs.
- Product liability insurance before any sale. Clear terms of use and welfare guidance.

## 6. Lithium battery shipping
- PHMSA: 49 CFR 173.185 covers lithium batteries, including in devices. Cell designs must pass UN 38.3; get the test summary from the battery maker.
- Batteries installed in a product ship as UN3481 (lithium-ion contained in equipment). Carriers (UPS, FedEx) may need pre-approval for fully regulated shipments.
- Action: source cells with UN 38.3 test summaries; keep Wh per cell small to stay in simpler shipping categories.

## 7. NRCS, FSA and cost-share
- NRCS added VF to the national fence practice standard in 2024; EQIP Practice 382 can fund it as interior/cross-fencing inside a grazing plan.
- FSA Emergency Conservation Program also lists VF as eligible.
- Open question: eligibility of open-source or self-built systems. Ask a state NRCS office.

## 8. Data and privacy (hosted service)
- Location data reveals where a ranch's animals are; treat as sensitive business data.
- Customer owns their data, export any time, self-host option.
- Check state consumer privacy laws for the states where we sell (several states now have them).

## 9. International (not for launch)
- VF is illegal in Denmark, Sweden and most EU member states, per the 2024 Drake article. Norway (Nofence's home) allows it.
- Australia: states regulate; NSW, Victoria and South Australia legalized commercial VF for cattle in late 2025 with conditions such as user training, cattle at least six months old and, in Victoria and South Australia, government approval for manufacturers (RSPCA Australia). An Australian Animal Welfare Guide for Virtual Fencing exists (last revised March 2026).
- UK: Wales bans shock collars for cats and dogs; UK Animal Welfare Committee has an opinion on VF for livestock.
- These are good templates for our own voluntary welfare standard.

## Questions for professionals
- Ag attorney: lawful-fence status of VF in target states; liability language for terms of use.
- Patent attorney: FTO (see regulatory-and-ip.md).
- FCC test lab: module choice, Meshtastic settings, host testing quote.
- Insurance broker: product liability for animal-worn electrical devices.
- NRCS state office: EQIP eligibility for open-source systems.

## Sources
- Orngard, "Virtual Fencing: Pushing the Boundaries of Legal Livestock Fencing in the United States", Drake Journal of Agricultural Law (2024)
- Animal Welfare Institute, Legal Protections for Animals on Farms
- Faunalytics, "Most Electric Shock Devices On Farms Fail An Ethical Test"
- IEC 60335-2-76 (IEC webstore abstract; 2002+A1:2006 text quoted in a Nashville legislative exhibit)
- Virginia Code 55.1-2800 to 2801
- Colorado Department of Agriculture, Open Range and Fencing
- TSCRA on Texas fence law
- PHMSA, Transporting Lithium Batteries
- RSPCA Australia knowledge base; Australian Dept of Agriculture AWTG virtual fencing page; Dairy Australia (Jan 2026)
- UK Animal Welfare Committee opinion on virtual fencing (2022)
