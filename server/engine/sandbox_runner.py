"""Run browser-owned cattle simulations and feed their radio traffic into the ranch engine."""

from __future__ import annotations

import argparse
import contextlib
import logging
import re
import shutil
import signal
import time
from datetime import datetime, timezone
from collections import Counter, deque
from pathlib import Path
from threading import Event

import psycopg

from base_agent.core import Agent
from base_agent.store import Store
from opsim import state
from opsim.bridge import BridgeBackend
from opsim.native import find_lib
from opsim.run import Runner, parse_args
from opsim.scenario import FencePlan
from opsim.world import Pasture

from . import alerts, fences, marks, moves, paddocks, research, rotation, strips, training
from .config import Settings
from .db import VISITOR_FENCED, Database, RanchMissing, SandboxDatabase, get_meta, set_meta, set_ranch_clock
from .ingest import ingest
from .resources import ResourceBudget
from .sandbox import DRILL_LOCK, MAX_SPEED
from .sandbox_settings import RUN_DAYS, scenario_data, scenario_end, validate_run
from opsim.cattle.herd import ACTIVITIES, WHY

LOG = logging.getLogger(__name__)
RUNNER_LOCK = 0x4F54
COW_LIMIT = 50
WATCHED_SECONDS = 30       # the app polls every 5 s and the engine notes it at most every 10 s
MIN_HOLD_SECONDS = 300     # a watched ranch keeps its slot at least this long when others are waiting
# A ranch keeps running when nobody has it open (owner, 2026-12-01: "why would it sleep when not open"), but no faster
# than this until someone is watching again, so closed ranches can't starve the live demo of CPU.
UNWATCHED_MAX_SPEED = 60
# A ranch nobody is looking at stops after this much of its own time, so history can't pile up for a year on the disk.
UNWATCHED_MAX_S = 3 * 86400
RETRY_DELAYS = (5, 30, 120)  # sandbox-scope 5.4; a failure after the last one within an hour stops the ranch
FAILURE_WINDOW = 3600
STEP_LIMIT = 120           # most simulated seconds in one turn of the loop (it turns about 4 times a second)
# A sandbox's own clock starts here, not at the real time (#91): its times show as "Day N", and fast-forward can't land
# in the future. A June morning matches the presets' summer weather; cows lie at night, so it starts at 7 am MDT.
DEFAULT_START = "2026-06-01T13:00:00+00:00"
SANDBOX_DIR = re.compile(r"sbx_[0-9a-f]{16}")


class SafetyViolation(RuntimeError):
    """The simulation broke a safety rule: stop at once, never retry."""


class LocalRadio:
    """The base agent speaks the same USB bytes as on a live ranch."""

    def __init__(self, store: Store, clock):
        self.out = bytearray()
        self.agent = Agent(store, self.out.extend, clock)
        self.agent.radio_connected()

    def pump(self, data: bytes) -> bytes:
        self.agent.radio_bytes(data)
        out = bytes(self.out)
        self.out.clear()
        return out

    def drop(self):
        self.out.clear()
        self.agent.radio_connected()


def fit_start(args, chosen_box: bool = False):
    """A visitor's ranch starts with its paddock around the main trough and the herd inside it (found 2026-12-04: on
    Big rangeland and Colorado yearlings the herd began outside the fence). `chosen_box`: the visitor set where the
    herd starts, so it stays."""
    pasture = Pasture(**args.pasture_kw)
    args.fence_y = pasture.water[1]
    x0, y0, x1, y1 = FencePlan(pasture, None, size=args.size, fence_y=args.fence_y).box()
    if not chosen_box:  # clear of the warning zone
        args.start_box = [x0 + 20, y0 + 20, x1 - 100 * args.size, y1 - 20]


class RanchCommands:
    """Seed the starting fence and troughs through the engine's normal validation and storage path."""

    def __init__(self, db: SandboxDatabase):
        self.db = db
        self.seeding = True

    def get(self, path: str):
        if path != "/api/marks":
            raise ValueError("unexpected simulator read")
        with self.db.connection() as conn:
            return marks.listed(conn)

    def post(self, path: str, body: dict) -> dict:
        with self.db.connection() as conn:
            if path == "/api/config":
                return {"version": fences.set_config(conn, body)}
            if path == "/api/marks/seed":
                seed = marks.SeedIn(**body)
                return {"added": marks.seed(conn, seed.water, seed.land)}
            if path != "/api/fences":
                raise ValueError("unexpected simulator command")
            latest = conn.execute("SELECT version FROM fence ORDER BY seq DESC LIMIT 1").fetchone()
            if self.seeding and latest:
                return latest
            if moves.running(conn):  # the ranch's own rotation waits: sending it would end the visitor's move
                return latest
            if get_meta(conn, VISITOR_FENCED):  # and stops once the visitor fences the herd themselves
                return latest
            if self.seeding:  # the visitor's ranch starts with its paddock saved, the herd in it (#90)
                saved = paddocks.add(conn, paddocks.PaddockIn(name="Starting paddock", inclusion=body["inclusion"],
                                                              exclusions=body["exclusions"],
                                                              zone_width_m=body["zone_width_m"]))
                return fences.create(conn, body["inclusion"], body["exclusions"], body["zone_width_m"],
                                     body["active_from"], 0, "Starting paddock", True, paddock_id=saved["id"])
            return fences.create(conn, body["inclusion"], body["exclusions"], body["zone_width_m"],
                                 body["active_from"], 0, "Simulated rotation", True)


class Session:
    def __init__(self, db: SandboxDatabase, settings: Settings, row: dict, ranches: Path, out: Path):
        self.db, self.settings = db, settings
        self.out = out
        out.mkdir(parents=True, exist_ok=True)
        data = scenario_data(ranches, row["preset"], row["overrides"])
        validate_run(data)
        run = data.get("run", {})
        with db.connection() as conn:
            clock = get_meta(conn, "ranch_clock")
            requested = run.get("start")
            if requested:
                when = datetime.fromisoformat(requested)
                first = int((when if when.tzinfo else when.replace(tzinfo=timezone.utc)).timestamp())
            else:
                first = int(datetime.fromisoformat(DEFAULT_START).timestamp())
            start = clock["ranch"] if clock else first
            origin = get_meta(conn, "sandbox_start", start)
            set_meta(conn, "sandbox_start", origin)
            self.end_at = scenario_end(origin, get_meta(conn, "sandbox_end"), run.get("days", RUN_DAYS),
                                       row["overrides"])
            set_meta(conn, "sandbox_end", self.end_at)
            set_ranch_clock(conn, start, speed=row["speed"], paused=True, sandbox=True)
        args = parse_args(["--out", str(out), "--track-s", "0",
                           "--start", datetime.fromtimestamp(start, timezone.utc).isoformat(),
                           "--speed", str(row["speed"]), "--resume"], ranch_data=data)
        self.research_scenario = {"extends_preset": bool(row["overrides"]), "seed": args.seed,
                                  "plan": args.plan, "pasture_kind": args.weather,
                                  "gps": args.gps_kw, "training": args.training,
                                  "start_ranch_time": origin,
                                  "settings_fingerprint": research.settings_fingerprint(data)}
        if args.cows > COW_LIMIT and "=" in args.cattle:
            raise ValueError("sandbox preset exceeds the herd limit")
        args.cows = min(args.cows, COW_LIMIT)
        fit_start(args, "start_box" in (row["overrides"] or {}).get("herd", {}))
        self.store = Store(str(out / "agent.db"))
        commands = RanchCommands(db)

        def backend(sim, pasture, ids, book, clock):
            self.radio = LocalRadio(self.store, clock)
            return BridgeBackend(sim, pasture, ids, book, clock, self.radio, commands)
        try:
            self.runner = Runner(args, backend_factory=backend)
            commands.seeding = False
        except (Exception, SystemExit):
            self.store.close()
            raise
        self.last_tick = time.monotonic()
        self.last_sync = self.last_tick - 1
        self.saved_at = self.runner.now()
        self.steps = max(0, start - origin)
        self.credit = 0.0
        self.recent_activity = deque(maxlen=60)
        with db.connection() as conn:
            self.watched_at = get_meta(conn, "watched_at", self.runner.now())

    def sync(self, speed: int, paused: bool, *, checkpoint: bool = False, jobs: bool | None = None):
        """`jobs`: run the ranch's moves, strips, rotation and alerts this time; by default only while running. A
        fast-forward that ends in pause runs them once at its target, as if the ranch had run there and paused
        (Codex audit #68 P2)."""
        runner, agent = self.runner, self.radio.agent
        # Save the collar and herd state before exposing a newer clock to the app.
        if checkpoint or runner.now() - self.saved_at >= 60:
            state.save(runner)
            self.saved_at = runner.now()
        items = [{"seq": seq, "msg": msg} for seq, msg in self.store.peek()]
        # The "Unplug the base radio" drill: the Pi still reports, its radio is gone (the top bar says so).
        unplugged = bool(runner.faults and runner.faults.base_down(runner.now()))
        acked = ingest(self.db, "base1", self.store.get("store_id"), {**agent.stats(), "radio_connected": not unplugged},
                       items, sim_clock=(runner.now(), speed, paused))
        self.store.delete_through(acked)
        with self.db.connection() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (DRILL_LOCK,))  # a drill posted now isn't lost
            queue = get_meta(conn, "drills")
            if queue:  # F4: faults the visitor asked for, applied now
                set_meta(conn, "drills", [])
                done = []
                applied = dict(runner.applied_drills)  # id -> what it did
                for d in queue:
                    cid = d.get("collar_id")
                    action_id = d.get("id")
                    if action_id in applied:  # a rolled-back retry: report without replaying the drill
                        what = applied[action_id]
                    else:
                        try:
                            if cid is not None and cid not in runner.ids:  # e.g. a collar replaced by a spare
                                raise IndexError(cid)
                            what = runner.drill(d["kind"], None if cid is None else runner.ids.index(cid))
                        except (ValueError, IndexError):
                            done.append({**d, "t": runner.now(), "what": "The selected collar is unavailable", "applied": False})
                            continue
                        if action_id:
                            runner.applied_drills.append([action_id, what])
                    done.append({**d, "t": runner.now(), "what": what, "applied": True})
                set_meta(conn, "drills_done", ((get_meta(conn, "drills_done") or []) + done)[-10:])
                if done:  # checkpoint now: a crash before the next 60 s save must not undo a drill marked done
                    state.save(runner)
                    self.saved_at = runner.now()
            if (not paused) if jobs is None else jobs:
                moves.advance(conn)
                strips.advance(conn)
                rotation.advance(conn)
                training.advance(conn)
                alerts.tick(conn, self.settings, time.time())
            desired = fences.desired_downlinks(conn)
            herd = runner.herd
            activity = Counter(ACTIVITIES[int(i)] for i in herd.activity)
            goals = ("none", "water", "shade", "herd", "forage", "calf")
            destinations = Counter(goals[int(i)] for i in herd.goal if i)
            movement = {
                "ranch_time": runner.now(), "animals": herd.n, "activity": dict(activity),
                "destinations": dict(destinations), "moving": int((herd.speed >= 0.25).sum()),
                # What each cow is doing and why, by collar id: the sandbox shows the simulator's reasons (#99).
                "why": dict(Counter(WHY[int(i)] for i in herd.why).most_common(5)),
                "cows": {str(runner.ids[i]): [ACTIVITIES[int(herd.activity[i])], WHY[int(herd.why[i])]]
                         for i in range(herd.n)},
                "recent_minutes": len(self.recent_activity),
                "recent_activity": dict(sum(self.recent_activity, Counter())),
                "truth": runner.collar_truth(),  # E4: inside each collar, for the cow sheet
                "collars_reporting": int(conn.execute("SELECT count(*) AS n FROM collar WHERE last_rx IS NOT NULL")
                                         .fetchone()["n"]),
            }
            set_meta(conn, "model_movement", movement)
            set_meta(conn, "watched_at", self.watched_at)
            if self.settings.demo_research:
                research.attempt(conn, research.sandbox_observe, build=self.settings.build_id, scenario=self.research_scenario,
                                         movement=movement)
        agent.set_downlinks(desired)
        agent.retry_full()
        runner.backend.poll()

    def tick(self, row: dict, now: float):
        watched = row.get("watched", True)
        if watched:
            self.watched_at = self.runner.now()
        elif self.runner.now() - self.watched_at >= UNWATCHED_MAX_S:
            self.last_tick = now
            return "resting"  # until someone looks again
        target = row["skip_to"]
        saved_speed, saved_pause = row["speed"], row["paused"]
        speed, paused = (MAX_SPEED, False) if target is not None else (saved_speed, saved_pause)
        if not watched:
            speed = min(speed, UNWATCHED_MAX_SPEED)
        elapsed, self.last_tick = max(0.0, now - self.last_tick), now
        self.credit = 0.0 if paused else min(STEP_LIMIT, self.credit + elapsed * speed)
        remaining = self.end_at - self.runner.now()
        if target is not None:
            remaining = min(remaining, target - self.runner.now())
        steps = max(0, min(int(self.credit), remaining))
        self.credit -= steps
        for _ in range(steps):
            self.runner.step(self.steps)
            self.steps += 1
            if self.steps % 60 == 0:
                self.recent_activity.append(Counter(ACTIVITIES[int(i)] for i in self.runner.herd.activity))
            if self.steps % 3600 == 0:  # the same hourly log line as the live sim (#99 Q6)
                self.runner.metrics.emit(self.runner.hour_line(self.steps, 0.0))
            if self.runner.metrics.violations:
                raise SafetyViolation("sandbox stopped on a simulation invariant violation")
        finished = self.runner.now() >= self.end_at
        reached = target is not None and (self.runner.now() >= target or finished)
        if reached:
            speed, paused = saved_speed, saved_pause
            self.credit = 0.0
        if reached or finished or now - self.last_sync >= 1:
            self.sync(speed, paused or finished, checkpoint=reached or finished, jobs=True if reached else None)
            self.last_sync = now
        if reached:
            # Clear the request only after the checkpoint and published ranch time succeed.
            with self.db.connection() as conn:
                conn.execute("UPDATE public.sandbox SET skip_to=NULL WHERE schema_name=%s AND skip_to=%s",
                             (self.db.schema, target))
        return "finished" if finished else "fast_forwarding" if target is not None and not reached else (
            "paused" if paused else "running")

    def close(self, *, save: bool):
        try:
            if save:
                state.save(self.runner)
                with self.db.connection() as conn:
                    set_ranch_clock(conn, self.runner.now(), paused=True, sandbox=True)
        finally:
            self.store.close()
            self.runner.data.close()
            self.runner.sim.close()


def choose(rows: list[dict], held: dict[str, float], waiting: dict[str, float], limit: int, now: float) -> list[str]:
    """Which ranches have a simulator slot. `held` and `waiting` give the time each got one or began to wait.

    A ranch keeps its slot while it stays in `rows`. A watched ranch that is waiting takes a slot from an
    unwatched one, or from a watched one that has had MIN_HOLD_SECONDS, longest held first. A ranch nobody is
    watching only gets a free slot.
    """
    by_name = {r["schema_name"]: r for r in rows}
    keep = [name for name in held if name in by_name]
    queue = sorted((name for name in by_name if name not in held),
                   key=lambda name: (not by_name[name]["watched"], waiting.get(name, now), name))
    while queue and len(keep) < limit:
        keep.append(queue.pop(0))
    wanting = [name for name in queue if by_name[name]["watched"]]
    yielding = sorted((name for name in keep if name in held and
                       (not by_name[name]["watched"] or now - held[name] >= MIN_HOLD_SECONDS)),
                      key=lambda name: (by_name[name]["watched"], held[name]))
    for loser, winner in zip(yielding, wanting):
        keep[keep.index(loser)] = winner
    return keep


class Supervisor:
    def __init__(self, db: Database, settings: Settings, ranches: Path, runs: Path, limit: int, *, budget=None,
                 clock=time.monotonic):
        self.db, self.settings, self.ranches, self.runs, self.limit = db, settings, ranches, runs, limit
        self.sessions: dict[str, Session] = {}
        self.clock = clock
        self.held: dict[str, float] = {}      # when each running ranch got its slot
        self.waiting: dict[str, float] = {}   # when each queued ranch began to wait
        self.failures: dict[str, list[float]] = {}
        self.next_cleanup = 0.0
        self.budget = budget or ResourceBudget(runs)
        self.capacity_reason = None
        self.next_capacity_report = 0.0

    def set_status(self, schema: str, status: str):
        with self.db.connection() as conn:
            conn.execute("UPDATE public.sandbox SET runner_state=%s WHERE schema_name=%s AND runner_state<>%s",
                         (status, schema, status))

    def stop(self, schema: str, *, save: bool):
        self.held.pop(schema, None)
        session = self.sessions.pop(schema)
        with contextlib.suppress(RanchMissing):
            session.close(save=save)

    def cleanup(self):
        with self.db.connection() as conn:
            retained = {r["schema_name"] for r in conn.execute(
                "SELECT schema_name FROM public.sandbox WHERE expires_at>now()")}
        for path in self.runs.iterdir() if self.runs.is_dir() else ():
            if (SANDBOX_DIR.fullmatch(path.name) and path.name not in retained
                    and not path.is_symlink() and path.is_dir()):
                shutil.rmtree(path)

    def retry_at(self, schema: str) -> float:
        times = self.failures[schema]
        return times[-1] + RETRY_DELAYS[min(len(times), len(RETRY_DELAYS)) - 1]

    def check_capacity(self):
        now = time.monotonic()
        reason = self.budget.check(now)
        if reason != self.capacity_reason or now >= self.next_capacity_report:
            with self.db.connection() as conn:
                conn.execute("INSERT INTO public.sandbox_capacity (limited) VALUES (%s) "
                             "ON CONFLICT (singleton) DO UPDATE SET limited=excluded.limited, checked_at=now()",
                             (reason is not None,))
                if reason:
                    conn.execute("UPDATE public.sandbox SET runner_state='resource_limited' "
                                 "WHERE runner_state IN ('running','paused','fast_forwarding','awaiting_runner','sleeping',"
                                 "'queued','retrying') "
                                 "AND preset<>'empty' AND expires_at>now()")
                else:
                    conn.execute("UPDATE public.sandbox SET runner_state='awaiting_runner' "
                                 "WHERE runner_state='resource_limited' AND expires_at>now()")
            if reason != self.capacity_reason:
                LOG.warning("sandbox capacity %s: %s", reason or "recovered", self.budget.reading)
            self.capacity_reason = reason
            self.next_capacity_report = now + 30
        if reason:
            for schema in list(self.sessions):
                self.stop(schema, save=reason == "low_memory")
        return reason is None

    def tick(self):
        if not self.check_capacity():
            if time.monotonic() >= self.next_cleanup:
                self.cleanup()
                self.next_cleanup = time.monotonic() + 60
            return
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT schema_name, browser_hash, preset, speed, paused, runner_state, skip_to, overrides, "
                "(skip_to IS NOT NULL OR last_seen>now()-make_interval(secs => %s)) AS watched FROM public.sandbox "
                "WHERE expires_at>now() AND preset<>'empty' AND runner_state NOT IN ('error','finished')",
                (WATCHED_SECONDS,),
            ).fetchall()
        self.db.upgrade_behind()
        rows = [r for r in rows if r["schema_name"] not in self.db.behind]  # not yet on this schema
        rows = [r for r in rows if r["runner_state"] != "resting" or r["watched"]]
        now = self.clock()
        for schema, times in list(self.failures.items()):
            if now - times[-1] >= FAILURE_WINDOW:
                del self.failures[schema]
        ready = [r for r in rows if r["schema_name"] not in self.failures
                 or now >= self.retry_at(r["schema_name"])]
        chosen = choose(ready, self.held, self.waiting, self.limit, now)
        present = {r["schema_name"] for r in ready}
        for schema in self.sessions.keys() - set(chosen):
            self.stop(schema, save=True)
            self.set_status(schema, "queued" if schema in present else "sleeping")
        self.waiting = {name: self.waiting.get(name, now) for name in present - set(chosen)}
        by_name = {r["schema_name"]: r for r in ready}
        for schema in self.waiting:
            if by_name[schema]["runner_state"] != "queued":
                self.set_status(schema, "queued")
        for schema in chosen:
            row = by_name[schema]
            try:
                if schema not in self.sessions:
                    self.sessions[schema] = Session(
                        SandboxDatabase(self.db, schema, row["browser_hash"]), self.settings, row,
                        self.ranches, self.runs / schema,
                    )
                    self.held[schema] = now
                status = self.sessions[schema].tick(row, time.monotonic())
                if status in ("finished", "resting"):
                    self.stop(schema, save=True)
                if status != row["runner_state"]:
                    self.set_status(schema, status)
            except RanchMissing:
                if schema in self.sessions:
                    self.stop(schema, save=False)
            except psycopg.OperationalError:
                raise  # keep the local outbox, retry once the database returns
            except (Exception, SystemExit) as error:
                LOG.exception("sandbox %s stopped", schema)
                if schema in self.sessions:
                    self.stop(schema, save=False)
                times = self.failures.setdefault(schema, [])
                times.append(now)
                final = isinstance(error, SafetyViolation) or len(times) > len(RETRY_DELAYS)
                self.set_status(schema, "error" if final else "retrying")
        if time.monotonic() >= self.next_cleanup:
            self.cleanup()
            self.next_cleanup = time.monotonic() + 60

    def close(self):
        for schema in list(self.sessions):
            try:
                self.stop(schema, save=True)
                self.set_status(schema, "sleeping")
            except psycopg.OperationalError:
                LOG.warning("sandbox %s stopped while the database was unavailable", schema)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ranches", type=Path)
    ap.add_argument("--runs", type=Path, default=Path("runs/sandboxes"))
    ap.add_argument("--max-awake", type=int, choices=range(1, 9), default=2)
    ap.add_argument("--min-disk-mib", type=int, default=1024)
    ap.add_argument("--min-memory-mib", type=int, default=256)
    args = ap.parse_args(argv)
    if min(args.min_disk_mib, args.min_memory_mib) < 1:
        ap.error("resource floors must be positive")
    settings = Settings.from_env()
    if not settings.sandbox:
        ap.error("set OP_SANDBOX=1 to run sandbox herds")
    find_lib()
    logging.basicConfig(level=logging.INFO)
    stop = Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    with psycopg.connect(settings.db, autocommit=True) as lock:
        if not lock.execute("SELECT pg_try_advisory_lock(%s)", (RUNNER_LOCK,)).fetchone()[0]:
            ap.error("a sandbox runner is already connected to this database")
        db = Database(settings.db)
        budget = ResourceBudget(args.runs, min_disk_mib=args.min_disk_mib, min_memory_mib=args.min_memory_mib)
        supervisor = Supervisor(db, settings, args.ranches or settings.sandbox_presets, args.runs, args.max_awake,
                                budget=budget)
        try:
            while not stop.is_set():
                try:
                    lock.execute("SELECT 1")  # stop if the exclusive runner connection is lost
                except psycopg.OperationalError:
                    break
                try:
                    supervisor.tick()
                except psycopg.OperationalError:
                    LOG.warning("sandbox engine unavailable")
                stop.wait(0.25)
        finally:
            supervisor.close()
            db.close()


if __name__ == "__main__":
    main()
