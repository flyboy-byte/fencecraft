# T2 quotes: how to ask makers (notes for the owner)

Written 2026-12-12 (Claude, PROPOSED; owner asked for a detailed spec, Alibaba notes and a short message; 2026-12-12 evening: a 50-100 word message per kind of maker and an Alibaba walkthrough). **One
inquiry sent 2026-12-16, datasheet received and follow-up sent 2026-12-19** (`../audit/t2-quotes/tianwang-ee57.md`). Outreach and spending are the owner's word only (AGENTS.md). The spec to attach:
[t2-spec.md](t2-spec.md) (export it to PDF: `pandoc t2-spec.md -o t2-spec.pdf`, or the copy in project files).
It replaces the 2026-12-08 draft (`../archive/transformer-inquiry-2026-12-08.md`, 6.8 µF and ferrite numbers); that file still holds the questions for the charger transformer's second source (XR6014D), not repeated here.

## When to send (scope, PROPOSED Claude 2026-12-12; the owner decides)
Asking costs nothing and commits to nothing; buying samples does. So the two are timed apart.

| Step | When | Why then | Cost |
|---|---|---|---|
| 1. Measure the owner's energiser (#137, `t2-energiser-reference.md`) | before step 2, any free afternoon | its ratio, core and turns give the makers a real reference and let us sanity-check their replies | $0 (Fluke) |
| 2. **Send the messages** (5-8 Alibaba suppliers, 1 US shop) | **the week v1 is ordered** | replies take days, samples take weeks (INFERRED); sending then lands samples near when v1 reaches its full-voltage tests | $0 |
| 3. Fill the comparison table, run the best part through `sim/xfmr_sat.py` | as replies come in | a part that fails the sim is dropped before money moves | $0 |
| 4. **Order 5 samples** from one or two suppliers | after v1 passes bring-up T0-T7 (charges, holds, dumps, fires into the 10 Ω + air-coil dummy) | if v1 fails the go/no-go (#50) the T2 spec changes, and samples bought before that may be wrong | sample fee + courier (unknown until quoted) |
| 5. Measure the samples on v1 (★ tests, `bringup-v1.md`) | when they arrive | the first real T2 numbers | — |

**Hold the send** if any of these changes first: the energy ceiling (#113: 1 J vs ~0.45 J changes the core and size),
the store (#121), or the hybrid (#143) shows on the bench that hair breaks without a transformer. Then reissue the spec.
**Send earlier** only if lead time turns out to be the bottleneck (a supplier says 6+ weeks for samples).

## Messages: one per kind of maker (50-100 words each)
Each goes with the spec PDF attached. Short, numbers only: a sales rep forwards it to an engineer, and the engineer
reads the PDF. Replace `[name]`. Leave out phone numbers and the home address until a supplier is chosen.

**1. Alibaba: sales rep at an electric-fence energiser factory** (they already build this part; ask for theirs first)
> Hi, I'm looking for the **output transformer from a battery fence energiser** (0.3-1 J class), bought as a part.
> Our circuit: 15 µF capacitor at 312 V, SCR discharge. We need about 1:40 ratio, potted, -40 to 85 °C, small
> (≤ 45 mm cube). Spec attached. Could you send the datasheet of your closest transformer, the price for 5 samples
> with shipping to the USA, and prices at 50 and 100? Thank you, [name]

**2. Alibaba or LCSC: engineer at a custom transformer factory** (builds to print; asks for the hard numbers)
> Hello, please quote a custom **potted HV pulse transformer** to the attached spec. Drive: 15 µF at 312 V, SCR,
> ~250 A peak, ~40 µs, one direction. Ratio ~1:40, **leakage ≥ 7 µH**, primary ≤ 0.1 Ω, secondary ≤ 150 Ω,
> secondary withstands 30 kV peak, -40 to 85 °C, ≤ 100 g. We need 5 samples with a test sheet, then 50-100.
> Which core would you use, and what are the sample cost, lead time and setup fee? Thank you, [name]

**3. Email: applications engineer at a US custom magnetics shop** (a price and design check; expect higher prices)
> Subject: RFQ: potted capacitor-discharge output transformer, 5 prototypes
>
> Hello, I'm building an open-source GPS livestock collar and need its fence-energiser-style output transformer.
> 15 µF at 312 V through an SCR, ~250 A peak, ~40 µs, unidirectional flux. About 1:40, leakage ≥ 7 µH, 30 kV
> secondary insulation, potted, -40 to 85 °C, ≤ 45 mm cube. Spec attached. Could you quote 5 prototypes and 50-100
> units, with lead time and NRE, and tell me what you'd change? Thanks, [name]

## Alibaba, step by step
1. **Account.** Sign up at alibaba.com as a buyer (free). Fill in the profile's name and "company" (Fencecraft is
   fine): suppliers answer filled-in profiles first. Use a separate email address if you want to keep spam off yours.
2. **Search.** Type `electric fence energizer transformer` and press search. Then repeat with `fence charger
   transformer`, `high voltage pulse transformer`, `potted high voltage transformer`.
3. **Filter.** In the left bar (or "Filters" on the app) tick **Verified Supplier** and **Trade Assurance**. Sort by
   relevance, not price.
4. **Open a supplier, check four things** (the supplier's page, "Company profile" tab):
   - Business type says **Manufacturer** (or "Custom manufacturer"), not "Trading company".
   - **3 years or more** on Alibaba (the "3 yrs" badge by the name).
   - Their products include **energisers, ignition coils or HV transformers**.
   - Response rate and time are shown; prefer ≥ 80 % and ≤ 24 h.
   Pass: add it to the list. Aim for **5-8 suppliers**: 3-5 energiser factories (message 1), 2-3 transformer
   factories (message 2).
5. **Make the PDF** once: `fencecraft-t2-spec.pdf` (project files, or `pandoc t2-spec.md -o t2-spec.pdf`).
6. **Send.** On the supplier or product page press **Contact Supplier** (or "Chat now"). Paste message 1 or 2,
   attach the PDF with the paperclip, send. Ignore "minimum order" on the product page: samples are asked separately.
7. **Optional: post an RFQ** (top menu, "Request for Quotation"): product name "Output pulse transformer for fence
   energiser", quantity 5 pieces, paste message 2, attach the PDF. It reaches many factories; expect generic replies.
8. **Wait one night.** China is 14 h ahead of Central time; replies come overnight. No reply in 3 days: send the
   follow-up below once, then drop them.
9. **Read each reply** against the table under "Comparing what comes back" and fill in its row. Datasheet with
   numbers = keep. "Yes we can make" with nothing attached = ask once for numbers, then drop.
10. **Before any money:** bring the table back here. The choice of supplier and the sample order are the owner's.
11. **Paying for samples** (once chosen): ask the rep for a **Trade Assurance order** (they create it; you pay inside
    Alibaba, by card). Never bank wire, Western Union or PayPal outside Alibaba, whatever they say: it's the common
    scam, and it loses the refund protection. Ask for the test sheet (ratio, inductances, resistances, hipot) before
    they ship.
12. **Save** each quote and datasheet in `hardware/stimulus/audit/t2-quotes/<supplier>.md`, without contact
    details: the repo is public.

**Follow-up** (step 8, no answer after 3 days):
> Hi, following up on the transformer quote (spec attached again). Could you tell me whether you can make this, and
> the sample price? Thank you, [name]

**Reply to a rep who answers without numbers** (step 9):
> Thank you. Before samples, could you send the transformer's datasheet: turns ratio, primary inductance, leakage
> inductance, winding resistances, hipot test, size and weight? Thank you, [name]

**Costs, unknown until quotes:** sample fee plus courier (DHL/FedEx), and possibly US import duty (rate not checked).
Finding these numbers is what this round is for.

**Found so far (2026-12-19, supplier follow-up pending reply):** [Tianwang EE57](../audit/t2-quotes/tianwang-ee57.md), a $10 sample listing (different model code, price unconfirmed), too big for the
collar; no smaller match yet.

## Comparing what comes back
One row per supplier; the decision is the owner's.

| Supplier | Existing or custom | Ratio | Leakage µH | DCR p / s Ω | Hipot | Size mm | Mass g | Sample $ + ship | Lead time | $ @50 | $ @100 | Setup $ | MOQ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Tianwang TW-G-EE57 | Datasheet V2 | 1:30.77 full | Pending | 0.15 / 104 full | 16 kV body, impulse unverified | 61 × 51.5 × 48 | Pending | Pending | Unknown | Pending | Pending | Unknown | Unknown |

Then: run the best part's numbers through `../sim/xfmr_sat.py` and `../sim/system.py` before buying samples. A part
with leakage under 7 µH still works with an air coil in series (`t2-core-2026-12-10.md`).

## What the first order ties up

Proposed by Codex, December 18, 2026. Compare cash required before assembly with cost per consumed part.
Keep vendor replies private. A posted price break at 50 does not establish a minimum order of 50.
The EE57 listing above remains a size mismatch. These invented inputs illustrate the arithmetic only.

```sh
python -m tools.t2_lot --need 5 --minimum 50 --pack 10 --unit 6 --landed-extras 50 --setup 100 --samples 25
```

Enter one T2 per attempt plus deliberate spares in `need`. Confirm the supplier's actual minimum and
order multiple (use 1 for singles). Check the resulting order quantity against the quoted unit tier.
Include freight, duty and fees for that lot in landed extras. Include only incremental setup and
qualification sample costs after any supplier credits. Keep unknowns blank in the comparison until
confirmed. The calculator requires every field. Use zero for confirmed exclusions.

The example commits $475. Five parts consume $35. Another $315 sits in stock and $125 goes to
qualification and setup. If a revision strands the other 45, this trial absorbs $95 per attempt.
For comparison, five compatible samples at $10 plus $20 total freight would cost $70. Even at a higher
sticker price a small order can preserve cash. Requote each quantity and price the repeat lot
without charging one-time costs again. Count only usable inventory as reusable.

Record the drawing revision, written exceptions, sample ship date, production lead time after acceptance,
expiration date, payment terms and second source. Request the same drawing and quantity breaks from
the alternate. Keep the existing technical review and owner purchase decision separate from cost.

Run `python -m pytest tests/test_t2_lot.py` to check the lot calculation.

## Where the spec's numbers come from (internal; not for the maker)
| Spec item | Source |
|---|---|
| 15 µF, 312 V, 345 V, 442 V, 0.73 / 0.98 J | `../STATE.md` decisions in force (#121, OV cut, TVS) |
| 190-260 A loaded, ~350 A open, 4.2 mV·s, ~20 µs quarter period | `t2-core-2026-12-10.md` (sim, 12 µH); audit E7 |
| ≥ 7 µH leakage (SCR 50 A/µs) | `../review/ENGINEERING-AUDIT.md` E2-2; BT151D datasheet |
| N·Ae ≥ ~42-45 steel, ~190 ferrite | `t2-core-2026-12-10.md` (INFERRED, typical ΔB) |
| DCR effects (0.1 Ω primary, 150 Ω secondary) | `../CANDIDATE.md` (sim, `output_compare.py --rpri`) |
| 0.394 J into 400 Ω | `../archive/STATE-to-2026-12-11.md` #121 (sim) |
| 20-25 kV open circuit | `../options/A-transformer.md` (sim, `xfmr_sat.py`), 6.8 µF store: re-check at 15 µF |
| One pulse per ~2 s, for 1 minute | `../CANDIDATE.md` charge time (sim ~1.6-2 s to 312 V); the 1 minute is PROPOSED (Claude). The firmware's dose limits are deliberately not used: they are interim and must not shape hardware (#135) |
| S2 in phase with P1; freewheel diode across the store | `../audit/FINDINGS-B-math-claude-2026-12-12.md` M1; netlist D4 (HV, GND) |
| ~45 mm cube, ~100 g | `t2-core-2026-12-10.md` (INFERRED from core families) |
| 30 kV hipot, 15 kV DC 60 s, 200,000 pulses, 1 m drop, M3 mounting, lead sizes | PROPOSED (Claude), not from a test or standard: change freely |
| Cold end S2 near ground through the 0.1 Ω shunt | `../gen/gen_sch.py` T2, R36 |
