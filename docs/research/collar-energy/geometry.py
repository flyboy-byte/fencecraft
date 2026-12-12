"""Sensitivity to paddock geometry. Equal time per square metre is a comparison assumption."""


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
    print("rectangle(m), seconds/fix, hours/day GNSS, GNSS-only mAh/day at 25 mA")
    for width, length in ((100, 400), (200, 200), (1000, 1000)):
        for seconds in (5, 20):
            hours = gnss_hours(width, length, seconds)
            print(f"{width}x{length}, {seconds}, {hours:.2f}, {25 * hours:.0f}")
