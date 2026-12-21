"""Compare complete backhaul options with a private JSON worksheet, USD.

    python -m tools.site_cost --template > runs/sites.json
    python -m tools.site_cost runs/sites.json
"""
import argparse
import json
import math
from pathlib import Path


def template():
    return {
        "months": 60, "head": None, "visit_cost": 400,
        "options": {name: {
            "stations": None, "installed_each": None, "billed_mb_month": None,
            "plan_month": None, "included_mb": None, "per_extra_mb": None,
            "other_month": None, "visits_total": None, "site_verified": False,
        } for name in ("pi_router", "s3_cat1", "lte_m_candidate")},
    }


def number(value, key, integer=False):
    if integer:
        if type(value) is not int or value < 1:
            raise ValueError(f"{key} must be a positive integer")
    elif type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{key} must be finite and nonnegative")
    return value


def compare(data):
    if set(data) != set(template()) or not isinstance(data["options"], dict) or not data["options"]:
        raise ValueError("use the template with at least one named option")
    months = number(data["months"], "months", True)
    head = number(data["head"], "head", True)
    trip = number(data["visit_cost"], "visit_cost")
    fields = template()["options"]["pi_router"]
    rows = {}
    for name, site in data["options"].items():
        if not name.strip() or not isinstance(site, dict) or set(site) != set(fields):
            raise ValueError(f"check option {name!r} against the template")
        if type(site["site_verified"]) is not bool:
            raise ValueError("site_verified must be true or false")
        for k, v in site.items():
            if k != "site_verified" and v is not None:
                number(v, k, k == "stations")
        missing = [k for k, v in site.items() if v is None]
        if missing:
            rows[name] = {"missing": missing}
            continue
        count = site["stations"]
        extra = max(0, site["billed_mb_month"] - site["included_mb"])
        plan = site["plan_month"] + extra * site["per_extra_mb"]
        monthly = count * (plan + site["other_month"])
        install = count * site["installed_each"]
        total = install + months * monthly + trip * site["visits_total"]
        rows[name] = {
            "verified": site["site_verified"], "install": install,
            "data_month_all": count * plan, "recurring_month_all": monthly,
            "total": total, "per_head_month": total / head / months,
            "with_one_extra_visit": total + trip,
        }
    verified = [row["total"] for row in rows.values() if row.get("verified")]
    if verified:
        for row in rows.values():
            if row.get("verified"):
                row["above_lowest_verified"] = row["total"] - min(verified)
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--template", action="store_true")
    source.add_argument("file", nargs="?", type=Path)
    args = ap.parse_args()
    try:
        result = template() if args.template else compare(json.loads(args.file.read_text()))
        for row in ([] if args.template else result.values()):
            for key, value in row.items():
                if type(value) is float:
                    row[key] = round(value, 4 if key == "per_head_month" else 2)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, TypeError, ValueError, OverflowError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
