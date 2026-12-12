"""Sensitivity to paddock geometry. Equal time per square metre is a comparison assumption.

The printed solar comparison uses the chosen P123/two-cell concept with explicitly assumed pack capacity,
conversion and sunlight. GNSS-only reserve is an upper bound on complete-collar autonomy.
"""


def gnss_hours(width, length, fix_seconds, *, zone=10, bins=2000):
    """Integrate GNSS on-time over nested rectangular distance bands, in distance mode."""
    def inner_area(distance):
        return max(0, width - 2 * distance) * max(0, length - 2 * distance)

    step = min(width, length) / (2 * bins)
    weighted_duty = 0
    for i in range(bins):
        low = i * step
        distance = low + step / 2
        area = inner_area(low) - inner_area(low + step)
        sleep_seconds = min(300, max(10, (distance - 3 * zone) / 1.5))
        duty = 1 if distance < 3 * zone else fix_seconds / (sleep_seconds + fix_seconds)
        weighted_duty += area * duty
    return 24 * weighted_duty / (width * length)


if __name__ == "__main__":
    panel_w, equivalent_sun_h, conversion, pack_v = 0.6, 2.5, 0.5, 3.7
    usable_mah = 2 * 3000 * 0.8
    harvest_mah = panel_w * equivalent_sun_h * conversion / pack_v * 1000
    print("Sensitivity only: equal residence per square metre and assumed acquisition times.")
    print("P123 0.6 W, 2.5 equivalent peak-sun-hours/day, 50% net conversion, 3.7 V pack.")
    print(f"Harvest {harvest_mah:.0f} mAh/day. Two assumed 3 Ah cells give {usable_mah:.0f} usable mAh.")
    print("All other loads, aging and cold are excluded. Reserve is an upper bound from a full pack.")
    print("rectangle(m), seconds/fix, GNSS h/day, GNSS mAh/day, net mAh/day, reserve to empty")
    for width, length in ((100, 400), (200, 200), (1000, 1000)):
        for seconds in (5, 20):
            hours = gnss_hours(width, length, seconds)
            demand_mah = 25 * hours
            balance = harvest_mah - demand_mah
            reserve = f"{usable_mah / -balance:.1f} days" if balance < 0 else "no GNSS-only deficit"
            print(f"{width}x{length}, {seconds}, {hours:.2f}, {demand_mah:.0f}, {balance:+.0f}, {reserve}")
