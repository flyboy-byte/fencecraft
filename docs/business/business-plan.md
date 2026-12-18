# Fencecraft business plan (working draft)

Status: **PROPOSED** (Claude, 2026-12-01) on the owner's ask to "move forwards on planning and documenting the actual
business". Owner choices are labelled with their decision row; everything else is a proposal. Money figures are
estimates (**INF**) or vendor claims (**REP**) unless a source says otherwise. Market sources:
[market-and-funding.md](../research/market-and-funding.md); competitors: [commercial-app-screens.md](../research/commercial-app-screens.md),
[competitor-openpasture-2026-12-01.md](../research/competitor-openpasture-2026-12-01.md).

## 1. What we sell
| | |
|---|---|
| Product | Virtual-fence collars for cattle (#73), a LoRa base for the ranch (#2), and the ranch app |
| Model | **Hardware kits + optional paid service** (#8, owner; subscriptions allowed for hosting, updates, setup and custom work since 2026-12-07). Self-hosting stays free and open (#1) |
| End goal | Real collars to sell; the demo and sim are the proving ground (#70, owner) |
| Cost target | ~$100 a collar (#47, owner) |
| Where first | Texas panhandle south toward Midland, eastern New Mexico (#16) |
| Pitch, one line | Virtual fencing you own: buy the collars once and self-host free, or pay us to run and support it; no cell coverage needed, repairable, and you can try the whole thing on a simulated ranch before you buy |

## 2. Who buys first (INFERRED until interviews say otherwise)
- **Cow-calf and stocker operators with 50-500 head**, on pasture or rangeland where cross-fencing is expensive
  (~$41,000 a mile at EQIP rates, REP) and cell coverage is patchy.
- They already know the idea from Nofence, Halter, Vence, eShepherd or Monil, and balk at the yearly cost
  (~$65-100+ a head a year all-in, REP) or at towers and base stations ($4,500-12,500, REP).
- First real customers are people we know: the family running Monil, then friends' ranches (Scale 2 in ROADMAP).

For a managed sale with installation and support, see [Managed ranch economics](managed-ranch-economics.md) (PROPOSED).
Installation and support close most of the price gap below: at 30 head its example is ~$13,500 over five years. Whether a base
can be trusted unattended decides that support cost: [Base options](../../base/docs/base-options.md).

## 3. Price and unit economics (INF; re-price before quoting anyone)
For the December 15 board orders and the gap in the $100 target, use the [five-unit decision worksheet](five-unit-decision.md). The older ranges below predate those purchases.

Per collar, small batch, built on the Wio Tracker L1 (#101):
| Part | $ |
|---|---|
| Wio Tracker L1 board | 27-51 (Seeed direct ~$27-33 REP; Amazon kit $50.99) |
| 18650 cell + holder | 5-8 |
| Solar panel (~0.5 W) | 4-8 |
| Pulse board (unbuilt; #50 gate) | 15-30 |
| Pod, strap, lock, chain electrodes | 15-25 |
| Buzzer, wiring, seals | 3-5 |
| **Collar** | **~$70-125** |
| Base (Pi + base radio board + antenna + box) | ~$165-220 once per ranch |

What it means against the market (100 head, 5 years, hardware only for us):
| | Year 1 | 5 years | Per head per year |
|---|---|---|---|
| Fencecraft at a **$199 collar price**, base $300, self-hosted | ~$20,200 | ~$20,200 (+ repairs) | ~$40 |
| Nofence (~$289 collar + subscription, ~$97/head/yr all-in, REP) | | ~$48,500 | ~$97 |
| Halter ($8/collar/month + towers, REP) | | ~$48,000 + towers | ~$96 + towers |
| openpasture OpenCollar ($249 target, no stimulus yet, REP) | ~$24,900 + LTE-M data | ~$24,900 + data | ~$50 + data |

### Against Gallagher eShepherd (2026-12-04, after the first rancher data point; figures REP, not quoted)
Five years, $300 a neckband, $2 a neckband a month all year, $5,000 base station where needed; ours at $199 and a $300
base, before spares, repairs and support. [Notes and sources](../interviews/2026-12-04-gallagher-user.md).
| Herd | Gallagher with base | Gallagher cellular (no base) | Fencecraft |
|---|---|---|---|
| 30 | ~$17,600 | ~$12,600 | ~$6,300 |
| 100 | ~$47,000 | ~$42,000 | ~$20,200 |
| 300 | ~$131,000 | ~$126,000 | ~$60,000 |

**A second set (Codex #74, figures checked 2026-12-05):** the UC Cooperative Extension / NRCS
[Virtual Fencing Primer](https://ucanr.edu/sites/default/files/2026-05/Virtual%20Fencing%20Primer%20%E2%80%93%20UC%20Cooperative%20Extension%20%26%20NRCS.pdf)
(vendor table, February 2026, "contact vendors for accurate and current costs") lists Gallagher at $300 a collar for
20-59 head and $250 for 60+, from year 2 a yearly $24 (cellular) or $18 (LoRaWAN) per collar, and $6,000 for the first
base ($5,000 each after). Gallagher's own page says the monthly charge is only for neckbands active that month, and
gives no prices (quote by ranch). Five years on those figures:
| Herd | Gallagher cellular | Gallagher LoRaWAN, one base | Fencecraft |
|---|---|---|---|
| 30 | ~$11,900 | ~$17,200 | ~$6,300 |
| 100 | ~$34,600 | ~$38,200 | ~$20,200 |
| 300 | ~$103,800 | ~$102,600 | ~$60,000 |

The smallest gap, 100 head cellular, is about $14,400, or $144 a head over five years. That is what the rancher's own
extra costs (spares, labour, backhaul, self-hosting, downtime) must stay under. Separately, our ~$100 a collar margin
must carry warranty, stock and support. Two budgets, kept apart (Codex #74). A matched quote for one real ranch beats both tables.

What this says (PROPOSED, Claude; owner decides):
- **Don't claim to match it.** Their accuracy and warranty are things shipped hardware has; we have none to measure.
- **The price gap is real on paper and widest for small herds**, mostly their base station. It rests on a $199 collar
  that has a pulse board nobody has built.
- **Accuracy:** our board's GPS (L76K, single band) has not been measured. The simulator assumes about 1.5 m of error
  per axis, which is an assumption, not evidence. Measure on the bench (T1/T2) against a surveyed line before saying
  anything; hardware-options.md has the upgrade path. RTK corrections from our own base are an idea nobody has checked.
- **Warranty:** one person can't match a dealer network. The answer to test with ranchers is a spare collar shipped
  with the herd, swapped by them in minutes, with parts at cost.
- **Who not to chase:** a rancher whose Gallagher works and gets quick replacements. Look for ones priced out by the
  base station, without cell coverage, or who want to own and repair it.

At a $199 price and ~$100 cost, the gross margin is about $100 a collar before support, warranty and returns.
**Proposed price:** $179-229 a collar, base at cost (~$250-300), with a "first 5 ranches" price for pilots. Owner's call.

Hosted service (optional, #8): the engine already runs many ranches on one small VPS (sandboxes do it today). Proposed:
free up to ~25 head (hobby), then a flat ~$10-20 a ranch a month or ~$0.50 a head a month, whichever reads simpler to
ranchers (PROPOSED; ChatGPT's PR #79 models $20-50 a ranch a month with a support-hours break-even). Server cost is cents a
ranch, but support, updates and custom work are the real cost of the service and must be priced in. Never required:
self-host for free.

## 4. Why us (and what isn't true yet)
| Claim | True today? |
|---|---|
| No required subscription | By design, yes: self-hosting is free; paid service is optional (#8, 2026-12-07) |
| Works with no cell coverage | By design (LoRa + base), **range never tested** (T5) |
| Try it before you buy | **Yes, live**: public ranch + own-ranch sandboxes; nobody else offers this |
| Paddocks, rotations, guided moves, strip grazing in the app | Built and live, simulated collars only |
| Repairable, documented, open | Yes for software and firmware; hardware not designed |
| Cheaper per head | On paper; **the pulse board is unbuilt** and decides it |
| Humane, published stimulus limits | Limits in firmware; energy never measured |

## 5. What has to be true before anyone can buy (gates, in order)
| Gate | Needs | Owner decision |
|---|---|---|
| G1 Someone wants it | 5+ interviews (validation.md), 2+ pilot ranches willing; the Monil family first; send the demo link | #78: after sandbox and cows (both live now) |
| G2 Pulse board works and pays (#50) | perfboard, measured output, cost | #50 (owner) |
| G3 One collar works end to end | Wio L1 boards, board HAL, bench T1-T7, hardware-in-the-loop in the sim ([ranch-engine](../../sim/docs/ranch-engine.md) E5) | buy boards (money) |
| G4 A herd wears them | audio-only then lowest pulse, inside a physical fence, owner present (T8-T9) | welfare protocol |
| G5 Sell to a stranger | batch build, setup guide, support, warranty | later (Scale 3) |

## 6. Next 90 days (proposed; ROADMAP.md decides)
1. **Validation (G1):** send the demo to the Monil family and two other ranchers with the four questions in PLAN §5; log
   answers in `docs/interviews/`. Cheapest step with the most information.
2. **Two or three Wio Tracker L1 boards** (~$60-150) and the board HAL; battery and GPS on the bench (T1, T3).
3. **Pulse board perfboard** (G2), ~$20-40 of parts plus measurement.
4. **One sim** ([ranch-engine](../../sim/docs/ranch-engine.md) E1), then a real board in the sim (E5).
5. Decide reservations: openpasture takes $50 refundable deposits; a deposit page is the strongest demand signal, but it
   is a promise with money in it. Owner's call, after G1 answers.

## 7. Risks
| Risk | Size | What lowers it |
|---|---|---|
| Pulse board can't be made safe, effective and cheap | project-ending (#50) | perfboard and measurement before anything else hardware |
| Nobody switches from what they use | high | interviews and the demo before building more app |
| A funded competitor ships an open collar first (openpasture, Q1 2027 batch) | medium | our lead is the sim, the app and LoRa; theirs is a prototype and reservations |
| One person; support and builds don't scale | high at Scale 3 | stay at Scale 2 (friends) until it pays |
| Real cattle behave unlike the sim | medium | sim fitted to real collars; T8-T9 on a real herd |
