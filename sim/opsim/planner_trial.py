"""Compare exported grazing layouts offline with repeated, paired simulator runs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from shapely import contains_xy

from .backend import SimBackend
from .run import Runner, parse_args
from .scenario import FencePlan
from .world import Pasture


def layouts(data):
    drafts = [d for d in data["drafts"] if not d["dry"]]
    if not drafts:
        raise ValueError("No water-ready layouts")
    first = drafts[0]
    # All candidates get the same rectangular physical enclosure and water.
    # Reject irregular pastures instead of filling holes or grazing over the boundary.
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    def outline(d):
        return unary_union([Polygon(c["rings"][0], c["rings"][1:]) for c in d["cells"]])

    area = outline(first)
    if not area.equals(area.envelope):
        raise ValueError("Trials currently require an axis-aligned rectangular pasture without holes")
    west, south, east, north = area.bounds
    p = Pasture(origin_lat=south, origin_lon=west)
    width, height = p.to_local(north, east)
    water = [p.to_local(lat, lon) for lon, lat in first["water"]]
    if not water:
        raise ValueError("Missing water")
    for d in drafts:
        if (any(d[k] != first[k] for k in ("water", "zone", "source", "days"))
                or len(d["cells"]) != len(first["cells"])
                or area.symmetric_difference(outline(d)).area > area.area * 1e-8):
            raise ValueError("Use layouts from one preview of the same pasture")
    return drafts, dict(origin_lat=south, origin_lon=west, width=width, height=height,
                        shade=[], water=water[0], more_water=water[1:])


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
        args.pasture_kw = pasture
        run = Runner(args, backend_factory=SimBackend, owner_factory=Layout)
        stays = []
        try:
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
    rows = [trial(d, pasture, seed, args.cows, seconds, start_only=index)
            for seed in range(1, args.seeds + 1) for d in drafts for index in starts]
    print(json.dumps(dict(model="direct fence changes, no guided moves", cows=args.cows,
                          mode="independent starts" if args.each_start else "one pass",
                          planned_days=drafts[0]["days"], seconds_per_stay=seconds,
                          all_complete=all(r["complete"] for r in rows), runs=rows), indent=2))


if __name__ == "__main__":
    main()
