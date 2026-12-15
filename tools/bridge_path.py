"""Screen an outdoor point-to-point path for Fresnel clearance.

    python tools/bridge_path.py --distance-mi 2
    python tools/bridge_path.py --profile terrain.csv --near-height-m 8 --far-height-m 12

Profile distances in metres start at 0 and end at the far radio. Elevations use
one datum. Include intermediate samples at terrain crests and obstructions.
"""
from __future__ import annotations

import argparse
import csv
import math

EARTH_M = 6_371_000
LIGHT_M_S = 299_792_458
METRES_PER_MILE = 1609.344


def fresnel_radius(distance_m: float, at_m: float, ghz: float) -> float:
    return math.sqrt(LIGHT_M_S / (ghz * 1e9) * at_m * (distance_m - at_m) / distance_m)


def path_clearance(
    profile: list[tuple[float, float, float]], near_m: float, far_m: float, ghz: float, k: float,
) -> tuple[float, float]:
    """Return the worst interior margin over the 60% first Fresnel zone and its distance."""
    distance = profile[-1][0]
    start = profile[0][1] + near_m
    end = profile[-1][1] + far_m
    margins = []
    for at, elevation, obstruction in profile[1:-1]:
        direct = start + (end - start) * at / distance
        bulge = at * (distance - at) / (2 * EARTH_M * k)
        margin = direct - elevation - obstruction - bulge - 0.6 * fresnel_radius(distance, at, ghz)
        margins.append((margin, at))
    return min(margins)


def read_profile(path: str) -> list[tuple[float, float, float]]:
    with open(path, newline="") as f:
        rows = [
            (float(row["distance_m"]), float(row["elevation_m"]), float(row.get("obstruction_m") or 0))
            for row in csv.DictReader(f)
        ]
    if len(rows) < 3 or rows[0][0] != 0:
        raise ValueError("profile needs a near endpoint at 0 m, a far endpoint and at least one interior sample")
    if any(not all(math.isfinite(value) for value in row) or row[2] < 0 for row in rows):
        raise ValueError("profile needs finite values and nonnegative obstruction heights")
    if any(left[0] >= right[0] for left, right in zip(rows, rows[1:])):
        raise ValueError("profile distances must increase")
    if rows[0][2] or rows[-1][2]:
        raise ValueError("endpoint obstruction heights must be zero. Radio heights are measured above endpoint ground.")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--distance-mi", type=float)
    group.add_argument("--profile")
    parser.add_argument("--ghz", type=float, default=5.8)
    parser.add_argument("--near-height-m", type=float)
    parser.add_argument("--far-height-m", type=float)
    parser.add_argument("--k", type=float, default=4 / 3, help="effective Earth radius factor")
    a = parser.parse_args()

    if any(not math.isfinite(v) or v <= 0 for v in (a.ghz, a.k)):
        parser.error("frequency and effective Earth radius factor must be finite and positive")
    if a.profile:
        heights = (a.near_height_m, a.far_height_m)
        if any(v is None or not math.isfinite(v) or v <= 0 for v in heights):
            parser.error("profile needs positive near and far antenna heights")
        try:
            profile = read_profile(a.profile)
        except (OSError, ValueError, KeyError) as exc:
            parser.error(str(exc))
        distance = profile[-1][0]
    else:
        distance = a.distance_mi * METRES_PER_MILE
        if not math.isfinite(distance) or distance <= 0:
            parser.error("distance must be finite and positive")
    radius = fresnel_radius(distance, distance / 2, a.ghz)
    fspl = 20 * math.log10(4 * math.pi * distance * a.ghz * 1e9 / LIGHT_M_S)
    print(f"{distance / 1000:.3f} km at {a.ghz:g} GHz · {fspl:.1f} dB free-space path loss")
    print(f"Midpoint first Fresnel radius {radius:.1f} m · 60% clearance {0.6 * radius:.1f} m")
    if a.profile:
        margin, at = path_clearance(profile, *heights, a.ghz, a.k)
        print(f"Worst sampled clearance margin {margin:+.2f} m at {at:.0f} m")
        if margin < 0:
            print(f"Raising both ends by {-margin:.2f} m clears the sampled profile at this target.")


if __name__ == "__main__":
    main()
