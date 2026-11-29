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
from pathlib import Path
from threading import Event

import psycopg

from base_agent.core import Agent
from base_agent.store import Store
from opsim import state
from opsim.bridge import BridgeBackend
from opsim.native import find_lib
from opsim.run import Runner, parse_args

from . import alerts, fences
from .config import Settings
from .db import Database, RanchMissing, SandboxDatabase, get_meta, set_ranch_clock
from .ingest import ingest

LOG = logging.getLogger(__name__)
RUNNER_LOCK = 0x4F54
COW_LIMIT = 50
IDLE_SECONDS = 300
STEP_LIMIT = 60
SANDBOX_DIR = re.compile(r"sbx_[0-9a-f]{16}")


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


class RanchCommands:
    """Seed the starting fence through the engine's normal validation and storage path."""

    def __init__(self, db: SandboxDatabase):
        self.db = db

    def post(self, path: str, body: dict) -> dict:
        with self.db.connection() as conn:
            if path == "/api/config":
                return {"version": fences.set_config(conn, body)}
            if path != "/api/fences":
                raise ValueError("unexpected simulator command")
            latest = conn.execute("SELECT version FROM fence ORDER BY seq DESC LIMIT 1").fetchone()
            if latest:
                return latest
            return fences.create(conn, body["inclusion"], body["exclusions"], body["zone_width_m"],
                                 body["active_from"], 0, "Starting paddock", True)


class Session:
    def __init__(self, db: SandboxDatabase, settings: Settings, row: dict, ranches: Path, out: Path):
        self.db, self.settings = db, settings
        self.out = out
        out.mkdir(parents=True, exist_ok=True)
        with db.connection() as conn:
            clock = get_meta(conn, "ranch_clock")
            start = clock["ranch"] if clock else int(time.time())
            set_ranch_clock(conn, start, speed=row["speed"], paused=True)
        args = parse_args(["--ranch", str(ranches / f"{row['preset']}.toml"), "--out", str(out), "--plan", "static",
                           "--track-s", "0", "--start", datetime.fromtimestamp(start, timezone.utc).isoformat(),
                           "--speed", str(row["speed"]), "--resume"])
        if args.cows > COW_LIMIT and "=" in args.cattle:
            raise ValueError("sandbox preset exceeds the herd limit")
        args.cows = min(args.cows, COW_LIMIT)
        self.store = Store(str(out / "agent.db"))
        def backend(sim, pasture, ids, book, clock):
            self.radio = LocalRadio(self.store, clock)
            return BridgeBackend(sim, pasture, ids, book, clock, self.radio, RanchCommands(db))
        try:
            self.runner = Runner(args, backend_factory=backend)
        except (Exception, SystemExit):
            self.store.close()
            raise
        self.last_tick = time.monotonic()
        self.last_sync = self.last_tick - 1
        self.saved_at = self.runner.now()
        self.steps = 0
        self.credit = 0.0

    def sync(self, speed: int, paused: bool):
        runner, agent = self.runner, self.radio.agent
        # Save the collar and herd state before exposing a newer clock to the app.
        if runner.now() - self.saved_at >= 60:
            state.save(runner)
            self.saved_at = runner.now()
        items = [{"seq": seq, "msg": msg} for seq, msg in self.store.peek()]
        acked = ingest(self.db, "base1", self.store.get("store_id"), {**agent.stats(), "radio_connected": True},
                       items, sim_clock=(runner.now(), speed, paused))
        self.store.delete_through(acked)
        with self.db.connection() as conn:
            if not paused:
                alerts.tick(conn, self.settings, time.time())
            desired = fences.desired_downlinks(conn)
        agent.set_downlinks(desired)
        agent.retry_full()
        runner.backend.poll()

    def tick(self, row: dict, now: float):
        speed, paused = row["speed"], row["paused"]
        elapsed, self.last_tick = max(0.0, now - self.last_tick), now
        self.credit = 0.0 if paused else min(STEP_LIMIT, self.credit + elapsed * speed)
        steps = int(self.credit)
        self.credit -= steps
        for _ in range(steps):
            self.runner.step(self.steps)
            self.steps += 1
            if self.runner.metrics.violations:
                raise RuntimeError("sandbox stopped on a simulation invariant violation")
        if now - self.last_sync >= 1:
            self.sync(speed, paused)
            self.last_sync = now

    def close(self, *, save: bool):
        try:
            if save:
                state.save(self.runner)
                with self.db.connection() as conn:
                    set_ranch_clock(conn, self.runner.now(), paused=True)
        finally:
            self.store.close()
            self.runner.data.close()
            self.runner.sim.close()


class Supervisor:
    def __init__(self, db: Database, settings: Settings, ranches: Path, runs: Path, limit: int):
        self.db, self.settings, self.ranches, self.runs, self.limit = db, settings, ranches, runs, limit
        self.sessions: dict[str, Session] = {}
        self.next_cleanup = 0.0

    def set_status(self, schema: str, status: str):
        with self.db.connection() as conn:
            conn.execute("UPDATE public.sandbox SET runner_state=%s WHERE schema_name=%s AND runner_state<>%s",
                         (status, schema, status))

    def stop(self, schema: str, *, save: bool):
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

    def tick(self):
        with self.db.connection() as conn:
            rows = conn.execute(
                "SELECT schema_name, browser_hash, preset, speed, paused, runner_state FROM public.sandbox "
                "WHERE expires_at>now() AND last_seen>now()-make_interval(secs => %s) AND runner_state<>'error' "
                "ORDER BY last_seen DESC, schema_name LIMIT %s", (IDLE_SECONDS, self.limit),
            ).fetchall()
        awake = {r["schema_name"] for r in rows}
        for schema in self.sessions.keys() - awake:
            self.stop(schema, save=True)
            self.set_status(schema, "sleeping")
        for row in rows:
            schema = row["schema_name"]
            try:
                if row["preset"] == "empty":
                    self.set_status(schema, "empty")
                    continue
                if schema not in self.sessions:
                    self.sessions[schema] = Session(
                        SandboxDatabase(self.db, schema, row["browser_hash"]), self.settings, row,
                        self.ranches, self.runs / schema,
                    )
                self.sessions[schema].tick(row, time.monotonic())
                self.set_status(schema, "paused" if row["paused"] else "running")
            except RanchMissing:
                if schema in self.sessions:
                    self.stop(schema, save=False)
            except psycopg.OperationalError:
                raise  # keep the local outbox, retry once the database returns
            except (Exception, SystemExit):
                LOG.exception("sandbox %s stopped", schema)
                if schema in self.sessions:
                    self.stop(schema, save=False)
                self.set_status(schema, "error")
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
    ap.add_argument("--ranches", type=Path, default=Path("sim/ranches"))
    ap.add_argument("--runs", type=Path, default=Path("runs/sandboxes"))
    ap.add_argument("--max-awake", type=int, choices=range(1, 9), default=2)
    args = ap.parse_args(argv)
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
        supervisor = Supervisor(db, settings, args.ranches, args.runs, args.max_awake)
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
                stop.wait(0.1)
        finally:
            supervisor.close()
            db.close()


if __name__ == "__main__":
    main()
