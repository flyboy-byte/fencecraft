"""Run a guided transfer between saved planner paddocks on an isolated simulated ranch.

    OP_TEST_DB=... python tools/planner_move_trial.py --seeds 1 2 3 --cows 6 --after-min 120

Use a test PostGIS server and build libopsim first. Each seed gets a fresh temporary database.
The stock dry-cow herd starts in the west. Preview two stays sharing a lane to a central trough,
save both through the planner API, then send the west paddock. Only request the eastward move
if every simulated collar runs the source fence and all animals are physically within it.

One JSON line per seed. Times are seconds after the request, sampled at engine syncs.
Check mode_at_end for fallback and outcome for unfinished moves. Ground counts are simulated
positions, independent of engine reports. Animals in both paddocks have access to the water lane.
observed_on_target_only is the number seen on exclusive destination ground at least once.
Neither a position nor a completed move establishes grazing, welfare or real-world performance.
"""
from __future__ import annotations

import argparse
import json
import os

from shapely import Polygon, contains_xy

from engine.sandbox_runner import COW_LIMIT
if __package__:
    from .herd_move_trial import MINE, SYNC_S, _one_db, trial_ranch
else:
    from herd_move_trial import MINE, SYNC_S, _one_db, trial_ranch


def trial(db_url, work, *, seed, cows, before_s, after_s):
    pasture = dict(width=600, height=500, water=[300, 250], more_water=[])
    with trial_ranch(db_url, work, seed, cows, before_s, after_s, pasture) as (client, session):
        return transfer(client, session, seed, before_s, after_s)


def transfer(client, session, seed, before_s, after_s):
    runner = session.runner
    land, herd, sim = runner.pasture, runner.herd, runner.sim

    def api(path, body=None):
        response = client.request("GET" if body is None else "POST", "/api/" + path, headers=MINE, json=body)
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
    boundary = [land.to_lonlat(x, y) for x, y in [(5, 5), (595, 5), (595, 495), (5, 495)]]
    pid = api("paddocks", dict(name="Trial", inclusion=boundary))["id"]
    url = f"paddocks/{pid}/plan"
    args = dict(days=4, rest=4, lanes=True)
    options = api(url, args)
    draft = next((d for d in options["drafts"] if d["label"] == "West to east with water lane" and not d["dry"]), None)
    if draft is None:
        raise ValueError(options["problems"])
    saved = api(url, dict(**args, approve=draft["key"]))
    a, b = [s["paddock_id"] for s in saved["steps"]]
    source, target = map(shape, draft["cells"])
    version = api(f"paddocks/{a}/send", dict(accept_warnings=True))["version"]
    for _ in range(before_s // SYNC_S):
        advance()

    def counts(here, there):
        return dict(source_only=int((here & ~there).sum()), shared=int((here & there).sum()),
                    target_only=int((there & ~here).sum()), neither=int((~there & ~here).sum()))

    start = counts(contains_xy(source, herd.x, herd.y), contains_xy(target, herd.x, herd.y))
    n = herd.n
    active = int((sim.out["fence_version"] == version).sum())
    result = dict(seed=seed, cows=n, layout=draft["label"], before_s=before_s, after_s=after_s,
                  source_active=active, start=start)
    if active != n or start["source_only"] + start["shared"] != n:
        return dict(result, outcome="source not ready")
    move = api("move", dict(paddock_id=b, mode="guide", accept_warnings=True))
    if "open" not in move:
        raise ValueError(move)
    opened = move["open"]  # the engine reuses its open field for subsequent guide steps
    checkpoints = {}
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
    return dict(result, outcome=move["state"], mode_at_end=move["mode"], reason=move["reason"],
                checkpoints=checkpoints, observed_on_target_only=int(visited.sum()), sample_s=SYNC_S,
                end=counts(here, there), final_active=running, steps=move.get("steps"),
                audio=int(sim.out["audio_cues"].sum()) - cues, pulses=int(runner.metrics.pulses - pulses))


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    cli.add_argument("--cows", type=int, default=6)
    cli.add_argument("--before-min", type=int, default=30, help="minutes on the first paddock")
    cli.add_argument("--after-min", type=int, default=120, help="minutes after requesting the transfer")
    args = cli.parse_args(argv)
    admin = os.environ.get("OP_TEST_DB")
    if not admin:
        cli.error("set OP_TEST_DB to a disposable test server with permission to create databases")
    if not 1 <= args.cows <= COW_LIMIT or min(args.before_min, args.after_min) < 1:
        cli.error(f"use 1 to {COW_LIMIT} cows and positive durations")
    if any(not 0 <= seed < 2**32 for seed in args.seeds):
        cli.error("seeds must be unsigned 32-bit integers")
    for seed in args.seeds:
        job = dict(work=None, seed=seed, cows=args.cows, before_s=60 * args.before_min, after_s=60 * args.after_min)
        print(json.dumps(_one_db(admin, job, trial)), flush=True)


if __name__ == "__main__":
    main()
