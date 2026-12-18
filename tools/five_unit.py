"""Five-unit pilot and repeat-batch cost model. Run python -m tools.five_unit."""
import argparse
import json
import math
from dataclasses import replace
from pathlib import Path

from hardware.collar.bom import ASSEMBLY_MIN, LABOUR_USD_H, YIELD, totals
from tools.ranch_quote import SITES, Terms, quote


def template():
    return {
        "paid_boards": 228.38, "paid_loose": 31.09,
        "other_landed_consumed": None, "inventory_left_at_cost": None,
        "batch_setup_hours": None, "shop_per_hour": LABOUR_USD_H, "one_time_tooling": None,
        "units": [{"slot": n, "outcome": "pending", "assembly_min": None, "test_min": None,
                   "rework_min": None, "notes": ""} for n in range(1, 6)],
        "repeat": {"quantity": 100, "yield": YIELD["volume"], "body_parts": totals()["volume"]["parts"],
                   "pulse_landed_batch": None, "t2_each": None, "contacts_and_integration_each": None,
                   "other_each": None, "setup_usd": None, "minutes_each": None, "target": 100,
                   "sale_price": Terms().collar_price, "head": 30, "site": "lte", "cash_limit": None},
    }


def amount(value, name):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite nonnegative number")
    return value


def evaluate(data):
    units, r = data["units"], data["repeat"]
    defaults = template()
    for supplied, expected in [(data, defaults), (r, defaults["repeat"])]:
        if set(supplied) != set(expected):
            raise ValueError("check field names against --template")
        for k, v in expected.items():
            if v is not None and supplied[k] is None:
                raise ValueError(f"{k} is required")
    if len(units) != 5 or [u["slot"] for u in units] != list(range(1, 6)):
        raise ValueError("retain all five slots in order")
    if any(u["outcome"] not in ("pending", "pass", "scrap", "retained") for u in units):
        raise ValueError("use pending, pass, scrap or retained")
    fields = ("assembly_min", "test_min", "rework_min")
    for u in units:
        for field in fields:
            if u[field] is not None:
                amount(u[field], field)
    for obj, skip in [(data, ("units", "repeat")), (r, ("site",))]:
        for name, value in obj.items():
            if name not in skip and value is not None:
                amount(value, name)
    for field in ("quantity", "head"):
        if type(r[field]) is not int or r[field] < 1:
            raise ValueError(f"{field} must be a positive integer")
    if r["site"] not in SITES or not 0 < r["yield"] <= 1:
        raise ValueError("choose direct, bridge or lte and a yield in (0, 1]")
    paid = data["paid_boards"] + data["paid_loose"]
    if (data["inventory_left_at_cost"] or 0) > paid:
        raise ValueError("inventory credit applies only to the original purchases")
    good = sum(u["outcome"] == "pass" for u in units)
    labour = data["shop_per_hour"]
    missing = [k for k in defaults if data[k] is None]
    missing += [f"slot {u['slot']}" for u in units if u["outcome"] == "pending" or any(u[k] is None for k in fields)]
    result = {"paid_orders": paid, "per_ordered_board": paid / 5, "passed": good,
              "pilot_missing": missing, "pilot_per_pass": None,
              "paid_allocation_by_accepted_count": {str(n): paid / n for n in range(1, 6)}}
    if not missing:
        hours = data["batch_setup_hours"] + sum(u[k] for u in units for k in fields) / 60
        batch = paid - data["inventory_left_at_cost"] + data["other_landed_consumed"] + hours * labour
        clean = sum(u["outcome"] == "pass" and u["rework_min"] == 0 for u in units)
        result.update(passed_without_rework=clean, pilot_batch=batch, pilot_hours=hours, pilot_including_tooling=batch + data["one_time_tooling"],
                      pilot_per_pass=batch / good if good else None)
    q, y = r["quantity"], r["yield"]
    terms = replace(Terms(), collar_price=r["sale_price"])
    head = r["head"]
    spares = math.ceil(head * terms.spare_rate)
    # Solve the managed model's collar-only contribution equation for finished cost.
    ceiling = (head * (terms.collar_price * (1 - terms.payment_fee) - terms.warranty_rate * terms.claim_handling)
               - (head + spares) * terms.packing) / (head + spares + head * terms.warranty_rate)
    reference_labour = (ASSEMBLY_MIN["volume"] if r["minutes_each"] is None else r["minutes_each"]) * labour / 60
    result.update(hardware_break_even_cost=ceiling, included_spares=spares,
                  reference_unpriced_room_per_attempt=r["target"] * y - r["body_parts"] - reference_labour,
                  reference_labour_each=reference_labour,
                  headroom_each_10_min_saved=labour / 6 / y,
                  repeat_missing=[k for k in defaults["repeat"] if k != "cash_limit" and r[k] is None])
    if result["repeat_missing"]:
        return result
    fixed = r["setup_usd"] + r["pulse_landed_batch"]
    parts = r["body_parts"] + r["t2_each"] + r["contacts_and_integration_each"] + r["other_each"]
    before_labour = fixed + q * parts
    batch = before_labour + q * r["minutes_each"] * labour / 60
    cost = batch / (q * y)
    ranch = quote(head, SITES[r["site"]], replace(terms, collar_cost=cost))
    result.update(required_stock=head + spares, expected_stock_balance=q * y - head - spares,
                  hardware_contribution=head * r["sale_price"] * (1 - terms.payment_fee)
                  - (head + spares) * (cost + terms.packing) - ranch["warranty_reserve"],
                  batch_before_unit_labour=before_labour, batch_with_labour=batch, expected_passes=q * y,
                  repeat_per_pass=cost, target_room=r["target"] - cost,
                  cash_room_before_receipts=None if r["cash_limit"] is None else r["cash_limit"] - batch,
                  cost_at_yields={str(rate): batch / q / rate for rate in (.8, .9, .95, 1)},
                  collar_price_floor=ranch["collar_price_floor"], ranch_upfront_contribution=ranch["upfront_contribution"],
                  ranch_monthly_contribution=ranch["monthly_contribution"], customer_five_year_total=ranch["customer_total"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path)
    parser.add_argument("--template", action="store_true")
    args = parser.parse_args()
    try:
        data = json.loads(args.file.read_text()) if args.file else template()
        result = data if args.template else evaluate(data)
    except (OSError, TypeError, KeyError, ValueError) as e:
        parser.error(str(e))
    def display(value):
        if isinstance(value, dict):
            return {k: display(v) for k, v in value.items()}
        return round(value, 2) if isinstance(value, float) else value

    print(json.dumps(result if args.template else display(result), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
