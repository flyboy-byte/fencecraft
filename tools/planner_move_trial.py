"""Run a guided transfer between saved planner paddocks on an isolated simulated ranch.

    OP_TEST_DB=... python tools/planner_move_trial.py --seeds 1 2 3 --cows 6 --after-min 120

Use a test PostGIS server and build libopsim first. Each seed gets a fresh temporary database.
The stock dry-cow herd starts in the west. Preview two stays sharing a lane to a central trough,
save both through the planner API, then send the west paddock. Only request the eastward move
if every simulated collar runs the source fence and all animals are physically within it.

With --loop the pasture is 900 m wide to keep three stays about as wide as the original two.
Request 1 -> 2 -> 3 -> 1 on one continuous herd. Each request gets the full --after-min window,
including any time left after completion. Stop at an unfinished leg or an unready source.
This tests transfers on a compressed clock, not the scheduler or four days of grazing per stay.
guide_span_m is how far the guide can move the back line along its chosen path before
checking the final fence. A shared lane can reach far back along that path.
Step numbers name the departing paddock. The slowest time is among completed legs only.

One JSON line per seed. Times are seconds after the request, sampled at engine syncs.
Check mode_at_end for fallback and outcome for unfinished moves. Ground counts are simulated
positions, independent of engine reports. Animals in both paddocks have access to the water lane.
observed_on_target_only is the number seen on exclusive destination ground at least once.
With --separate-water each strip has its own trough and there is no shared lane.
post_completion records per-cow seconds from observed completion to first and tenth
consecutive exclusive grazing samples (null if unseen). Counts include time zero.
Neither a position nor a completed move establishes grazing, welfare or real-world performance.
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
from shapely import Polygon, contains_xy

from engine.sandbox_runner import COW_LIMIT
from opsim.cattle import GRAZE

if __package__:
    from .herd_move_trial import MINE, SYNC_S, _one_db, trial_ranch
else:
    from herd_move_trial import MINE, SYNC_S, _one_db, trial_ranch


def trial(db_url, work, *, seed, cows, before_s, after_s, loop=False, separate_water=False):
    width = 900 if loop else 600
    pasture = dict(width=width, height=500, water=[width / 2, 250], more_water=[])
    if separate_water:
        pasture.update(water=[150, 250], more_water=[[x, 250] for x in range(450, width, 300)])
    with trial_ranch(db_url, work, seed, cows, before_s, after_s * (3 if loop else 1), pasture) as (client, session):
        return transfer(client, session, seed, before_s, after_s, loop, separate_water)


def transfer(client, session, seed, before_s, after_s, loop=False, separate_water=False):
    runner = session.runner
    land, herd = runner.pasture, runner.herd

    def api(path, body=None):
        response = client.request("GET" if body is None else "POST", "/api/" + path, headers=MINE, json=body)
        if path == "move" and body is not None and response.status_code == 422:
            errors = response.json().get("errors")
            if errors and isinstance(errors, list) and all(isinstance(e, str) for e in errors):
                return {"refused": errors}
        response.raise_for_status()
        return response.json()

    def shape(cell):
        rings = [[land.to_local(lat, lon) for lon, lat in ring] for ring in cell["rings"]]
        return Polygon(rings[0], rings[1:])

    def advance():
        for _ in range(SYNC_S):
            runner.step(session.steps)
            session.steps += 1
            if runner.metrics.violations:
                raise RuntimeError(runner.metrics.violations[0])
        session.sync(60, False)

    session.sync(60, False)
    boundary = [land.to_lonlat(x, y) for x, y in [(5, 5), (land.width - 5, 5), (land.width - 5, 495), (5, 495)]]
    pid = api("paddocks", dict(name="Trial", inclusion=boundary))["id"]
    url = f"paddocks/{pid}/plan"
    args = dict(days=4, rest=8 if loop else 4, lanes=not separate_water)
    options = api(url, args)
    label = "West to east" if separate_water else "West to east with water lane"
    draft = next((d for d in options["drafts"] if d["label"] == label and not d["dry"]), None)
    if draft is None:
        raise ValueError(options["problems"])
    saved = api(url, dict(**args, approve=draft["key"]))
    ids = [step["paddock_id"] for step in saved["steps"]]
    cells = list(map(shape, draft["cells"]))
    version = api(f"paddocks/{ids[0]}/send", dict(accept_warnings=True))["version"]
    for _ in range(before_s // SYNC_S):
        advance()

    result = dict(seed=seed, cows=herd.n, layout=draft["label"], before_s=before_s, after_s=after_s)

    def run_leg(i, j, version):
        return _leg(runner, api, advance, cells[i], cells[j], version, ids[j], after_s)

    if not loop:
        leg = run_leg(0, 1, version)
        leg.pop("dest_version", None)
        leg.pop("guide_span_m", None)
        return dict(result, **leg)
    return dict(result, **_loop(len(cells), version, herd.n, run_leg))


def _loop(total, version, cows, run_leg):
    legs = []
    for i in range(total):
        j = (i + 1) % total
        leg = run_leg(i, j, version)
        legs.append(dict(step=i + 1, to_step=j + 1, **leg))
        if leg["outcome"] != "complete" or leg["final_active"] != cows:
            stopped = i + 1
            break
        version = leg["dest_version"]
    else:
        stopped = None

    completed = [leg for leg in legs if "engine_complete" in leg.get("checkpoints", {})]
    slowest = max(completed, key=lambda leg: leg["checkpoints"]["engine_complete"]["elapsed_s"], default=None)
    return dict(legs=legs, planned_steps=total,
                slowest_completed_step=slowest["step"] if slowest else None,
                fallback_steps=[leg["step"] for leg in legs if leg.get("mode_at_end") == "open"],
                stopped_step=stopped, outcome="incomplete" if stopped else "complete")


class Grazing:
    """One sample per sync starting at observed engine completion (time zero)."""

    def __init__(self, n):
        self.first = [None] * n
        self.sustained = [None] * n
        self.streak = np.zeros(n, dtype=int)
        self.samples = self.shared = self.grazing = 0
        self.days = []  # per 24 h after completion: [cow samples, on shared ground, feeding on it, feeding on new ground]

    def sample(self, elapsed, here, there, herd):
        # Same feeding condition as Herd._body. A cue can interrupt GRAZE.
        feeding = (herd.activity == GRAZE) & (herd.stop_left <= 0) & (herd.away_left <= 0)
        grazing = there & ~here & feeding
        self.samples += 1
        self.shared += int((here & there).sum())
        self.grazing += int(grazing.sum())
        day = elapsed // 86400
        while len(self.days) <= day:
            self.days.append([0, 0, 0, 0])
        self.days[day] = [a + int(b) for a, b in zip(self.days[day], (len(here), (here & there).sum(), (here & there & feeding).sum(), grazing.sum()))]
        self.streak = np.where(grazing, self.streak + 1, 0)
        for i in np.flatnonzero(grazing):
            if self.first[i] is None:
                self.first[i] = elapsed
            if self.streak[i] == 10 and self.sustained[i] is None:
                self.sustained[i] = elapsed

    def report(self):
        return dict(samples=self.samples, shared_cow_samples=self.shared,
                    grazing_cow_samples=self.grazing, days=self.days, first_s=self.first, tenth_consecutive_s=self.sustained)


def _leg(runner, api, advance, source, target, version, target_id, after_s):
    herd, sim = runner.herd, runner.sim

    def counts(here, there):
        return dict(source_only=int((here & ~there).sum()), shared=int((here & there).sum()),
                    target_only=int((there & ~here).sum()), neither=int((~there & ~here).sum()))

    start = counts(contains_xy(source, herd.x, herd.y), contains_xy(target, herd.x, herd.y))
    n = herd.n
    active = int((sim.out["fence_version"] == version).sum())
    result = dict(source_active=active, start=start)
    if active != n or start["source_only"] + start["shared"] != n:
        return dict(result, outcome="source not ready")
    move = api("move", dict(paddock_id=target_id, mode="guide", accept_warnings=True))
    if "refused" in move:
        return dict(result, outcome="refused", reason=move["refused"])
    if "open" not in move:
        raise ValueError(move)
    result["guide_span_m"] = move["dest_m"] - move["start_m"]
    opened = move["open"]  # the engine reuses its open field for subsequent guide steps
    checkpoints = {}
    grazing = Grazing(n)
    visited = contains_xy(target, herd.x, herd.y) & ~contains_xy(source, herd.x, herd.y)
    cues, pulses = int(sim.out["audio_cues"].sum()), runner.metrics.pulses
    for elapsed in range(SYNC_S, after_s + 1, SYNC_S):
        advance()
        move = api("move")
        here, there = contains_xy(source, herd.x, herd.y), contains_xy(target, herd.x, herd.y)
        visited |= there & ~here
        dest = move["dest"]
        running = int((sim.out["fence_version"] == dest).sum()) if dest is not None else 0
        for name, reached in (("all_open", (sim.out["fence_version"] == opened).all()),
                              ("final_sent", dest is not None), ("all_final", running == n),
                              ("engine_complete", move["state"] == "complete")):
            if reached and name not in checkpoints:
                checkpoints[name] = dict(elapsed_s=elapsed, final_active=running, **counts(here, there))
        if "engine_complete" in checkpoints:
            grazing.sample(elapsed - checkpoints["engine_complete"]["elapsed_s"], here, there, herd)
    return dict(result, post_completion=grazing.report(),
                outcome=move["state"], dest_version=dest, mode_at_end=move["mode"], reason=move["reason"],
                checkpoints=checkpoints, observed_on_target_only=int(visited.sum()), sample_s=SYNC_S,
                end=counts(here, there), final_active=running, steps=move.get("steps"),
                audio=int(sim.out["audio_cues"].sum()) - cues, pulses=int(runner.metrics.pulses - pulses))


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--separate-water", action="store_true", help="one trough per strip without a shared lane")
    cli.add_argument("--loop", action="store_true", help="run three stays and return to the first")
    cli.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    cli.add_argument("--cows", type=int, default=6)
    cli.add_argument("--before-min", type=int, default=30, help="minutes on the first paddock")
    cli.add_argument("--after-min", type=int, default=120, help="simulation minutes per transfer")
    args = cli.parse_args(argv)
    admin = os.environ.get("OP_TEST_DB")
    if not admin:
        cli.error("set OP_TEST_DB to a disposable test server with permission to create databases")
    if not 1 <= args.cows <= COW_LIMIT or min(args.before_min, args.after_min) < 1:
        cli.error(f"use 1 to {COW_LIMIT} cows and positive durations")
    if any(not 0 <= seed < 2**32 for seed in args.seeds):
        cli.error("seeds must be unsigned 32-bit integers")
    for seed in args.seeds:
        job = dict(work=None, loop=args.loop, separate_water=args.separate_water, seed=seed, cows=args.cows,
                   before_s=60 * args.before_min, after_s=60 * args.after_min)
        print(json.dumps(_one_db(admin, job, trial)), flush=True)


if __name__ == "__main__":
    main()
