# Pulse stage: evidence for the go/no-go (scoping, 2026-11-27)

Status: **PROPOSED** (Claude). Research and gap list only; no design and no decision. It adds to `hardware/docs/stimulus-scope.md` (circuit options)
and `ROADMAP.md` Order 2 (go/no-go, #50) by collecting what the outside evidence says about energy, welfare, regulation and measurement,
so a later session can set the criteria from data. Tags as in the repo: **DOC** = vendor/standard/paper, **REP** = reported second-hand,
**INF** = Claude's arithmetic or reasoning. Many pages were read as search excerpts, not in full; each row says what was actually seen.

## 1. What other systems deliver (the numbers disagree)
| System | Figure | Source | Tag |
|---|---|---|---|
| Nofence, user guide | "up to" 0.7 J cattle, 0.34 J sheep and goat | Nofence manual, safety page | DOC |
| Nofence, in a 2025 sheep trial | 0.10 J, lasting 0.25 s | Grove et al., EAAP 2026 poster | DOC |
| Monil, same trial | 0.25 J, lasting 0.10 s | same poster | DOC |
| Halter, public charter | max 0.45 J; lowest setting under 0.1 J; 80 to 98% of cows get under 0.2 J depending on season | Halter welfare charter | DOC |
| Halter, Nov 2023 submission to the Australian review | max **0.18 J, delivered in 20 µs**; under 3 pulses per cow per day in the 10-day training; under 3 per week afterwards; by week 4 about 2 pulses per 100 sound cues | Halter addendum (unreviewed, Halter's own figures) | DOC |
| Halter, UTAS 2025 dairy trial | "typically 0.1 J", a small share of cows need up to 0.45 J; 4 levels tested over 3 days | UTAS project page | DOC |
| Mains fence energisers | Halter cites 18 to 40 J; a Swedish thesis says "normally 5 J"; IEC 60335-2-76 caps one impulse at 5 J into 500 Ω, 10 ms, 1 Hz | Halter; SLU thesis; IEC | DOC |

What stands out:
- **Halter says 0.45 J and 0.18 J as the maximum in two documents two years apart.** I did not see a date on the charter page, so nothing says which hardware generation either number covers. Treat both as unresolved.
- **Joules are used for two different things.** Fence-energiser makers quote stored energy; the standard measures energy in a 500 Ω load. A data appendix to a Cambridge welfare review separates "actual energy deliverable" from "initial stored energy" for the same reason. Our design numbers (E = ½CV²) are *stored* energy.
- **Pulse shape differs by a factor of thousands.** 0.18 J in 20 µs is about 9 kW at the peak (INF, 0.18 / 20e-6); Monil's 0.25 J over 0.10 s is about 2.5 W (INF). Nobody in the sources compares shapes. The repo's R3 ("single short pulse") has no evidence behind it either way.
- **More energy did not clearly help.** The UTAS summary reports no significant effect of energy level on reaction score, shock count or time to resume grazing, with the individual animal explaining 46% of the variation (REP, from `stimulus-scope.md`; no paper found). Single trial, 40 cows, 3 days.

## 2. What the welfare studies found (headline level, snippets read)
- Cattle given low-energy shocks showed stress responses similar to being held in a crush: Lee et al. 2008, cortisol, β-endorphin and heart rate (UNE record).
- Steers on virtual fence vs electric tape for 4 weeks: no difference in faecal cortisol; 71.5% of cues were audio-only (Campbell et al. 2019, Frontiers Vet Sci).
- Rangelands 2025: virtual fence was not more stressful than conventional electric fence, no correlation between stimuli received and stress indicators (Merck-hosted PDF, so check for sponsorship; the paper itself is in Rangelands).
- Dairy cows: milk cortisol rose on one day in the first week of virtual fence, and also on one day under electric fence (Australian literature review). A 2024 dairy paper (PMC10889741) followed adaptation; details not read.
- Sheep: in one study the chance of a shock after an audio cue was 19% and fell over the trial; it took about 8 interactions to link the two; all sheep responded to audio alone by day 3 (PMC5867519). A study of **ewes with lambs** found only about a third learned to avoid the shock (orgprints record; year and collar version not seen). Another Norwegian pair-trial: 904 audio and 128 electric cues over two weeks, 0% extreme reactions, calm turn-away rising from 54% to 73% (Grove 2026; Monil and Nofence pooled, so no brand split).
- Goats and sheep generalise to new boundaries (NMBU thesis record). Goats: a 2025 training-protocol paper exists (Animal, Wilms et al.), contents not read.
- A systematic gap: most work is on cattle, collars from Nofence, Halter and eShepherd. **No study was found on a self-built or open collar, or on any pulse shape other than the vendors'.**

## 3. Regulation and public stance, 2025 to 2026 (what a pulse could cost us)
- UK: the Animal Welfare Committee published an opinion in Oct 2022; a trade article (Feb 2026) says UK regulators are sharpening their focus. A BBC programme page (3 Feb 2026) says the RSPCA Assured scheme will not allow these collars on dairy cows (headline only, REP). Wales has project guidance that requires welfare-standard compliance.
- Australia: Victoria and South Australia have opened approval for virtual fencing, cattle only, with manufacturer applications from early 2026.
- Sweden allowed virtual fencing from Jan 2026. Norway approved Nofence for goats 2017, cattle and sheep 2020; Norway's food authority is retrospectively assessing a Monil sheep trial.
- US: nothing VF-specific found (matches `regulations.md`). University trials need an animal-care committee.
- **Why it matters:** the trend is permission *with* conditions on energy, training and monitoring. A lower, logged, per-animal-adjusted pulse (Halter's model) is aligned with that; a fixed high pulse is not.

## 4. Gaps in the current plan the evidence exposes
1. **The bench criterion tests the wrong load.** ROADMAP's "works" test is output into 500 Ω. That is the energiser-standard load, not an animal. A Vet Record study (Lines, van Driel, Cooper 2013) found delivered voltage and current depend strongly on neck impedance; the excerpt I read gives about 10 kΩ for a wet dog neck (the dry value was cut off). No cattle or sheep hide impedance was found. A capacitor-discharge stage into 10 kΩ or more behaves differently from one into 500 Ω (INF, not simulated).
2. **There is no effectiveness criterion.** The bench can show the board is safe and repeatable; it cannot show a cow will turn back. The only evidence on what works is vendor trials at 0.1 to 0.45 J, so the ceilings in `limits.hpp` (340 / 450 mJ) sit inside the vendors' range. They match Nofence's sheep and Halter's cattle numbers but not Nofence's 0.7 J for cattle (the documented AGENTS.md mismatch).
3. **Profit test depends on cost data that has moved.** The "$15 to $20 for the stage inside a $100 collar" estimate predates the 2026 tariff and FCC-lab changes (see the business and regulation scope, PR #10).
4. **Contact checking has prior art.** US8020522 describes checking electrode contact before a stimulus; US6327999 checks peak electrode voltage, said to be about one third when contact is good. Both were seen only as search excerpts; legal status not checked. The planned V_CAP check shows the capacitor discharged, not that current reached skin (INF: with open electrodes, a transformer stage still discharges its cap).
5. **No plan for choosing the level per animal.** Halter starts low and raises per cow on non-response; the repo has `LEVEL_ENERGY_MJ = {0,100,200,300}` and a training flag, but no rule for moving between levels.

## 5. Unknowns and where to get them
| Unknown | Why it matters | Where |
|---|---|---|
| Hide and wool impedance, wet and dry, cattle and sheep | sets real delivered energy; sets R7 | A vet-school or extension group; copy the Lines 2013 method |
| Which Halter figure is current, and what pulse shape | sets the credible ceiling | Halter support; UTAS (Verdon) |
| Whether pulse shape matters for effect | could allow lower energy | Ask the UTAS and NMBU groups; no paper found |
| Any hard energy cap in a US state or the EU | would be a design limit | State ag departments; regulatory counsel (parked) |
| Can a university trial our board | needed for any effectiveness proof | Extension contacts already listed in the repo |

## 6. Suggested order (PROPOSED, nothing started)
1. Before ordering boards, add a second bench load (about 5 to 10 kΩ) to the test plan and record energy at both.
2. Ask the owner to write the go/no-go "works" and "profitable" criteria with a delivered-energy definition and a landed-cost number.
3. Decide whether an effectiveness proof is in scope for the go/no-go, or comes after; the sources show it needs animals and an ethics process.

## Sources
https://www.manula.com/manuals/nofence-as/master-user-guide/1/en/topic/safety-instructions · https://mlg2026.eaap.org/wp-content/uploads/2026/07/15_Grove.pdf · https://www.halterhq.com/en-au/animal-welfare-charter/system-overview · https://www.agriculture.gov.au/sites/default/files/documents/Addendum%20to%20the%20independent%20scientific%20literature%20review.pdf · https://www.utas.edu.au/tia/research/research-projects/project/livestock-production/behavioural-response-of-dairy-cows-to-virtual-fencing-training · https://www.agriculture.gov.au/sites/default/files/documents/Independent%20scientific%20literature%20review%20on%20animal%20welfare%20considerations%20for%20virtual%20fencing.pdf · https://rune.une.edu.au/web/handle/1959.11/15933 · https://www.frontiersin.org/articles/10.3389/fvets.2019.00445/full · https://www.merck-animal-health-usa.com/wp-content/uploads/sites/54/2025/06/10-Virtual-fences-are-not-more-stressful-than-conventional-electric-_2025_Range.pdf · https://pmc.ncbi.nlm.nih.gov/articles/PMC10889741/ · https://pmc.ncbi.nlm.nih.gov/articles/PMC5867519 · https://orgprints.org/31779/1/ability_of_ewes_with_lambs_to_learn_a_virtual_fencing_system.pdf · https://www.nmbu.no/en/node/57028 · https://doaj.org/article/ef1742ef59b643ed9f79cf0e26e81677 · https://www.frontiersin.org/journals/veterinary-science/articles/10.3389/fvets.2021.637709/xml · https://static.cambridge.org/content/id/urn:cambridge.org:id:article:S0962728600010150/resource/name/Grumett_Appendix.pdf · https://stud.epsilon.slu.se/19805/1/maximez-d-20240327.pdf · https://core.ac.uk/download/16498057.pdf · https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/8020522 · https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/6327999 · https://standards.iteh.ai/catalog/standards/iec/9bbc286a-d5cf-4c64-aeef-b9c7ebefc4b3/iec-60335-2-76-1997-amd1-1999 · https://gov.wales/integrated-natural-resource-scheme-project-delivery-guidance-using-virtual-fencing-systems-cattle-0 · https://assets.publishing.service.gov.uk/media/633ed5038fa8f52a63d40a78/awc-opinion-virtual-fencing-221005.pdf · https://www.agtechnavigator.com/Article/2026/02/11/nofence-pushes-back-on-welfare-concerns-as-it-tops-200000-collars-and-expands-into-sweden · https://www.premier.vic.gov.au/victoria-gives-virtual-fencing-green-light · https://pir.sa.gov.au/news/primary-industries/virtual-fencing-becomes-a-reality-in-sa · https://bbclatestnews.pages.dev/programmes/m002qryc · https://mattilsynet.no/dyr/forsoksdyr/soknader?bId=30908

## Halter patent US20240156058A1 (read 2026-12-08; found by ChatGPT, read by a Claude fetch agent)
"Electrical stimulus circuit", Halter USA Inc, priority 2021-05-26, filed 2023-11-17; Google Patents shows a notice of
allowance (2026-08-06) and issue fee paid (2026-11-06), no grant number yet. **What a patent says, not what Halter
ships.** Read verbatim: start and claims; the middle was summarised by the agent (marked *summary*).
| Point | Value | Tag |
|---|---|---|
| Charger | battery → boost transformer → **600 V** (400-800 V range); LM5155 boost controller | DOC (patent text) |
| Storage | electrolytic, **10 µF** preferred (8-12), banks switched to vary energy | DOC |
| Output | caps discharged into an output transformer **run in saturation** (claim 1); 60-80 A primary, ~3 A secondary | DOC |
| Voltage | 1-30 kV; example **12 kV** "to jump any reasonable air gap", collapsing to 1-3 kV on contact | DOC (their statement, not a measurement we have) |
| Energy | **0.1 J delivered** (20-200 mJ range); claim 4: 0.1-0.15 J out of ~0.5 J in; 20-50 % efficiency | DOC |
| Stimulus | 0.4-1.5 s, ~3 pulses per stimulus; 10 s between stimuli | DOC / *summary* for pulse width |
| Cow load | "typical value of 400 Ω" (50-2000 Ω) | DOC (their estimate) |
| Delivery check | shunt; counts as delivered above 2-6 A (4 A preferred), else resent | DOC |
| Electrodes | strips following the neck, 50-300 mm apart, may lie on the hair | DOC |
Owner, 2026-12-08: not a design input for now (#116). Also listed, not opened: WO2026120519A1 "Electrical stimulus system".

