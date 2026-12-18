"""Compare cash committed to a T2 lot with the value consumed by this build. All money in USD."""
import argparse
import json
from decimal import Decimal, ROUND_HALF_UP


def lot(need, minimum, pack, unit, landed_extras, setup, samples):
    """Amounts are decimal strings. One transformer per attempt, no supplier rejects assumed."""
    if any(type(n) is not int or n <= 0 for n in (need, minimum, pack)):
        raise ValueError("need, minimum and pack must be positive whole counts")
    try:
        price, extras, tooling, qualification = map(Decimal, (unit, landed_extras, setup, samples))
    except ArithmeticError as exc:
        raise ValueError("enter dollar amounts as decimal numbers") from exc
    if any(not n.is_finite() or n < 0 for n in (price, extras, tooling, qualification)):
        raise ValueError("enter finite nonnegative dollar amounts")
    units = ((max(need, minimum) + pack - 1) // pack) * pack
    delivered = price * units + extras
    each = delivered / units
    cash = delivered + tooling + qualification
    return {
        "order_units": units,
        "unused_units": units - need,
        "landed_each": each,
        "cost_consumed": each * need,
        "inventory_at_cost": each * (units - need),
        "one_time": tooling + qualification,
        "cash_required": cash,
        "per_attempt_if_no_reuse": cash / need,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("need", "minimum", "pack"):
        parser.add_argument("--" + key, type=int, required=True)
    for key in ("unit", "landed-extras", "setup", "samples"):
        parser.add_argument("--" + key, required=True)
    try:
        result = lot(**vars(parser.parse_args()))
        for key, value in result.items():
            if isinstance(value, Decimal):
                result[key] = str(value.quantize(Decimal("0.0001" if key == "landed_each" else "0.01"),
                                                 rounding=ROUND_HALF_UP))
        print(json.dumps(result, indent=2))
    except (ValueError, ArithmeticError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
