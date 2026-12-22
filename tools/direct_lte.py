"""Compare one shared LoRa installation with base-free cellular collars. See base/docs/direct-lte.md."""
import argparse
import json
import math


def compare(head, months, site, site_month, collar_delta, line_month, *, daily=None, harvest=None,
            radio=None, idle=None, session=None, sessions=None):
    """Costs are incremental USD. Optional energy inputs are battery-side mWh."""
    if any(type(n) is not int or n <= 0 for n in (head, months)):
        raise ValueError("head and months must be positive integers")
    if not math.isfinite(collar_delta) or any(not math.isfinite(v) or v < 0 for v in (site, site_month, line_month)):
        raise ValueError("use finite costs, with only collar_delta allowed to be negative")
    shared = site + months * site_month
    direct = head * (collar_delta + months * line_month)
    result = dict(head=head, months=months, shared_usd=round(shared, 2), direct_usd=round(direct, 2),
                  direct_minus_shared_usd=round(direct - shared, 2),
                  parity_line_usd_month=round((shared / head - collar_delta) / months, 4))
    energy = daily, harvest, radio, idle, session, sessions
    if all(x is None for x in energy):
        return result
    if any(x is None or not math.isfinite(x) or x < 0 for x in energy) or radio > daily:
        raise ValueError("supply all six nonnegative energy inputs, with radio no greater than daily")
    if type(sessions) is not int or sessions < 1:
        raise ValueError("sessions must be a positive integer")
    fixed = daily - radio + idle
    result.update(lora_margin_mwh_day=round(harvest - daily, 3),
                  direct_margin_mwh_day=round(harvest - fixed - sessions * session, 3),
                  max_session_mwh=round((harvest - fixed) / sessions, 4))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--head", nargs="+", type=int, required=True)
    parser.add_argument("--months", type=int, required=True)
    for name, help_text in [
        ("site", "avoidable installed cost for all LoRa sites, USD"),
        ("site-month", "monthly shared site costs including service, USD"),
        ("collar-delta", "LTE minus LoRa hardware and activation per collar, USD"),
        ("line-month", "monthly service and operating cost per LTE collar, USD"),
    ]:
        parser.add_argument("--" + name, type=float, required=True, help=help_text)
    group = parser.add_argument_group("optional energy comparison, per collar at the battery")
    for name, help_text in [
        ("daily", "total LoRa collar use, mWh/day"),
        ("harvest", "usable solar input, mWh/day"),
        ("radio", "removable LoRa subsystem use, mWh/day"),
        ("idle", "added LTE standby use, mWh/day"),
        ("session", "mean mWh above standby per attempt, including failed attempts"),
        ("sessions", "all attempts per day, including retries"),
    ]:
        group.add_argument("--" + name, type=int if name == "sessions" else float, help=help_text)
    args = vars(parser.parse_args())
    heads = args.pop("head")
    try:
        print(json.dumps([compare(n, **args) for n in heads], indent=2, allow_nan=False))
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
