# Where commercial cattle collars put the electrodes (2026-12-10)

Asked for v1 pulse-board topic 3 (owner: "Research first", 2026-12-10): where T2 and the electrodes sit decides the
board's wire edge and whether HV runs down the strap. Evidence tags: DOCUMENTED (maker's own document), REPORTED
(third party), INFERRED, UNKNOWN.

| Maker | Electrodes | What carries the pulse | Pulse | Tag, source |
|---|---|---|---|---|
| Gallagher eShepherd (eS1) | **The two chains**, one each side, hanging from the housing on top of the neck; a top strap over the neck secures them | "a custom pulse circuit delivers ... pulse stimulus to the animal via the two chains" (p. 3); handling: avoid "the electrodes (chains)" (p. 2) | not stated; 2.7 kg with chains (p. 11) | DOCUMENTED: [eShepherd User Guide](https://media.gallagher.com/m/79c25c6ab0572c21/original/eShepherd-User-Guide.pdf) |
| Nofence (C2, cattle) | **Two electrodes connected to the neck chains**; the chain "Delivers the pulse from the collar housing to the neck area" | Chains from the housing | "up to 0.7 joules for cattle" | REPORTED (search snippets of Nofence's manual; the manual page itself returned 403): [Collar overview](https://www.manula.com/manuals/nofence-as/master-user-guide/1/en/topic/c2), [safety](https://www.manula.com/manuals/nofence-as/master-user-guide/1/en/topic/safety-instructions) |
| Vence (Merck) | Metal chains "help deliver electrical cue" | Chains | not stated | REPORTED: [Arizona Extension az2175](https://extension.arizona.edu/publication/foundations-virtual-fencing-specifics-collar-deployment-company) |
| **Monil** (cattle; sheep collar launched 2026) | **A short metal bar on the inner face of each strap side, a little below the top module** (owner's field photo with the electrodes circled, 2026-12-10; length a few cm, scaled roughly from the photo); "fitted with electrodes and a locking mechanism" | Electrodes from the module | not stated; up to three rounds of beeps and pulses, then flagged as escaped | OBSERVED by the owner (photo, not in the repo); REPORTED: [Farmers Journal](https://www.farmersjournal.ie/more/northern-ireland/virtual-fencing-on-trial-in-co-tyrone-840218), [Feedstuffs](https://www.feedstuffs.com/agribusiness-news/monil-launches-virtual-fencing-collars-for-sheep) |
| Halter | No chains, belt-like strap that "helps deliver electrical cue"; "left and right stimulation"; counterweight under the neck "slightly compressing the skin" | Strap | not stated | REPORTED: same Arizona page |
| Corral | "positive and negative probes"; rubbing twisted the collar off the skin, fixed with stainless chains | Chains (after the fix) | not stated | REPORTED: [Arizona Extension az2088](https://extension.arizona.edu/sites/default/files/2024-12/az2088-2024.pdf) |

**The common shape (REPORTED for 4 of 5):** all electronics in one housing on top of the neck; the pulse generator
inside it; two metal chains, one down each side of the neck, are the electrodes (separated by an insulator), and they
double as the size adjustment. So no HV cable runs down the strap: the chains are the conductors.

**Contact (DOCUMENTED, eShepherd):** "Poor fit can cause poor pulse stimulus delivery"; 2.5 cm (mature) to 5 cm
(young) gap at the neck ridge; chain links even on both sides; check every 30 days. Hair, wet/dry: UNKNOWN (not in
what was readable).

**For Fencecraft (INFERRED):** T2 in the top unit beside the pulse board; its secondary goes a few cm to two
chain anchors on the housing; the bought strap and steel counterweight of `hardware/collar/` become chain sides plus
a bottom piece. Not read: the rest of the eShepherd PDF (mostly images), Nofence's manual (403), UCANR (403),
patents (eShepherd's and Halter's not found by search).
