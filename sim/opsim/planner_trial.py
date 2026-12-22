"""Compare exported grazing layouts offline with repeated, paired simulator runs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from shapely import Point, Polygon, contains_xy, prepare
from shapely.ops import polylabel, unary_union

from .backend import SimBackend
from .run import Runner, parse_args
from .scenario import FencePlan
from .world import Pasture


def layouts(data):
    drafts = [d for d in data["drafts"] if not d["dry"]]
    if not drafts:
        raise ValueError("No water-ready layouts")
    first = drafts[0]
    rings = data.get("outline")
    if "outline" not in data:  # Earlier exports only supported plain rectangles.
        old = unary_union([Polygon(c["rings"][0], c["rings"][1:]) for c in first["cells"]])
        if not old.equals(old.envelope):
            raise ValueError("Download a new preview with the original pasture outline")
        rings = [list(old.exterior.coords)]
    if not rings:
        raise ValueError("Missing pasture outline")
    west, south, east, north = Polygon(rings[0]).bounds
    p = Pasture(origin_lat=south, origin_lon=west)

    def local_polygon(coords):
        lines = [[p.to_local(lat, lon) for lon, lat in ring] for ring in coords]
        poly = Polygon(lines[0], lines[1:])
        if not poly.is_valid or poly.is_empty:
            raise ValueError("Invalid pasture or paddock geometry")
        return poly

    area = local_polygon(rings)
    width, height = p.to_local(north, east)
    water = [p.to_local(lat, lon) for lon, lat in first["water"]]
    if not water or any(not area.covers(Point(pt)) for pt in water):
        raise ValueError("Missing water or water outside the usable pasture")
    # Cuts are rounded to seven decimals. Allow centimetre-scale edge differences only.
    inside, outside = area.buffer(-0.02), area.buffer(0.02)
    for d in drafts:
        coverage = unary_union([local_polygon(c["rings"]) for c in d["cells"]])
        if (any(d[k] != first[k] for k in ("water", "zone", "source", "days"))
                or len(d["cells"]) != len(first["cells"])
                or not outside.covers(coverage) or not coverage.covers(inside)):
            raise ValueError("Use layouts from one preview of the same pasture")
    pasture = dict(origin_lat=south, origin_lon=west, width=width, height=height,
                   shade=[], water=water[0], more_water=water[1:])
    if not area.equals(area.envelope):
        # Keep the simulator's rectangular clipping boundary beyond every segment.
        walls = []
        for ring in [area.exterior, *area.interiors]:
            points = list(ring.coords)
            walls.extend((*a, *b, 0) for a, b in zip(points, points[1:]) if a != b)
        pasture.update(outline=area, fences=walls, margin=10)
    return drafts, pasture


def start_box(area):
    """Inscribed square around a pole of inaccessibility, independent of layout and seed."""
    centre = polylabel(area, tolerance=0.5)
    half = min(100, centre.distance(area.boundary) / 2**0.5)
    if half <= 10:
        raise ValueError("No room for a herd starting box inside this pasture")
    return [centre.x - half, centre.y - half, centre.x + half, centre.y + half]


def check_herd(run):
    for group in (run.herd, run.herd.calves):
        if not run.pasture.on_land(group.x, group.y).all():
            raise ValueError("An animal is outside the pasture or inside a keep-out. Trial stopped.")


def endpoints(initial, final):
    """Compare the same animals against the target, regardless of delivery."""
    return dict(outside_before_send=int((~initial).sum()), outside_at_end=int((~final).sum()),
                started_out_ended_in=int((~initial & final).sum()),
                started_in_ended_out=int((initial & ~final).sum()))


def trial(draft, pasture, seed, cows, seconds, *, start_only=None):
    """Recreate the same unconditioned herd for each run. start_only is a zero-based cell index."""
    cells = draft["cells"]
    order = range(len(cells)) if start_only is None else [start_only]

    class Layout(FencePlan):
        def rings(self):
            return [[self.p.to_local(lat, lon) for lon, lat in ring]
                    for ring in cells[order[self.k]]["rings"]]

        def tick(self, *args):
            pass  # The trial clock submits exactly one fence per stay.

    with TemporaryDirectory() as out:
        args = parse_args(["--out", out, "--plan", "static", "--seed", str(seed),
                           "--cows", str(cows), "--zone-w", str(draft["zone"])])
        args.pasture_kw = pasture.copy()
        area = args.pasture_kw.pop("outline", None)
        if area is not None:
            args.start_box = start_box(area)
        run = Runner(args, backend_factory=SimBackend, owner_factory=Layout)
        stays = []
        try:
            if area is not None:
                prepare(area)
                run.pasture.land_mask = lambda x, y: contains_xy(area, x, y)
                check_herd(run)
            for i, cell in enumerate(order):
                if i:
                    run.owner.k = i
                    run.owner.initial(run.now(), run.backend.submit)
                version = run.backend.version
                target = run.book.by_version[version].poly
                initial = contains_xy(target, run.herd.x, run.herd.y)
                first_all = first_inside = None
                missing = outside = 0
                for t in range(1, seconds + 1):
                    run.step(i * seconds + t - 1)
                    if area is not None:
                        check_herd(run)
                    versions = run.sim.out["fence_version"]
                    active = versions == version
                    missing += int((~active).sum())
                    if active.all() and first_all is None:
                        first_all = t
                    inside = contains_xy(target, run.herd.x, run.herd.y)
                    if first_all is not None and first_inside is None and active.all() and inside.all():
                        first_inside = t
                    outside += int((active & ~inside).sum())
                    if run.metrics.violations:
                        break
                stays.append(dict(stay=cell + 1, elapsed_s=t, **endpoints(initial, inside),
                                  all_active_s=first_all, first_all_inside_s=first_inside,
                                  wrong_version_cow_s=missing, outside_active_cow_s=outside,
                                  active_at_end=int(active.sum()), outside_active_at_end=int((active & ~inside).sum())))
                if run.metrics.violations or not active.all():
                    break
            return dict(key=draft["key"], label=draft["label"], seed=seed, stays=stays,
                        complete=bool(not run.metrics.violations and active.all() and len(stays) == len(order)),
                        violations=len(run.metrics.violations), audio=int(run.sim.out["audio_cues"].sum()),
                        escapes=int(run.metrics.escapes), pulses=int(run.metrics.pulses))
        finally:
            run.metrics.out.close()
            run.data.close()
            run.sim.close()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("preview", type=Path)
    cli.add_argument("--cows", type=int, default=10)
    cli.add_argument("--seeds", type=int, default=3)
    cli.add_argument("--each-start", action="store_true",
                     help="try each cell as the only stay, resetting the world each time")
    duration = cli.add_mutually_exclusive_group(required=True)
    duration.add_argument("--seconds", type=int, help="seconds per stay for diagnostics")
    duration.add_argument("--full", action="store_true", help="use planned days per stay, potentially very slow")
    args = cli.parse_args()
    if not 1 <= args.cows <= 500 or args.seeds < 1 or (args.seconds is not None and args.seconds < 1):
        cli.error("Choose 1–500 cows, positive seeds and a positive stay duration")
    try:
        drafts, pasture = layouts(json.loads(args.preview.read_text()))
    except (ValueError, KeyError, IndexError, TypeError, OSError) as e:
        cli.error(str(e))
    seconds = args.seconds or drafts[0]["days"] * 86400
    starts = range(len(drafts[0]["cells"])) if args.each_start else [None]
    try:
        rows = [trial(d, pasture, seed, args.cows, seconds, start_only=index)
                for seed in range(1, args.seeds + 1) for d in drafts for index in starts]
    except ValueError as e:
        cli.error(str(e))
    print(json.dumps(dict(model="direct fence changes, no guided moves", cows=args.cows,
                          mode="independent starts" if args.each_start else "one pass",
                          planned_days=drafts[0]["days"], seconds_per_stay=seconds,
                          all_complete=all(r["complete"] for r in rows), runs=rows), indent=2))


if __name__ == "__main__":
    main()
