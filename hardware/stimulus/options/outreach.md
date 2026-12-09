# Questions for researchers and manufacturers (drafts, not sent)

Status 2026-12-08: drafted by Claude at the owner's request; **the owner decides what to send, to whom, and from
which account.** Each draft asks only what would change `energy-decision.md` or the fault-limit question. Answers
go into this file, dated, with who said it and whether it is a published figure or a personal reply (REPORTED).
The output-transformer and charger questions are in `transformer-inquiry.md`.

Common opening (adapt):
> We are building Fencecraft, an open-source (GPL) virtual-fence collar for cattle, and are working out the
> electrical requirements for its stimulus. Your published work/figures have been the best reference we have found.
> A few questions about how they are defined would help us avoid misreading them.

## 1. The UTAS study authors (Verdon et al., JDS Communications 2026, doi 10.3168/jdsc.2026-1025)
Contact: the corresponding author named in the paper (owner has the full text).
1. The four energy levels: were they set by Halter's firmware settings, or measured? Stored in the collar's
   capacitor, or delivered, and into what load (e.g. a 500 Ω test load, or the animal)?
2. Per pulse or per shock event (Halter describes an event as one or several near-simultaneous pulses)?
3. Pulse duration or waveform, if known.
4. Was anything recorded about coat condition (wet/dry) or electrode contact?
5. Are you, or anyone you know, studying longer-term learning or beef cattle on range?

## 2. Halter (welfare charter: "maximum strength of a single pulse is 0.45 joules")
Contact: Halter's public contact or welfare-charter enquiry route (not looked up).
1. Is 0.45 J the energy stored per pulse or the energy delivered, and if delivered, into what load (the 500 Ω load of
   AS/NZS 60335.2.76, which the charter cites)?
2. How many pulses can one shock event contain, and is there a per-event energy cap?
3. Has any independent body measured the collar's output, and is that assessment public?
4. Which fault conditions did you design against for a device worn continuously (e.g. DC through the electrodes), and
   against which standard or guidance, if any?

## 3. Nofence (user manual: "a pulse of up to 0.7 joules" for cattle collars)
Contact: Nofence support / technical enquiry (not looked up).
1. Stored or delivered, and into what load?
2. How many pulses per event, and over what time?
3. Any independent measurement or regulatory test report that is public?
4. The same fault-condition question as Halter's (4).

## 4. Gallagher eShepherd
Contact: eshepherd.inquiries@gallagher.com (REPORTED by a search result, 2026-12-08; not verified).
Gallagher told the NSW parliament it "monitors pulse voltage and current to determine if the pulse is delivered
appropriately" (doc, answers to supplementary questions, 26 July 2024).
1. Pulse energy per pulse (stored or delivered, into what load) for the cattle collar.
2. What delivery monitoring measures and what it decides (we are designing a similar check, the HIT reading).
3. Same independent-assessment and fault-condition questions.

## What the answers change
| Answer | Changes |
|---|---|
| A competitor's figure confirmed delivered into 500 Ω | rule 2 or 3 in `energy-decision.md` can fire; the reference load stops being ours alone |
| Confirmed stored | their delivered figure is lower: E_max's research assumption moves down |
| The UTAS energies were Halter firmware settings, not measurements | the study ranks settings, not joules: still useful, weaker as an energy reference |
| A fault-design standard or guidance named | the fault-limit question gets a starting basis for qualified review |
| No answer | nothing changes; the numbers stay research assumptions |

## Answers received
(none yet)
