# T2 quotes: how to ask makers (notes for the owner)

Written 2026-12-12 (Claude, PROPOSED; owner asked for a detailed spec, Alibaba notes and a short message). **Nothing
has been sent.** Outreach and spending are the owner's word only (AGENTS.md). The spec to attach:
[t2-spec.md](t2-spec.md) (export it to PDF: `pandoc t2-spec.md -o t2-spec.pdf`, or the copy in project files).
It replaces the 2026-12-08 draft (`../archive/transformer-inquiry-2026-12-08.md`, 6.8 µF and ferrite numbers); that file still holds the questions for the charger transformer's second source (XR6014D), not repeated here.

## The short message (Alibaba chat or a quote form)
Paste as is, with the spec PDF attached. About 90 words: suppliers answer short, numeric messages fastest.

> Hello. We need a custom **output pulse transformer for a small electric fence energiser** (capacitor discharge,
> SCR). Primary: 15 µF charged to 312 V, ~250 A peak, ~40 µs pulse. Ratio about 1:40, leakage inductance ≥ 7 µH,
> secondary insulation 30 kV peak, fully potted, -40 to 85 °C, target ≤ 45 × 45 × 40 mm and ≤ 100 g.
> Full spec attached. We need **5 samples** now, then 100-1,000.
> Do you already make an energiser transformer close to this? Please send its datasheet, sample price and lead
> time, and prices at 100 / 1,000. Thank you.

## The email version (winding houses, US shops)
Subject: RFQ: potted output pulse transformer, fence-energiser type, 5 samples

> Hello,
>
> I'm building an open-source GPS livestock collar (Fencecraft) with an electric-fence-style pulse stage, and I'm
> looking for a maker for its output transformer. Spec attached; the short version:
>
> - Drive: 15 µF film capacitor at 312 V (345 V max) discharged by an SCR; ~250 A peak, ~40 µs half-sine, unidirectional flux
> - Ratio ~1:40; leakage inductance ≥ 7 µH (primary, secondary shorted); primary ≤ 0.1 Ω, secondary ≤ 150 Ω
> - Secondary to primary/core: withstand 30 kV peak pulses; hipot every unit
> - Fully potted, -40 to 85 °C, ≤ 45 × 45 × 40 mm, ≤ 100 g
> - 5 samples with a test sheet (ratio, L, leakage, DCR, hipot), then 100-1,000 a year
>
> Could you quote samples and volume pricing, lead time and any setup cost? If you already make a fence-energiser
> output transformer near this, its datasheet would be the best start.
>
> Thanks,
> [name]

Leave out phone numbers and the home address until a supplier is chosen.

## Alibaba notes

**Two ways in.**
1. **Message suppliers directly** (best): search, open 5-8 supplier pages, "Contact supplier", paste the message,
   attach the PDF. You choose who answers.
2. **Post a Request for Quotation (RFQ)** (alibaba.com → "Request for Quotation"): paste the message as the
   description, attach the PDF, quantity 5 pieces. Many quotes arrive, most generic. Use it to widen the net, not
   instead of 1.

**Search terms** (try each; the useful ones are energiser factories, not general transformer shops):
`electric fence energizer transformer` · `fence charger output transformer` · `electric fence pulse transformer` ·
`high voltage pulse transformer custom` · `potted high voltage transformer EI` · `energizer spare transformer`.

**Picking suppliers** (check on the supplier page):
- **Manufacturer**, not trading company (the tag on the page; trading companies relay questions and add delay).
- **Verified** supplier, **Trade Assurance** offered, ≥ 3 years on Alibaba.
- Their product list already has fence energisers or HV pulse/ignition transformers. A factory that makes whole
  energisers knows this part best and may sell its own transformer as-is.
- Aim for 5-8 contacts: a mix of energiser factories and custom-transformer factories.

**What good replies look like.** Read each reply for these; a supplier who answers none of them is out:
| Ask | Good sign | Bad sign |
|---|---|---|
| Existing part? | datasheet with ratio, inductances, hipot | "yes we can" with nothing attached |
| Leakage (E2) | a number with the test frequency | no idea what leakage is |
| Insulation (I1-I2) | names its hipot test and level | "30 kV no problem" without a test |
| Samples | price, lead time, test sheet per unit | MOQ 1,000 before any sample |
| Price | per-unit at 100 / 1,000, setup cost separate | one number for everything |

**Money and safety on Alibaba.**
- Pay **only through Alibaba with Trade Assurance**. Never by bank wire or PayPal outside the platform, whatever a
  seller says (the common scam).
- Expect a **sample fee plus courier** (DHL/FedEx). How much is unknown until quotes come back; that is what this
  round finds out. US import duty on a transformer from China may add a share on top (rate not checked).
- Ask for a **proforma invoice** before paying, and the test sheet before they ship.
- Keep every quote and datasheet: save them in `hardware/stimulus/audit/t2-quotes/` (one file per supplier).
  Delete the supplier contact details from anything committed: the repo is public.

**Timing.** Replies usually come overnight (China is 13-14 h ahead of Central time). Samples of a custom potted part:
expect weeks, not days (INFERRED, typical; the quotes will say).

## Comparing what comes back
One row per supplier; the decision is the owner's.

| Supplier | Existing or custom | Ratio | Leakage µH | DCR p / s Ω | Hipot | Size mm | Mass g | Sample $ + ship | Lead time | $ @100 | $ @1,000 | Setup $ | MOQ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|

Then: run the best part's numbers through `../sim/xfmr_sat.py` and `../sim/system.py` before buying samples. A part
with leakage under 7 µH still works with an air coil in series (`t2-core-2026-12-10.md`).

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
| 2 per event, 5 s, 20 per day | `firmware/common/include/op/limits.hpp`; SPEC §7 |
| ~45 mm cube, ~100 g | `t2-core-2026-12-10.md` (INFERRED from core families) |
| 30 kV hipot, 15 kV DC 60 s, 200,000 pulses, 1 m drop, M3 mounting, lead sizes | PROPOSED (Claude), not from a test or standard: change freely |
| Cold end S2 near ground through the 0.1 Ω shunt | `../gen/gen_sch.py` T2, R36 |
