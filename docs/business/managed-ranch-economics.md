# Managed ranch economics

PROPOSED (Codex, PR #151, 2026-12-15). Nothing here is decided and no price is approved ([#8](../decisions.md)). The
**$150 per finished collar** is the owner's rough guess from JLC, Amazon and parts totals; the ~$100 target (#47) stands.

Fencecraft is the open-source project. The business sells finished equipment, installation, commissioning,
managed hosting, updates and support. Buying a managed deployment should require zero self-hosting work. Equipment
ownership, data export and the free self-host path preserve the customer's choices. Quote site work separately and define
what remote support, spare replacement and planned site visits the agreement includes. [Owner decision #8](../decisions.md)

## Model a quote
Check [five-unit costs and break-even limits](five-unit-decision.md) before substituting a finished collar cost.


Run `python tools/ranch_quote.py --head 30 100 --site bridge`. It ends with competitors' published prices for the same herd. The direct, bridge and LTE examples cover powered sites.
Change inputs with `--equipment`, `--install-hours`, `--travel`, `--base-price` and `--support-min`. Use
`--format json` to inspect every input and move the quote into a spreadsheet.

| Managed install example | 30 head, direct | 100 head, two-mile bridge |
|---|---:|---:|
| Customer upfront | $8,720 | $26,900 |
| Customer monthly | $79 | $149 |
| Customer five-year total | $13,460 | $35,840 |
| Upfront contribution after direct costs and reserve | $2,182 | $7,038 |
| Monthly contribution after support costs | $26.69 | $94.94 |

Illustrative inputs are $249 per collar, $150 per finished collar, 5% included spares rounded up, an 8% equivalent
full-replacement reserve plus $25 claim handling, and $5 per shipped collar for packing and outbound shipping. The service
example is $49 per ranch plus $1 per active collar per month, 30 minutes of remote support, $12 hosting, a reserve of one
$400 visit every four ranch-years, and 2.5% payment cost. Carrier data is a separate pass-through in the LTE example.
Replace each assumption with actual figures. A paid ranch-specific trip outside the included terms belongs on its own invoice.

At 30 head, an hour of remote support per month takes the service from **+$26.69 to −$3.31**. A $30/month flat plan
cannot cover the default service workload even at a much larger herd. At the $12,000 annual fixed-cost placeholder,
the 30-head direct scenario takes 38 renewing customers to cover it without new equipment sales, compared with
11 renewing customers for the 100-head bridge scenario. The model's first full-year threshold assumes 12 paid months
per site. Time-to-sale, working capital, tax, churn and actual calendar-year ramp need their own cash forecast.

The existing extension-based Gallagher scenarios are about $11,900 for 30 head on cellular and $17,200 with one
LoRaWAN base, compared with our $13,460 direct example. At 100 head the reference is about $34,600 cellular or
$38,200 with one LoRaWAN base, compared with $35,840 for our bridge example. These are different site and warranty
assumptions. They show that a cheap base can matter more than collar price and that managed Fencecraft can cost more
where cellular already works. [Published comparison and assumptions](business-plan.md#against-gallagher-eshepherd-2026-12-04-after-the-first-rancher-data-point-figures-rep-not-quoted)

## What to track before repeating the first sale

- **Production:** keep the $150 planning input and measure landed finished units by lot. The legacy tracker BOM is
  $98.89 at roughly 100 units with assumed labor and yield. The five-board prototype order records $228.38 paid
  plus $31.09 for a separate loose-parts lot. Record complete delivered parts, actual assembly and test time, rework
  and usable units. Those receipts measure prototype cash outlay. [Tracker BOM](../../hardware/collar/bom.py) · [Order ledger](../../hardware/stimulus/ORDERS.md)
- **Installation:** record materials, loaded labor and door-to-door travel on the first site. Charge a survey separately
  or include its cost in a signed install. Site-specific mast, power and weatherproof network work belong in the quote.
- **Support:** sell remote administration with a defined replacement and on-site policy. Log minutes and trips. Pool
  warranty stock across customers and track replenishment for any on-site spares. Keep founder hours visible.
- **Customer comparison:** compare five-year installed, supported cost against a current written offer for the same
  herd, terrain, seasonal use and warranty. Ask whether the quoted competitor needs a base at that ranch. Advantage at
  a LoRa site can be different from advantage at a site where a competitor covers every collar by cellular.

Discussion numbers for a first managed pilot (Codex's, not the owner's): a collar price of $249, a separately quoted powered site, and $49/ranch plus
$1/active collar/month. A signed quote needs site costs and service terms. Commercial launch
costs such as liability cover, certification and fixtures are owner inputs to `--launch-cost` once scoped.

## Would a rancher come out ahead?

Proposed by Codex, December 18, 2026. Compare one herd and the same acreage, water access,
season and number of moves. Ask what they would actually do next year. Existing paid-for wire
has no new purchase cost. Keep perimeter work that both options still require on both sides or omit it from both.

```sh
python tools/ranch_quote.py --site lte --head 30 --years 5 --ranch-work 6000 80 500 20 30
```

These are invented inputs for a sensitivity test. In order, enter the following.

| Input | Example | Measure |
|---|---:|---|
| Alternative cash over the whole term | $6,000 | Avoidable materials, fuel, hired services and fees |
| Alternative ranch hours each year | 80 | Travel, setup, moves and repairs |
| Extra Fencecraft cash over the whole term | $500 | Costs outside the quote, including uncovered replacements |
| Fencecraft ranch hours each year | 20 | Fitting, charging, checking, calls, failures and remaining fence work |
| Value per ranch hour | $30 | Use zero to compare cash alone |

Count each cost once. Exclude hours already covered by paid services. The managed quote includes installation,
service and the selected data charge. Use the actual installed bid and plan for each site. Annualize seasonal
work from a full rotation log including weeks with no moves. This simple comparison omits discounting and resale.

The example requires $14,890 for the system plus $500 outside the quote. The $9,390 cash premium takes
62.6 saved hours per year to cover. Saving 60 leaves the buyer $390 behind over five years, even though
the seller shows positive contribution. A buyer who cannot fund the $9,070 upfront still has a cash problem.
Record the actual cash limit and ask which line would have to change. Keep customer details outside git.
