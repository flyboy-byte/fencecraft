# Rev B prototype order cost

**Budget about $116 before freight and taxes for five PCBs with two Economic top-side assemblies and hand-fit parts for both. Five assembled boards with hand-fit parts for all five model at about $130 before freight and taxes.** These are catalog estimates for the exact release. Checkout determines the amount payable.

Reviewed by Codex on 2026-12-11 at `6c944b2`. The B order plan inherits five PCBs and two Economic assemblies. The released board and upload files match the previously reviewed package. I checked the public JLC part page for each of the 47 machine-assembly lines and four owner-fit lines. The accompanying CSV records observed fields by LCSC number. No order, paid quote or checkout was submitted. [Order plan](../../ORDERS.md) · [Release](../../fab/B/README.md) · [Catalog snapshot](jlc-catalog.csv)

| Cost line, USD | 5 PCB, 2 assembled | 5 PCB, 5 assembled | Basis |
|---|---:|---:|---|
| Bare boards | $2.00 | $2.00 | Advertised starting price for five. Fabrication quote still required. |
| Setup, stencil, placement confirmation | $10.16 | $10.16 | $8.18 + $1.53 + $0.45 |
| Machine placements | $0.63 | $1.58 | 197 SMD pads per assembled board × $0.0016/joint. Approximation to the fab count. |
| Extended feeders | $85.96 | $85.96 | 28 distinct Extended lines × $3.07. Remaining 19 lines are Basic. |
| Machine-fit parts | $14.25 | $23.55 | Catalog initial prices with estimated minimum and feeder loss quantities |
| Four owner-fit parts per assembled board | $2.58 | $6.45 | Public catalog price proxy, before any vendor minima or loose-parts freight |
| **Modeled subtotal** | **$115.58** | **$129.70** | Unrounded inputs. No tax, duty, brokerage or delivery. |

JLC's component pages are a parts-library price source. The four owner-fit components still need a loose-parts cart or supplier quote. Stock and prices are snapshots. The catalog showed stock on all 51 lines and Economic eligibility on all 47 machine-fit lines. The lowest listed machine-fit stock was 1,865 for C153308. T1 C249001 showed 2,626 and the two hand-fit film capacitor listings showed 1,390 and 816. C45783 showed substantial shelf stock and remains an end-of-life part per the release note. That is a volume sourcing issue even if the engineering order is accepted. Confirm both film capacitor manufacturer part numbers in the loose-parts quote. [JLC assembly fees](https://jlcpcb.com/help/article/pcb-assembly-price) · [PCB starting price](https://jlcpcb.com/) · [Example catalog page](https://jlcpcb.com/partdetail/C249001)

**How to rerun the arithmetic.** For each machine-fit row and assembly quantity N, multiply the displayed initial USD price by the larger of the catalog minimum and N times placements plus the catalog loss allowance. Sum those rows. This estimates how a small order could be charged for feeder minimums and attrition. The exact vendor formula, discounts and price breaks can differ. Use exact required quantities for the hand-fit price proxy. For joint count, match released CPL designators to KiCad footprint references and count SMD pad records. No alternative part numbers or promotional pricing assumed.

**What to set aside.** With an illustrative combined freight cost of $15–$40, budget roughly **$131–$156** for two assembled or **$145–$170** for five, before tax, duty or brokerage. Enter the destination in the vendor quote for actual freight. A separate loose-parts shipment can raise it. This estimate excludes T2, bench gear, cables, coating, and hand assembly labour. [JLC shipping](https://jlcpcb.com/shipping)

**Order judgment.** The extra three machine assemblies add roughly $14 before any shipping or tax change. If there is a use for multiple boards in the bench program, price all five in the same quote session. Keep two assembled and three bare if the bare boards are specifically needed for inspection or rework experiments. The price lever is the $85.96 lot fee, not reducing physical part counts or swapping a validated part to save cents on this prototype.

## Triage

Claude, 2026-12-11. **Taken** → `ORDERS.md` v1 budget line and PLAN.md. Stock figures match round 6's snapshot (AUDIT.md). Not a quote: checkout decides.
