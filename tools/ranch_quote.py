"""Model a managed Fencecraft sale in USD. Defaults are planning inputs, not quotes.

    python tools/ranch_quote.py --head 30 100 --site bridge
    python tools/ranch_quote.py --head 50 --site lte --support-min 60 --format json
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Site:
    equipment: float
    install_hours: float
    travel: float
    consumables: float
    installed_price: float
    data_month: float = 0


# Examples for powered sites and accessible mounts. Add trenching, power or tower work to the actual quote.
SITES = {
    "direct": Site(300, 8, 120, 40, 1250),
    "bridge": Site(575, 12, 160, 60, 2000),
    "lte": Site(575, 8, 120, 40, 1600, 18),
}


@dataclass(frozen=True)
class Terms:
    collar_cost: float = 150            # the owner's rough guess, 2026-12-15
    collar_price: float = 249
    spare_rate: float = 0.05
    warranty_rate: float = 0.08         # expected equivalent full replacements per sold collar
    claim_handling: float = 25         # freight and bench handling per expected replacement
    packing: float = 5                 # per shipped collar, including included spares
    labour_hour: float = 60
    service_base: float = 49
    service_head: float = 1
    hosting_month: float = 12
    support_min: float = 30
    visits_year: float = 0.25
    visit_cost: float = 400
    payment_fee: float = 0.025
    fixed_annual: float = 12_000
    launch_cost: float = 0              # enter actual launch costs when scoped


def quote(head: int, site: Site, terms: Terms, years: int = 5) -> dict:
    spares = math.ceil(head * terms.spare_rate)
    warranty = head * terms.warranty_rate * (terms.collar_cost + terms.claim_handling)
    collar_direct = (head + spares) * (terms.collar_cost + terms.packing) + warranty
    install_direct = site.equipment + site.install_hours * terms.labour_hour + site.travel + site.consumables
    upfront = head * terms.collar_price + site.installed_price
    upfront_cost = collar_direct + install_direct + upfront * terms.payment_fee
    upfront_contribution = upfront - upfront_cost

    service = terms.service_base + head * terms.service_head
    support = terms.support_min / 60 * terms.labour_hour + terms.visits_year * terms.visit_cost / 12
    monthly = service + site.data_month
    monthly_direct = support + terms.hosting_month + site.data_month
    monthly_cost = monthly_direct + monthly * terms.payment_fee
    monthly_contribution = monthly - monthly_cost
    first_year_contribution = upfront_contribution + 12 * monthly_contribution
    fixed = terms.fixed_annual + terms.launch_cost
    fee_factor = 1 - terms.payment_fee
    return {
        "head": head,
        "spares": spares,
        "warranty_reserve": warranty,
        "installed_cost": install_direct,
        "customer_upfront": upfront,
        "upfront_cost": upfront_cost,
        "upfront_contribution": upfront_contribution,
        "customer_monthly": monthly,
        "monthly_cost": monthly_cost,
        "monthly_contribution": monthly_contribution,
        "customer_total": upfront + 12 * years * monthly,
        "first_year_contribution": first_year_contribution,
        "first_year_ranches_to_cover_fixed": (
            math.ceil(fixed / first_year_contribution) if first_year_contribution > 0 else None
        ),
        "renewal_ranches_to_cover_annual_fixed": (
            math.ceil(terms.fixed_annual / (12 * monthly_contribution)) if monthly_contribution > 0 else None
        ),
        "collar_price_floor": collar_direct / head / fee_factor,
        "service_price_floor": monthly_direct / fee_factor,
    }


def competitors(head: int, years: int = 5) -> dict[str, float]:
    """Published or reported prices collected in ChatGPT's PR #79 (2026-12-07), hardware and fees only. Not quotes."""
    months = 12 * years
    return {
        "Nofence N3 (intro price)": head * (170 + 55 * years),
        "Gallagher eShepherd (reported)": head * (250 + 2 * months),
        "Gallagher base variant (NDSU, Feb 2026)": head * ((299 if head < 100 else 249) + 18 * years) + 5500,
        "Halter ($6/mo + $1,500 deployment)": head * 6 * months + 1500,
        "Vence ($40/yr, 2 batteries/yr, base)": head * years * (40 + 20) + 10000,
    }


@dataclass(frozen=True)
class RanchWork:
    alternative_cash: float    # total avoidable non-labor spend over the same horizon
    alternative_hours: float   # ranch work per year
    owner_cash: float          # extra out-of-pocket costs beyond the managed quote, whole horizon
    owner_hours: float         # ranch work still needed per year with Fencecraft
    hour_value: float          # rancher's time, independent of installer wages


def compare_work(q: dict, years: int, work: RanchWork) -> dict:
    """Positive savings favor Fencecraft. Value time separately from cash."""
    if years <= 0 or any(not math.isfinite(v) or v < 0 for v in vars(work).values()):
        raise ValueError("use positive years and finite nonnegative ranch inputs")
    cash = work.alternative_cash - q["customer_total"] - work.owner_cash
    hours = work.alternative_hours - work.owner_hours
    needed = (0.0 if cash >= 0 else
              -cash / years / work.hour_value if work.hour_value else None)
    return {
        "cash_savings": cash,
        "net_hours_saved_year": hours,
        "savings_including_time": cash + years * hours * work.hour_value,
        "hours_needed_year": needed,
        "possible_on_time_alone": needed is not None and needed <= work.alternative_hours,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--head", type=int, nargs="+", default=[30, 100])
    ap.add_argument("--site", choices=SITES, default="direct")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    ap.add_argument("--years", type=int, default=5)
    ap.add_argument("--price", dest="collar_price", type=float, help="collar selling price in USD")
    ap.add_argument("--service", dest="service_base", type=float, help="monthly service base fee in USD")
    ap.add_argument("--base-price", dest="installed_price", type=float, help="quoted site equipment and commissioning in USD")
    defaults = Terms()
    for key, value in vars(defaults).items():
        if key in ("collar_price", "service_base"):
            ap.set_defaults(**{key: value})
        else:
            ap.add_argument("--" + key.replace("_", "-"), type=float, default=value)
    for key in ("equipment", "install_hours", "travel", "consumables", "data_month"):
        ap.add_argument("--" + key.replace("_", "-"), type=float)
    ap.add_argument("--ranch-work", type=float, nargs=5,
                    metavar=("ALT_USD", "ALT_H_YR", "EXTRA_USD", "FC_H_YR", "USD_H"),
                    help="one herd size only. Alternative cash and extra owner cash cover the full term. "
                         "Hours are annual totals for the ranch. Supply the value of one hour.")
    args = ap.parse_args()
    work = RanchWork(*args.ranch_work) if args.ranch_work else None
    if work and (len(args.head) != 1 or any(not math.isfinite(v) or v < 0 for v in vars(work).values())):
        ap.error("--ranch-work requires a single --head count and finite nonnegative amounts")

    terms = Terms(**{k: getattr(args, k) for k in vars(defaults)})
    profile = SITES[args.site]
    site = Site(**{
        key: value if getattr(args, key) is None else getattr(args, key)
        for key, value in vars(profile).items()
    })
    amounts = [*vars(terms).values(), *vars(site).values()]
    if min(args.head) <= 0 or args.years <= 0 or any(not math.isfinite(v) or v < 0 for v in amounts):
        ap.error("head and years must be positive, and commercial inputs must be finite and nonnegative")
    if terms.payment_fee >= 1:
        ap.error("--payment-fee must be a fraction below 1")

    quotes = [quote(head, site, terms, args.years) for head in args.head]
    if work:
        quotes[0]["ranch_work"] = {"inputs": vars(work), **compare_work(quotes[0], args.years, work)}
    if args.format == "json":
        print(json.dumps({"site": vars(site), "terms": vars(terms), "years": args.years, "quotes": quotes}, indent=2))
        return
    print(f"{args.site} · ${terms.collar_cost:.2f} finished collar planning cost")
    for q in quotes:
        print(f"{q['head']} head + {q['spares']} spares · ${q['customer_upfront']:,.0f} upfront + "
              f"${q['customer_monthly']:,.2f}/mo · ${q['customer_total']:,.0f} over {args.years} yr")
        print(f"  Contribution: ${q['upfront_contribution']:,.0f} upfront and "
              f"${q['monthly_contribution']:,.2f}/mo before fixed costs. "
              f"Floors: ${q['collar_price_floor']:,.2f}/collar and ${q['service_price_floor']:,.2f}/mo incl. data.")
        if work:
            comparison = q["ranch_work"]
            needed = comparison["hours_needed_year"]
            threshold = "unreachable at $0/h" if needed is None else f"{needed:,.1f} h/year"
            print(f"  Ranch savings over {args.years} yr: ${comparison['cash_savings']:,.2f} cash, "
                  f"${comparison['savings_including_time']:,.2f} including time. "
                  f"Net hours saved: {comparison['net_hours_saved_year']:,.1f}/year. "
                  f"Time needed to cover cash premium: {threshold}.")
            if not comparison["possible_on_time_alone"]:
                print("  Even eliminating all current work cannot cover the cash premium.")
        sales = q["first_year_ranches_to_cover_fixed"]
        renewals = q["renewal_ranches_to_cover_annual_fixed"]
        print(f"  Ranches to cover fixed costs: {sales if sales is not None else '—'} "
              f"first full-year sales or {renewals if renewals is not None else '—'} renewals.")
        print(f"  Competitors over {args.years} yr, published prices, support and installation not matched:")
        for name, usd in sorted(competitors(q["head"], args.years).items(), key=lambda kv: kv[1]):
            print(f"    {name:42} ${usd:>9,.0f}")
    print("Planning figures. Enter actual site bids, labour, support and launch expenses before quoting.")


if __name__ == "__main__":
    main()
