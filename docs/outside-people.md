# People who can help: who, why, and what to send them

2026-12-23. For the owner. AI and code jobs: [outside-work.md](outside-work.md). **Nothing here has been sent.** Every contact, post and payment is the owner's call.
The messages are drafts (Claude) to change into your own words. Each asks for one small thing, because a small ask gets an answer.

## Free help
| Who | What only they can tell us | When | Goes with it |
|---|---|---|---|
| 3-5 ranchers | Would they use it, what would they refuse, who fixes it | any time | the demo; `docs/business/rancher-walkthrough.md` |
| Cattle vet or extension livestock specialist | Fit, sores, pulse and warning welfare, when to stop a trial | before the mock-up goes near a cow | the one-page review, job OW-17 (not written yet) |
| Outdoor telemetry builder | Where the power path fails first | before the lid or collar board is drawn | [solar input sheet](audits/gemini-ow15-solar-input-2026-12-22.md) |
| Ham radio friends | Antennas on a wet neck, range on real ground, hands on range day | when the Wio and T096 arrive | `docs/research/collar-energy/bench-and-range-plan.md` |
| Someone who welds, sews or makes tack | Strap, buckle and a weight that stays under the throat | with the printed mock-up | `hardware/collar/README.md`, the renders |
| Code contributors | Any job on the board | any time | [CONTRIBUTING.md](../CONTRIBUTING.md) |

### Rancher
> I'm building a virtual fence collar you'd own outright instead of renting. Nothing is on a cow yet, it's all simulated so far. Would you look at the demo on your phone for ten minutes and tell me the first thing that's
> confusing or wrong? https://demo.fencecraft.flyboybyte.com. I'd also like to know which fence you'd most want to stop building.

Ask afterwards: buy outright or pay for service? What would you not give up? How long could you wait for a replacement collar? Notes go in `docs/interviews/`, no names.

### Vet or extension specialist
> I'm designing a GPS collar for cattle: a box of about 3 × 5.6 × 2.3 inches on top of the neck, on a strap with a weight underneath. No animal has worn one. Before I even fit a dummy with no electronics, could I get
> 15 minutes on what would worry you: rubbing, snagging, swelling, how often to check the skin, and what would make you take it off the same day?

### Telemetry builder
> We're keeping the Wio L1 and LoRa for the first build. Looking at the panel, charger, protected pack and tracker, where would you expect the first field failure? What protection would you verify on the Wio before adding
> anything? Which one measurement or board marking would settle it? A marked-up photo or three lines is enough. If the input path is unresolved, say what blocks the decision.

Start with PLAN's "Collar power" paragraph. Keep the pulse board out of it. Later, once the board revision is known: what stays powered when switched off, what recovers after a flat pack, where cell temperature is sensed.

### Ham friends
> I've got a 915 MHz LoRa collar board and a base coming. I want real range numbers at cow height: wet, behind a body, over a draw. Would you spend an afternoon walking it with me, and tell me what's wrong with my antenna
> plan first?

## Paid help
| Who | For | Not before | Cost |
|---|---|---|---|
| **High-voltage or pulse-power engineer** | Insulation, stored energy, single faults, what happens if the switch fails on | v1's bench numbers exist; **always before an animal wears a pulse** | a few hours; not quoted |
| Transformer maker | T2, wound and insulation-tested | the owner's energiser is measured (#137) | not quoted; job OW-28 finds a range |
| Repair shop, school or makerspace with a scope and a high-voltage probe | The real pulse shape. The owner dropped this test on 2026-12-09; listed in case borrowed gear changes that | he wants it back, and v1 fires into a dummy load | often free |
| 3D-print service | The dummy collar in nylon | the radio box has passed its water test; job OW-49 has read the CAD | not quoted |
| FCC test lab | Pre-scan, then approval | the collar board is chosen | $3,000-15,000 full, $2,000-8,000 modular, per a sourcing blog (`docs/research/regulatory-and-ip.md`) |
| Patent attorney; agricultural attorney; insurance broker | Freedom to operate; fence law and terms; liability | the pulse works and someone outside friends would get a collar | not quoted |

**If only one is ever paid, make it the first.** AI has done every full engineering pass on the pulse board, and it stores about 0.73 J at 312 V.

### High-voltage engineer
> I have a small battery-powered pulse board for a cattle collar: a 15 µF film store charged to about 312 V, fired by an SCR into a step-up transformer, about 0.73 J stored. Schematic, layout, calculations and bench readings
> are ready. I'd like a paid review of a few hours on three questions. What single part failure is dangerous? Is the insulation enough, wet and dirty? What would you want measured before it touches an animal?

Send: `hardware/stimulus/README.md` (it gives the read order), the bench readings, and `hardware/stimulus/docs/readiness-v1.md`, which lists what isn't proven.

### Transformer maker
Use `hardware/stimulus/docs/t2-rfq.md`: a message per kind of maker. One inquiry is out already ([Tianwang](../hardware/stimulus/audit/t2-quotes/tianwang-ee57.md)).

## After someone helps
1. Write what they said the same day: ranchers in `docs/interviews/`, technical notes in `docs/audits/`. No names, places or phone numbers; this repo is public.
2. Mark it as outside input, not a decision.
3. Tell them what changed because of it.
