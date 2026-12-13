# Pulse-stage options: one file per architecture

**2026-12-08: converged on A as the first-generation candidate, see [../CANDIDATE.md](../CANDIDATE.md).** The files here
are the comparison behind it; the other options are kept, not advanced.

Status (2026-12-08): six output architectures, all **simulated at most**, none built, **none chosen**. These files sort
what is known about each so a reviewer (owner, ChatGPT, Codex, another model) can audit one option without reading
`../BLOCKS.md` in the order the work happened. BLOCKS.md keeps the history and the raw tables; these files cite it.

| File | Option | One line |
|---|---|---|
| [A-transformer.md](A-transformer.md) | A XFMR | 312 V store, SCR, 1:40 output transformer (custom) |
| [B-marx.md](B-marx.md) | B MARX | 10 film stages charged in parallel, fired in series by opto triacs, ~3 kV |
| [C-cockcroft-walton.md](C-cockcroft-walton.md) | C CW | diode-capacitor ladder off the flyback, ~3 kV standing, 10-SCR switch string |
| [D-direct.md](D-direct.md) | D DIRECT | 312 V straight to the electrodes, no step-up |
| [E-hybrid.md](E-hybrid.md) | E HYBRID | small kV trigger coil breaks the hair, energy follows at 312 V |
| [F-split.md](F-split.md) | F SPLIT | ±312 V (624 V) store, 1:20 output transformer (custom) |
| [interface.md](interface.md) | all | what the rest of the collar sees, whatever option is fitted |
| [../docs/t2-spec.md](../docs/t2-spec.md), [../docs/t2-rfq.md](../docs/t2-rfq.md) | A | the maker spec and how to ask (2026-12-12); the old A/F + charger draft is in `../archive/transformer-inquiry-2026-12-08.md` |
| [energy-decision.md](energy-decision.md) | all | how the pulse energy gets decided: a ceiling, four numbers, a rule written in advance |

## Where it stands, and where effort goes (Claude's assessment, 2026-12-08, round 8; a preference, not a choice)
**The requirement moved under us.** What competitors publish (doc, self-reported): Halter, "approximately 80-98 % of
cows at pasture receive pulses of less than 0.2 J", maximum 0.45 J, calibrated per animal (halterhq.com welfare
charter, system overview, read 2026-12-08); an older charter version is quoted as "0.18 joules, delivered in 20
microseconds" (Australian DAFF addendum, via search snippet; not read). Nofence: up to 0.7 J cattle, 0.34 J sheep
(user manual). eShepherd: no maker figure; "800 V" and "30-50× less energy than a fence" in one review (REPORTED, weak).
**Correction (same day, after the owner asked whether these are equivalent quantities): they are not known to be.**
An earlier line here said 1 J "sits above every competitor figure"; that compared our *stored* energy with figures
whose basis the sources don't state. What each defines (doc unless marked):
| Source | Wording | Stored or delivered | Per pulse or per event |
|---|---|---|---|
| Halter | "maximum strength of a single pulse is 0.45 joules", set beside AS/NZS 60335.2.76's 5 J | not stated; the comparison suggests the standard's measure (delivered into 500 Ω): INFERRED | per pulse; an event is "a single pulse or multiple pulses delivered almost instantaneously" |
| Nofence | "a pulse of up to 0.7 joules" | not stated | per pulse; event not stated |
| IEC 60335-2-76 | ≤ 5 J per impulse | delivered, in the 500 Ω standard load | per impulse |
| Energiser makers | "stored" and "output" listed separately (Gallagher output 0.94-1.0 J) | both, labelled | per pulse |
| Fencecraft #113 | 1 J | stored (½CV²) | per pulse vs per shock OPEN |
**Stored to delivered depends on the architecture** (`sim/output_compare.py --loads 500`, 2026-12-08, sim):
| Option | Stored | Into 500 Ω | Delivered/stored | Charge | Pulse (reason: L/R, RC) |
|---|---|---|---|---|---|
| A | 0.33 J | 0.158 J | 48 % | 84 µC | ~20 µs |
| F | 0.33 J | 0.184 J | 56 % | 101 µC | ~20 µs |
| B Marx | 0.33 J | 0.328 J | 99 % | 211 µC | ~34 µs |
| D | 0.16 J | 0.160 J | ~100 % | 1028 µC | ~1.6 ms |
| E | 0.16 J | 0.161 J | ~100 % | 1029 µC | ~1.6 ms |
So the same delivered figure costs A about twice the store a Marx needs: if Halter's 0.45 J is delivered into
500 Ω, matching it takes A ~0.95 J stored, and our 1 J would sit at Halter's maximum, not above it. Neither energy
nor charge alone compares a 20 µs pulse with a 1.6 ms one (threshold charge rises with pulse length; strength-duration).
**A requirement has to name four things separately:** delivered energy per pulse into 500 Ω (the regulated quantity),
pulses and total per event, stored energy (sets size, charge time, fault margins), and worst-case fault energy.
Still unknown: how Halter and Nofence measure (a technical inquiry, or their compliance reports); what dose works on
cattle neck skin through hair (literature, then qualified characterisation). The energy target stays open (owner,
2026-12-08); how it gets decided: [energy-decision.md](energy-decision.md). The old recommendation (0.33-0.5 J stored) is withdrawn: it compared unlike quantities.

**Energy into a resistor may be the wrong figure of merit.** For µs pulses, nerve excitation follows delivered charge
(the strength-duration law), not energy; standards cap energy for safety, not efficacy. A delivers "little energy" into
50 Ω (0.022 J) but ~6 A peak (0.31 kV / 50 Ω): maybe plenty of stimulus. Every ranking so far used J into 400 Ω. What
is uncertain: the threshold charge for cattle neck skin through hair (no data found). This is a requirement question
(literature on strength-duration for large-animal skin, then a characterisation), not a circuit one.

**The load is the biggest unmodelled unknown.** Sims sweep 25 Ω-10 kΩ and hair gaps because nobody has measured a collar
electrode on a cow's neck. Published body resistance (ADSA abstracts): ~255 Ω on a wetted low pathway up to ~820 kΩ on a
dry-coat pathway (different pathways, not a collar). Every option's delivered dose, and whether D can work at all,
hangs on this. Cheapest reliable evidence: more literature (stimulus-collar and fence-contact studies), then a
low-voltage impedance measurement through the coat (no stimulus; owner's call, animal contact).

| Option | State | What actually blocks it | Evidence that resolves it | Effort now |
|---|---|---|---|---|
| A transformer | sim pass, fewest parts (83), smallest kV board (62 × 53), no DC to the animal on a shorted SCR | the custom output transformer: losses, insulation at ~24 kV, size, mass, price; and it needs ~2× a Marx's store for the same energy into 500 Ω, so a high delivered-energy target grows it | a supplier answer or one sample, measured ([t2-spec.md](../docs/t2-spec.md)); not more sim | **lead** |
| F split | sim pass incl. both rails; 0 mA DC on a shorted SCR (sim) | the same transformer family (1:20, bigger core) plus a second charger on an NRND part | same inquiry, as a variant | second |
| D direct | sim pass; HIT reading weak | the requirement: does 312 V reach skin through a dry coat | the load question above | fallback, and the cheapest front-end test vehicle |
| E hybrid | energy path sim only | does a 312 V store follow a kV-struck arc through hair; trigger coil ratings unread | arc-sustain literature (desk), then a bench arc test | parked, viable |
| B Marx (film) | sequences sim pass; opto inside its 850 Vpk rating only into high-impedance loads (A3b) | most parts (173), biggest kV board but C, 3.1 kV reach ceiling, 79-board film stock | revive only if the transformer route fails and ≤ 3 kV is shown enough | parked |
| MARXE | built for 1 J; cold ESR cuts it to ~20 % at -40 °C | 1 J itself, and cold | revive only if 1 J stays the target | parked |
| C ladder | sim only | largest board (5194 mm²), stages that can't be dumped | none planned | parked |

**Shared front end** (charger, OV cut, dump, FIRE, HIT): the same in every option, so its unknowns are worth more than any
one output stage's: charger transformer saturation (TDK NRND; XR6014D Isat not on its sheet), efficiency and charge
time at -40 °C, HIT sensing. Those are physics of real parts: the first physical build, when one is justified, should be
the front end with D's output into a resistor bank (no animal), because what it measures transfers to every option.
**What simulation is still good for:** checking a supplier's transformer numbers once we have them (xfmr_sat.py takes
N·Ae, Lm, leakage), and the hair/air loads for A3b if the Marx is revived. Not for ranking options further.

## How the owner frames the options (2026-12-08, LEANING (owner), not a choice)
Each option is a **V1 collar pulse board** (the one that goes into the first collar), not a bench board. His set:
1. **Transformer, self-wound** (A topology; the prototype route).
2. **Transformer, commercial**, sourced from fence-energiser makers (A topology; e.g. Premier 1's spare transformer
   for its Solar IntelliShock 30-180 line, $28.93, ratio and size unknown: doc of the listing only).
3. **One or two diode-capacitor multipliers** (B Marx, C ladder): no engineered transformer to outsource.
He leans toward the **kV options** and away from delivering at ~300 V (D): no competitor relies on skin contact.
D stays on file, not developed further unless evidence changes. E (kV trigger + 312 V dose) is a kV-reach option.
Adaptive dose (his theory): [adaptive-dose.md](adaptive-dose.md).
**Compactness at 1 J (sim + reason, 2026-12-08):** film costs ~43 cm³ per joule; an electrolytic Marx stores 1 J in ~3.3 cm³
and delivers ~65-75 % warm, ~20 % at -40 °C (cold ESR, INF): [B-marx.md](B-marx.md). Transformer options can't use electrolytics.
**1 J vs fault margins (reason):** at 1 J nominal, the OV cut allows 1.12 J and the TVS backup 1.81 J: over the 1 J cap (#113) in
a fault, for every option. Detail: [B-marx.md](B-marx.md), MARXE section.

## Evidence levels (used in every file)
- **phys**: measured on a built part, board or animal. *Nothing in these files is phys yet.*
- **sim**: ngspice in `../sim/`, models stated; a sim number is about the model, not the world.
- **doc**: a datasheet, standard or manufacturer document, cited.
- **reported**: a third party's claim seen second-hand (a search snippet, a review); to read in full before relying on it.
- **reason**: worked by hand or inferred (INF in BLOCKS.md).
- **owner**: what Logan said, with its status: CHOSEN (decision), LEANING, or *hypothesis* (his working idea, open).

## Shared by all six (the front end, `../BLOCKS.md` B1-B8, B11)
Cell (VBAT 3.0-4.2 V) -> flyback charger on a TDK ATB322524 (C249001, NRND, 641 in stock) -> 312 V store -> output stage.
OV cut at 330 V (TLV7031 + LM4041), TVS backup (2 × SMBJ170A), dump FET held off only while ARM runs (CHG_SLOW),
VCAP divider to the ADC, FIRE one-shot with an interlock (no fire while charging), Schmitt + follower gate drive
(reworked 2026-12-08 after the cold-trigger finding), delivery shunt + peak hold to HIT. **Shared single points:** the charger transformer (TDK ATB322524, NRND per Mouser, 641 at JLC) is a xenon-photoflash
part, a shrinking product category. Nearest catalog sibling: ATB322515-0110 (C415291, same 3.2 × 2.5 mm footprint, 7 µH,
1:10, 5,657 stock, "consumer grade"): current rating and temperature range not compared yet (doc to read). **The sibling is NRND too**
(ATB322515, Mouser via part_lifecycle, 2026-12-08): the whole ATB3225 family is being retired.
**Second-source candidate, simulated (2026-12-08):** XR6014D-S251018 (Dongguan Xiangru, C52766632, $1.94, 998 stock),
datasheet (doc, first issue 2025-10-27): primary 14.5 µH ±25 % / DCR 280 mΩ max, secondary 1.4 mH / 25 Ω max, ratio
1:10, hipot 500 VAC 1 s, 6.5 × 5.8 × 3.5 mm, 8-pin (a different footprint), "general electronic devices"; **no
saturation current, no temperature range, no leakage given**. `sim/charger.py` with LP 14.5 µH, N 10, leakage 0.6 µH
(guess), run to a scratch folder (the reference charger.json untouched): charge to 312 V in **1.78 s at 3.7 V, 5.3 s at
3.0 V** (TDK: 0.77 / 1.11 s): peak current only ~0.45-0.5 A, because the drive's longest on-time (set by C_AC/R_AC
for 5.8 µH) ends before the current reaches the 0.8 A cut. But efficiency near 300 V is **60-67 %** (TDK 30-45 %).
Read (reason): a usable second source in principle, with the on-time retuned for 14.5 µH; its saturation current is the
unknown a sample would settle. And the TDK design's poor high-voltage efficiency is partly the drive's doing, not
only the part's: worth a look for every option.
**Retuned (same day):** with the on-time coupling cap C_AC raised from 1 nF to 2.7 nF (one part value), the XR part
**passes the charger check**: 0.33 J in **0.43 / 0.49 / 0.67 s** at 4.2 / 3.7 / 3.0 V (TDK 0.62 / 0.77 / 1.11 s), 0.44-0.53 J
from the cell per 0.33 J (~70 % near 300 V), average cell current up to ~0.32 A, switch peak ~0.9 A, fault cases bounded
(~1.07 A). **1 J per pulse: 1.28 / 1.48 / 2.03 s**, inside the firmware's 3 s timeout (the 2 s ARM lead still short at a
low cell). So the per-pulse timing conflict (interface.md) is partly a charger-choice question. Unknown that decides
it: the XR part's saturation current (the sim assumes none; a sample on a bench would show it).
The BT151 SCR is multi-sourced (low risk). Every option inherits the charger's 30-45 % efficiency near 300 V (sim).
System sequences T1-T7:
**sim pass** for A (`sim/system.py`) and D (`--variant DIRECT`, HIT signal low); B, C, E, F not yet run.

## The open question that sorts the options: what gets through hair
**Owner hypothesis (2026-12-08, open):** "you just penetrate [hide and hair] with kilovolts", so a hide test isn't
needed. What supports it (all **reported** unless marked):
- Fence practice: target fence voltage ≥ 2 kV in summer, ≥ 4 kV in winter for thicker coats (Manitoba Agriculture);
  ≥ 5 kV for training (Virginia Tech SPES-688). A fence contacts nose/face (thin hair, wet) more than a collar
  contacts the neck, so a collar likely needs at least this (reason).
- eShepherd (pre-commercial) delivered "a short, sharp electrical pulse sequence in the kilovolt range" (study snippet).
- Dog e-collars: open-circuit 3-10 kV typical (patents); Lines, van Driel & Cooper (Vet Record 2013) measured some
  collars > 6 kV peak at high impedance and dog-neck impedance ~10 kΩ with wet fur (snippet; to read in full).
What it means here: **D fails, B C E pass, A F pass** (sim gap model). If it is wrong (hair under a pressed electrode
conducts at a few hundred volts), D becomes the cheapest working option. Either way the *electrode* (prongs that part
hair, spacing, pressure) is a shared design problem none of the files have solved.

## Outside reference points (not requirements)
| Source | Figure | Level |
|---|---|---|
| Nofence safety instructions (manula.com) | cattle collar "up to 0.7 J", sheep/goat "up to 0.34 J" (stored or delivered not stated) | doc |
| Halter collar heifer study (snippet) | stimulus 0.5 s, 120 mW (≈ 0.06 J if constant over 0.5 s, reason) | reported |
| UTAS TIA 2025 dairy study (snippet) | shock energy within the tested range did not significantly change reaction score, shocks received or time to resume grazing | reported |
| IEC 60335-2-76:1997/AMD1:1999 (iteh.ai preview) | ≤ 10 ms duration and ≤ 5 J per impulse, both in the 500 Ω standard-load component; 2018 edition not checked | doc |
| Lines et al. 2013 (snippet) | dog neck ~10 kΩ wet fur; one collar 6 kV at high impedance, 20 V at 500 Ω | reported |
Read across (reason): commercial collars span at least ~0.06 J (Halter) to 0.7 J (Nofence) — a 10× range — and one
study found energy within its range didn't change behaviour. The 1 J stored cap (#113) sits above both. And if
neck-plus-hair impedance can be ~10 kΩ, our 25-3200 Ω sweep stops too low: at 10 kΩ, D/E's RC pulse is ~68 ms
(6.8 µF), and A/F's output voltage rises further. **Extending the sweep to 10 kΩ is the next sim.**

## Competitor hardware evidence (lead, 2026-12-08)
FCC filings carry public internal photos of US-sold collars: **Halter 2A9LG-P5** "Cow Collar" (internal photos
2025-10-27, fccid.io/2A9LG-P5) and **Nofence 2A3V8C25** "C25 Cattle Collar" (internal photos 2023-09-05,
fccid.io/2A3V8C25); block diagrams, schematics and operational descriptions are confidential. Automated fetches were
refused (403); a person can download the PDFs. They would show whether competitors use a transformer, a multiplier or
neither, the store size and potting: the most direct outside evidence for this whole comparison.

## Cross-option comparison
The barriers matrix (16 criteria × 6 options, with evidence levels) is in `../BLOCKS.md`, "B9 barriers to a qualified,
manufacturable module". Module numbers: `gen/module_metrics.py`. Board sizes: `gen/gen_pcb.py`. Capability:
`sim/capability.py`. Faults: BLOCKS.md depth round 2.

## How to audit an option
Read its file, then check its claims against the cited script or datasheet. Run `python3 gen/gen_sch.py` (netlist
self-check, all variants) and the option's sims. Write findings to `docs/audits/<model>-pulse-<option>-<date>.md` as
proposals (AGENTS.md). Don't treat a sim number as a measurement, and don't pick a winner on the owner's behalf.
