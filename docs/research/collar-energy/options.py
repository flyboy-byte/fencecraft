"""What each GNSS-saving option would buy, on #122's geometry model (2026-12-12, PROPOSED (Claude)).

Same assumptions as geometry.py (equal time per square metre, 10 m zone, 1.5 m/s scheduling pace, 5 s per wake,
25 mA receiver, P123 harvest 203 mAh/day). Each option changes one thing; none is measured. A still fraction means
the receiver is off while an accelerometer says the cow hasn't moved (it would wake on motion).
"""
from geometry import gnss_hours

HARVEST = 0.6 * 2.5 * 0.5 / 3.7 * 1000


def hours(w, l, fix_s=5, band_zones=3, still=0.0, hot_s=None):
    """Receiver hours/day. band_zones: continuous tracking within this many zone widths. hot_s: seconds per wake
    after a short sleep (ephemeris still good), in place of fix_s."""
    zone, bins = 10, 2000
    inner = lambda d: max(0, w - 2 * d) * max(0, l - 2 * d)  # noqa: E731
    step = min(w, l) / (2 * bins)
    duty_sum = 0
    for i in range(bins):
        lo = i * step
        d = lo + step / 2
        area = inner(lo) - inner(lo + step)
        sleep = min(300, max(10, (d - band_zones * zone) / 1.5))
        wake = hot_s if hot_s is not None else fix_s
        duty = 1 if d < band_zones * zone else wake / (sleep + wake)
        duty_sum += area * duty
    return 24 * (1 - still) * duty_sum / (w * l)


OPTIONS = [
    ("today (3 zones continuous, 5 s wakes)", {}),
    ("1 s wakes outside the band (hot start)", {"hot_s": 1}),
    ("still-gate, cow still 40% of the day", {"still": 0.4}),
    ("continuous band 2 zones, not 3", {"band_zones": 2}),
    ("still-gate 40% + 1 s wakes", {"still": 0.4, "hot_s": 1}),
]

if __name__ == "__main__":
    print(f"Harvest {HARVEST:.0f} mAh/day (P123, 2.5 sun-h, 50%). mAh/day of GNSS; net after harvest.")
    for ma in (41, 25, 7.5):  # 41: Seeed L76K figure (REPORTED); 25: the paper model; 7.5: MAX-M10S at the pack (INFERRED, #122)
        print(f"\nreceiver {ma} mA")
        for name, kw in OPTIONS:
            cells = []
            for w, l in ((100, 400), (200, 200), (1000, 1000)):
                mah = ma * hours(w, l, **kw)
                cells.append(f"{w}x{l}: {mah:4.0f} ({HARVEST - mah:+4.0f})")
            print(f"  {name:42s} " + "  ".join(cells))
    assert abs(hours(200, 200) - gnss_hours(200, 200, 5)) < 1e-9  # same model as geometry.py
