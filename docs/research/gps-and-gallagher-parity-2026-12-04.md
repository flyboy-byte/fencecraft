# GPS accuracy and parity with Gallagher eShepherd

2026-12-04, Claude, after the owner talked to a Gallagher user ([notes](../interviews/2026-12-04-gallagher-user.md))
and put the same question to Codex. Evidence tags: **DOC** a maker's or university document, **REP** reported or a
vendor claim, **UNCHECKED** passed on from Codex and not read here, **INF** worked out here.

## The question (owner)
"Can we even do that with mesh? And how do we get accuracy? Gallagher apparently is about 3 feet and how do we compete
with that?"

## Radio and position are separate
The radio (star, repeaters or mesh) carries fences and reports. Position comes from the collar's GNSS part, so the
network shape doesn't change accuracy (INF). LoRa ranging is not a way to place a cow to a few feet (INF).

## GPS options
| Option | Typical error, open sky | Cost to us | Evidence |
|---|---|---|---|
| Single band: L76K on the chosen board | about 2.5 m (8 ft) CEP | none; already chosen (#101) | DOC for the L76 family, [data brief](https://kamami.pl/dl/quectel_l76_data_brief.pdf); no L76K figure found; **never measured** |
| Newer single band (LC76G) | 1.5 m CEP | different module | REP, Quectel |
| Dual band L1+L5 (LC79H series) | about 1 m (3 ft) | different module or board; price and power not checked | DOC series figure, [Quectel](https://www.quectel.com/blog/document/gnss-lc79h-series/) |
| RTK, corrections from our base | centimetres | corrections about once a second ([SparkFun](https://docs.sparkfun.com/SparkFun_RTK_Everywhere_Firmware/correction_transport/)), competing with all other radio traffic; dearer receivers, more power | INF on the fit; byte rate over our radio not worked out |

CEP means half the fixes fall inside it, so many are worse. Trees, a lying cow and the antenna on a neck all make it
worse. The Wio Tracker L1's other upgrade paths are in
[hardware-options](../../firmware/docs/hardware-options.md) §2 (u-blox M10; Heltec's UC6580).

## What the others claim
| | Figure | Evidence |
|---|---|---|
| eShepherd | ±1 m when within 20 m of a virtual fence | REP, [Gallagher FAQ](https://am.gallagher.com/solutions/eshepherd/faq). Whether it is dual band: not found |
| ES-1 audio warning | starts within 5 m of the virtual boundary (ours: 15 m zone) | REP, same Nebraska paper |
| eShepherd ES-1 neckband | 2.5 m CEP50, 5.3 m CEP95 | REP: a University of Nebraska [paper](https://academic.oup.com/tas/article/doi/10.1093/tas/txag138/8790346) (2026) says the neckbands were "preliminarily tested" to this; no method, tester or citation given. Not an accuracy study |

## Price and power of dual band (G6, looked up 2026-12-04)
All REP: search-tool readings of maker and shop pages, not opened and checked.

| Part | Dual band | Price | Tracking current |
|---|---|---|---|
| L76K (ours) | no | on the board | 29 mA, GPS+BeiDou ([hardware design](https://files.waveshare.com/upload/d/db/Quectel_L76K_Hardware_Design_V1.0.pdf)); other listings 18-41 mA |
| Quectel LC79H (AL), module | L1+L5 | about $11 ([Techship](https://techship.com/product/quectel-lc79h-al-gnss-smt/?variant=001)) | 33 mA ([spec](https://www.quectel.com/content/uploads/2024/03/Quectel_LC79HAL_GNSS_Specification_V1.3-3.pdf?wpId=114202)) |
| Heltec Wireless Tracker V2, whole board (ESP32-S3, UC6580) | L1+L5 | about $35-37 ([listing](https://hexaspot.com/products/heltec-wireless-tracker-v2)) | not checked |

So dual band need not cost much in money or GPS current (INF). What isn't known: the antenna it needs, its fix quality on a
neck, and an ESP32-S3 board's much higher idle draw than the chosen nRF52840.

## Where accuracy matters (INF, not tested)
Our warning zone is 15 m, so a few metres should change little on open pasture, and more on narrow lanes, thin strips
and paddock corners. The simulator's GPS error is an assumption (about 1.5 m per axis), so its containment results say
nothing about a real part.

## Simulated GPS error (G1, run 2026-12-04)
40 cows, 3 days, seeds 1-3, 15 m warning zone, static paddock. Slow GPS error 0.8 / 1.5 / 2.1 / 3.0 m per axis, about
1.1 / 1.9 / 2.5 / 3.6 m CEP50 with the unchanged fix-to-fix noise (INF). Means per cow per day; escapes are per run.
Raw results: `runs/g1-gps-2026-12-04/` on the owner's laptop (not committed). Rerun with `tools/gps_sweep.py` (2026-12-05), which also logs the error each run produced (Codex #74): at sigma 1.5 one short strip run gave radial p50 2.0 m, p95 4.6 m.

| Layout, error | Warnings | Warnings with the cow truly over 15 m inside | over 18 m inside | Pulses | Escapes (3 days) | Inside |
|---|---|---|---|---|---|---|
| Open 300 x 390 m, 0.8 | 13.0 | 4.0 | 0.1 | 0.79 | 0.3 | 99.99 % |
| 1.5 | 14.2 | 5.1 | 0.6 | 0.79 | 0.3 | 100 % |
| 2.1 | 15.0 | 6.2 | 1.4 | 0.74 | 1.0 | 99.97 % |
| 3.0 | 13.3 | 6.6 | 3.2 | 0.66 | 1.0 | 100 % |
| Strip 60 x 390 m, 0.8 | 272 | 58 | 1.5 | 10.8 | 42 | 97.9 % |
| 1.5 | 269 | 69 | 6.4 | 10.6 | 48 | 97.7 % |
| 2.1 | 277 | 78 | 15 | 11.0 | 47 | 97.9 % |
| 3.0 | 279 | 88 | 29 | 10.5 | 45 | 98.2 % |

**Against what was written down first:**
- Open paddock, as expected for escapes, pulses and containment: no difference beyond seed spread. Warnings did rise
  from 0.8 to 2.1 m (13 to 15 a cow a day, seed ranges apart).
- Strip, **not as expected:** warnings, pulses, escapes and containment did not get worse with more error.
- Warnings given well inside the line rise steadily with error in both, as expected, but are not "small" in the strip.
  "Over 15 m inside" has a floor even at 0.8 m (timing and a warning carrying on), so read "over 18 m" for GPS.

**What it means (INF, simulator only):** better GPS mostly buys fewer warnings that a cow can't make sense of, not
better containment. Layout matters far more: the strip had about 13 times the pulses of the open paddock at any error.
**Limits:** the GPS error model and the cows' response are assumptions; no trees, corners or lanes; the strip also holds
the same herd on a fifth of the ground, so width and crowding are mixed; nothing here shows how a real cow learns from a
false warning, which is the likely cost.

### Width or crowding? (G1b, expectation written 2026-12-05 before the run)
Same 60 m strip with 8 cows (the open paddock's head per acre), GPS error 0.8 and 3.0 m, seeds 1-3, 3 days.
**Expected:** pulses per cow-day fall well below the crowded strip's 10.5-11 but stay above the open paddock's ~0.7-0.8
(a narrow strip puts more of each cow's grazing near a line); warnings deep inside the line still rise with error.
**Would change the view:** pulses near the open paddock's level, which would mean crowding, not width, drove the strip.

**Result (2026-12-05, `tools/gps_sweep.py`, 3 seeds; per cow per day; realised GPS error measured in the run):**

| Strip 60 m, 8 cows | Warnings | over 18 m inside | Pulses | Escapes (3 days) | Inside | Error p50 / p95 | Across the line p95 |
|---|---|---|---|---|---|---|---|
| sigma 0.8 | 115 | 1.5 | 4.0 | 1.7 | 99.5 % | 1.4 / 3.2 m | 2.3 m |
| sigma 3.0 | 136 | 24.5 | 4.2 | 0 | 99.6 % | 4.3 / 10.2 m | 7.6 m |

As expected: pulses sit between the open paddock (~0.7-0.8) and the crowded strip (~10.5-11), so a narrow strip costs
about five times the open paddock's pulses on its own, and crowding it five-fold roughly doubles that again. Pulses and
containment still don't move with GPS error; warnings well inside the line do (1.5 to 24.5 a cow a day). Fixes within
20 m of the line put on its wrong side: under 1 % at both errors. Simulator only; the cows' response to a false warning
is the open question.

## Parity with eShepherd
| Area | eShepherd | Fencecraft today | Gap and what to do |
|---|---|---|---|
| Collar price | $250-300 (DOC, [June 2026 comparison](https://rangelandsgateway.org/sites/default/files/2026-06/VF-Comparison-06-2026.pdf), read by extraction); contact: ~$300 | $199 proposed, ~$70-125 cost on paper | Pulse board unbuilt (#50) decides it |
| Yearly fee | ~$2 a month (contact); $18 / $24 a neckband in the same sheet; other reports up to $4.50-6.50 a month | none | Keep: no required fee |
| Base station | $5,000-6,000 if needed; [cellular neckbands avoid it](https://am.gallagher.com/en/News/eShepherd-cellular-connectivity) (REP) | ~$300 | Our widest gap in our favour; range never tested (T5) |
| Position accuracy | ±1 m near the fence (REP) | unmeasured | Simulate, then bench (below) |
| Warranty | "amazing" (contact); 3 years typical on neckbands and base stations, defects only (DOC, [policy](https://am.gallagher.com/Warranty)) | none | Test the offer: spare collar with the herd, owner swaps it, parts at cost |
| Battery | solar, 7-10 years (vendor, same sheet) | paper and simulator only | Bench T3; ranch-year run with the new GPS mode |
| Proven on cattle | sold and in use | never on an animal | Hardware first |
| Try before buying | not found | live public ranch and private sandboxes | Ours |
| Open, self-hosted, repairable | no (INF) | yes in software; hardware not designed | Ours, if ranchers value it |

Five-year cost table: [business plan §3](../business/business-plan.md). It leaves out spares, repairs and support.

## Next steps
1. ~~Simulator~~ (done, above): the same herd and fence at 1, 1.5 and 3 m of GPS error (and a lane or strip); count false cues, pulses and
   escapes. Says whether 3 ft is worth paying for. Free.
2. Bench, when there is money: L76K beside a dual-band module on a surveyed point, open sky and under trees; 50 %, 95 %
   and worst error, age of fixes, current drawn.
3. ~~Get the independent ES-1 study and Gallagher's warranty page; read them.~~ Done 2026-12-04, below.

## Gallagher's warranty (read 2026-12-04)
[Customer Warranty Policy](https://am.gallagher.com/Warranty), updated 2023-12-01, North America. DOC for the first two
rows; the claim terms come from a fetch tool's summary of the rest of the page, so check before quoting.

| | Terms |
|---|---|
| Length | eShepherd neckbands and base stations: 3 years typical, from purchase; the packaging states the exact period |
| Covers | defects in workmanship or materials. Not software or services. Excludes theft, acts of God, misuse, water beyond the IP rating, wear and tear, data loss |
| Claim (summary) | through the reseller or Gallagher, within 20 days, with proof of purchase; the customer pays their own claim costs |
| Remedy (summary) | repair, replace or refund, Gallagher's choice; no turnaround stated |

Animal damage, shipping and labour are not mentioned in the part read. A separate study with a stated method was not
found; an [MDPI paper](https://www.mdpi.com/2076-2615/16/17/2732) reported by a search as measuring about 1 m mean
deviation on three collars refused the fetch (UNCHECKED).
4. Ask the contact the questions in the interview notes.
5. RTK only if 1 and 2 show we need it.
