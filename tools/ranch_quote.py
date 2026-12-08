"""What a first ranch would get, what it costs us, and five years against the competitors' published prices.

    python tools/ranch_quote.py                 # 25 and 100 head
    python tools/ranch_quote.py --head 60 --price 199 --base-price 450

Our costs come from hardware/collar/bom.py (finished collar at ~100 units) and firmware/gateway/README.md (an
off-the-shelf LTE LoRa gateway as the base). Competitor numbers are the published or reported ones collected in
ChatGPT's PR #79 (docs/audits/chatgpt-commercial-service-and-pricing-2026-12-07.md on that branch), dated there. None of
our prices is an offer: they are knobs (owner decides prices, #8).
"""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("bom", ROOT / "hardware/collar/bom.py")
bom = importlib.util.module_from_spec(spec)
import sys  # noqa: E402
sys.modules["bom"] = bom  # dataclasses look their module up
spec.loader.exec_module(bom)

GATEWAY_USD = 239.0       # RAK7268CV2 US915 LTE, Rokland, searched 2026-12-07 (indoor: + outdoor box/antenna below)
GATEWAY_EXTRAS = 120.0    # est: outdoor enclosure, 915 MHz fibreglass antenna, mast mount, 12 V solar or mains
SIM_USD_MONTH = 3.0       # est: one LTE data SIM for the gateway (not per collar)
SPARES = 0.05             # est: spare collars shipped with the kit
WARRANTY = 0.08           # est: share of collar cost set aside for replacements over the warranty


def competitors(n: int, years: int = 5) -> dict:
    """PR #79 formulas, its sources and caveats apply."""
    m = 12 * years
    return {
        "Nofence N3 (intro price)": n * (170 + 55 * years),
        "Gallagher eShepherd (reported)": n * (250 + 2 * m),
        "Gallagher base variant (NDSU, Feb 2026)": n * ((299 if n < 100 else 249) + 18 * years) + 5500,
        "Halter ($6/mo + $1,500 deployment)": n * 6 * m + 1500,
        "Vence ($40/yr, 2 batteries/yr, base)": n * years * (40 + 20) + 10000,
    }


def ours(n: int, price: float, base_price: float, service_month: float, years: int = 5) -> dict:
    t = bom.totals()["volume"]
    collar_cost = t["finished"]
    cost = n * collar_cost * (1 + SPARES + WARRANTY) + GATEWAY_USD + GATEWAY_EXTRAS + SIM_USD_MONTH * 12 * years
    revenue_once = n * price + base_price
    rancher_5y = revenue_once + SIM_USD_MONTH * 12 * years + service_month * 12 * years
    return {"collar_cost": collar_cost, "our_cost": cost, "hardware_revenue": revenue_once,
            "hardware_margin": revenue_once - (cost - SIM_USD_MONTH * 12 * years),
            "rancher_5y_self_hosted": revenue_once + SIM_USD_MONTH * 12 * years, "rancher_5y_managed": rancher_5y}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--head", type=int, nargs="*", default=[25, 100])
    ap.add_argument("--price", type=float, default=199.0, help="collar price (PR #79 working target $179-199)")
    ap.add_argument("--base-price", type=float, default=450.0, help="base price (PR #79 working target $300-600)")
    ap.add_argument("--service", type=float, default=30.0, help="managed service $/ranch/month (optional, #8)")
    a = ap.parse_args()
    print("What the ranch gets: N collars (+5 % spares), one outdoor LTE LoRa gateway on a mast, the ranch app"
          " (self-hosted free, or our hosted service), setup on site, the walk-the-fence phone check.\n")
    for n in a.head:
        o = ours(n, a.price, a.base_price, a.service)
        print(f"== {n} head, collar ${a.price:.0f}, base ${a.base_price:.0f} ==")
        print(f"  our finished collar ${o['collar_cost']:.0f}; our cost for the kit ${o['our_cost']:,.0f};"
              f" hardware margin ${o['hardware_margin']:,.0f}"
              f" ({o['hardware_margin'] / o['hardware_revenue']:.0%})")
        rows = {"Fencecraft, self-hosted": o["rancher_5y_self_hosted"],
                f"Fencecraft, managed ${a.service:.0f}/mo": o["rancher_5y_managed"], **competitors(n)}
        for name, usd in sorted(rows.items(), key=lambda kv: kv[1]):
            print(f"  {name:44} ${usd:>9,.0f}  (${usd / n / 5:,.0f}/head/yr)")
        print()
    print("Not counted: our labour to install and support, certification (FCC on a finished collar), shipping, the pulse"
          " stage (requirements only), and that competitors' collars are proven and ours are not.")


if __name__ == "__main__":
    main()
