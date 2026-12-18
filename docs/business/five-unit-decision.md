# Should we build the next batch?

Proposed by Codex, December 18, 2026. No sales price or purchase is approved.

The five boards can tell us how much work a good board takes, how often we have to do it twice, and which
parts make the next batch expensive. A finished collar still needs the rest of the hardware and testing.
Price one complete, serviceable collar before buying five sets of every remaining part.

## What we know today

The [December 15 order ledger](../../hardware/stimulus/ORDERS.md) records $228.38 for five assembled
boards and $31.09 for loose parts. That is $259.47 committed. The second order includes spares.
Charging all of it to the batch gives the following conservative allocation before hand work.

| Accepted boards from five | Cash allocated per accepted board |
|---|---:|
| 5 | $51.89 |
| 4 | $64.87 |
| 3 | $86.49 |

The December 7 [collar concept](../../hardware/collar/bom.py) adds $144.59 in retail parts and
$45 of estimated assembly labor. Combining those figures with the five-pass allocation gives
**$241.48 per attempt** before T2, electrode integration, extra build time or any packaging redesign.
This mixes prototype purchases and estimates. The shell and counterweight may change when T2 is fitted.
Replace displaced parts instead of charging twice. No supplier quoted this total.

The $74.16 in extended loading fees and $52.40 in JLC shipping together account for $25.31 per ordered
board. Ask for delivered quotes at 5, 10, 25 and 100 on the same revision, with a separate setup line.
Keep duty, freight, rejected parts and minimum order quantities visible. Dividing today's freight by 100
would assume the next shipment costs exactly the same.

## The $100 test

At 95% yield the [owner's approximate $100 target](../decisions.md) allows $95 per attempt.
The concept at 100 already uses $81.45 in parts and $12.50 in labor, leaving **$1.05**.
The [board parts estimate](../../hardware/stimulus/docs/cost-v1-2026-12-11.md) alone was $3.35 at 100
before PCB fabrication, assembly, freight and T2. The current estimates cannot all hold at $100.
Every extra $10 per attempt needs $10 of savings elsewhere to keep that target.
At $30/hour, saving ten minutes saves $5 per attempt. Measure the time before automating it.

## SWOT for a local pilot

| Factor | Evidence and uncertainty | What would change the decision |
|---|---|---|
| Strength | The collar evaluates the boundary locally. The owner can self-host. Bench pairing and swappable parts could make local service practical. | Demonstrate a disconnected base and a replacement on a bench. Time the entire recovery through a confirmed report and restored fence. |
| Weakness | The current cost estimate omits the complete pulse stage. Winter energy and final packaging remain unmeasured. | Weigh, cost and time one complete build. Compare measured daily consumption with the proposed panel budget. Revise the enclosure and parts list together. |
| Opportunity | A prospective user asked for grazing plans from a map. Local service and ownership may matter to buyers who already know commercial systems. | Have three ranchers plan a real rotation and compare a written five-year installed offer against their actual alternative. Record refusals and the reasons. |
| Threat | Existing suppliers may win on replacements and support. One trip can erase the return on a small installation. Component availability can force redesign. | Stress the quote with an extra visit and a replacement. Get a second T2 lead time, quantity break and delivered price. Hold volume orders if only one unverified source works. |

## What to record on the five

Use one line per serial number. Keep original failures even after a successful repair. Record revision,
lot, fault, replacement parts, operator, hands-on minutes and final disposition. Track elapsed waiting
time separately from paid hands-on work. Use the existing [hardware readiness process](../../hardware/stimulus/docs/readiness-v1.md).
A cost pass never authorizes animal use.

| Stage | Decision |
|---|---|
| Receipt | Reconcile both invoices and count usable parts, spares and shortages. Photograph defects before repair. |
| First article | Complete the first build and record fit, test results, consumption and time. Stop duplicating a repeatable defect. |
| Repeats | Use the same build record for the remaining units. Have a second person follow the instructions on one. Record every intervention. |
| Service | Time diagnosis, swap, recovery and return shipping. Keep a reference unit if useful. A retained reference cannot fill a customer order. |
| Next order | Compare the smallest repeatable delivered lot with a larger lot, including cash committed before a sale. Decide whether to repeat, redesign or defer. |

Even five passes in five attempts are weak evidence of manufacturing yield. If independent units each
had an 80% chance of passing, all five would pass about 33% of the time. Shared defects weaken that
assumption. Keep testing 80%, 90%, 95% and 100% scenarios and separate first-pass yield from salvage.

## Run the worksheet

From the repository root, use a new local file for each batch. The runs folder is ignored by Git.
Keep invoices and ranch names private.

```sh
mkdir -p runs
python -m tools.five_unit --template > runs/pilot-01.json
python -m tools.five_unit runs/pilot-01.json
```

Fill in actuals as they arrive. A blank means unknown. Enter zero only when a cost really is zero.

- Pilot values cover one scope at a time. For board-only work, label it in notes and never use the result
  as finished collar cost. Use a second copy for complete collars. Record assembly, test and rework minutes
  for every slot, even scrap. Use pass, scrap, retained or pending. Record first-pass failures in notes.
- Other landed consumed is the total additional material used across all attempts including rework.
  Inventory left at cost credits unused parts from the original two orders only. Setup hours cover the
  whole lot. Tooling is shown separately. The cost per pass spreads all consumed material and labor
  over accepted units. Zero passes give no unit price.
- Repeat values are independent of the pilot. Replace body_parts with a delivered quote at the requested
  quantity. The default comes from the concept at 100. Include both assembled boards and consumed loose
  parts in pulse_landed_batch. T2, contacts, integration and other parts are per attempt. Include extra
  setup once in setup_usd. Enter total hands-on minutes per attempt including expected rework.
- Yield is the fraction ultimately accepted. Expected passes can be fractional. Order enough to cover
  sale units and spares plus a deliberate buffer. A cash limit compares the full build including paid
  labor with available cash. Add minimum-order surplus and tooling to the cash plan separately.
- The tool recomputes a [managed quote](managed-ranch-economics.md) at the repeat cost. Head means
  paying collars. Quantity means manufacturing attempts. The quote assumes stock is available and
  excludes working-capital timing. Set site to direct, bridge or lte.

## What a sale could carry

These are maximum finished collar costs for zero hardware contribution under the existing
[ranch quote assumptions](../../tools/ranch_quote.py). Included spares round up. The figures allow
for packing, payment fees, warranty and claim handling. They leave nothing for overhead or profit.

| Paying collars | Included spares | At $199 | At $249 |
|---:|---:|---:|---:|
| 5 | 1 | $145.33 | $183.42 |
| 30 | 2 | $162.81 | $205.33 |
| 100 | 5 | $165.29 | $208.43 |

Five finished collars can serve four paying animals plus one spare under this policy.
For a 30-head LTE example the existing managed model leaves about $26.24 per month after modeled
recurring costs. One extra $400 trip consumes more than a year of that contribution. Test remote
recovery before promising service. Compare actual support minutes and outage costs separately.

**Repeat a small lot** if the first article meets the separate engineering checks, the comparable
quote fits available cash, and the stressed unit cost leaves enough for support, overhead and the
owner's required return at a price a buyer will accept. **Redesign** when a measured recurring cost
breaks that case. **Defer scale** when the argument depends on unknown quotes, perfect yield,
unpaid labor or unverified demand. Record the specific number that would change the decision.
