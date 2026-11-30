"""Bounded demo research data. Modeled outputs and operator actions have separate provenance."""
from datetime import datetime, timezone
import hashlib
import json
import logging

import psycopg

from opcodec import Config

from . import fences
from .db import get_meta, ranch_now

LOG = logging.getLogger(__name__)
RETENTION_DAYS = 90
OBSERVATION_WRITE_LOCK = 0x4F55
LOCK_BUDGET_MS = 250
STATEMENT_BUDGET_MS = 750


def set_timeouts(conn, lock_ms: int, statement_ms: int):
    conn.execute("SELECT set_config('lock_timeout', %s, true), set_config('statement_timeout', %s, true)",
                 (f"{lock_ms}ms", f"{statement_ms}ms"))


def attempt(conn, operation, *args, **kwargs) -> bool:
    """Confine optional instrumentation failures to a savepoint in the ranch transaction."""
    try:
        with conn.transaction():
            prior = {row["name"]: int(row["setting"]) for row in conn.execute(
                "SELECT name, setting FROM pg_settings WHERE name IN ('lock_timeout', 'statement_timeout')"
            )}
            lock_ms = prior["lock_timeout"]
            statement_ms = prior["statement_timeout"]
            budget = (min(lock_ms or LOCK_BUDGET_MS, LOCK_BUDGET_MS),
                      min(statement_ms or STATEMENT_BUDGET_MS, STATEMENT_BUDGET_MS))
            if budget != (lock_ms, statement_ms):
                set_timeouts(conn, *budget)
            operation(conn, *args, **kwargs)
            if budget != (lock_ms, statement_ms):
                set_timeouts(conn, lock_ms, statement_ms)
    except psycopg.Error as error:
        LOG.warning("demo research %s failed (SQLSTATE %s)", operation.__name__, error.sqlstate)
        return False
    return True


def usage(conn, preset: str, action: str):
    attempt(conn, record_usage, preset, action)


def record_usage(conn, preset: str, action: str):
    day = datetime.now(timezone.utc).date()
    conn.execute("INSERT INTO public.demo_usage VALUES (%s,%s,%s,1) "
                 "ON CONFLICT (day,preset,action) DO UPDATE SET count=demo_usage.count+1",
                 (day, preset, action))


def sandbox_usage(conn, action: str):
    row = conn.execute("SELECT preset FROM public.sandbox WHERE schema_name=current_schema() AND research_opt_in").fetchone()
    if row:
        record_usage(conn, row["preset"], action)


def observe(conn, *, source: str, run: str, preset: str, build: str, scenario: dict, movement: dict | None = None):
    """Write one observed snapshot per ranch hour. Missing hours stay missing."""
    now = ranch_now(conn)
    hour = now // 3600
    key = hashlib.sha256(run.encode()).hexdigest()[:24]
    if conn.execute("SELECT 1 FROM public.demo_observation WHERE source=%s AND run_key=%s AND ranch_hour=%s",
                    (source, key, hour)).fetchone():
        return
    cfg = fences.current_config(conn)
    interval = cfg["settings"]["report_interval_min"] if cfg else Config(1).report_interval_min
    herd = conn.execute(
        "SELECT count(*) AS collars, count(*) FILTER (WHERE last_rx >= %s) AS heard_recently, "
        "count(*) FILTER (WHERE last_fix >= %s) AS recent_fix FROM collar WHERE NOT retired",
        (now - interval * 120, now - interval * 120),
    ).fetchone()
    if not herd["collars"]:
        return
    target = conn.execute("SELECT version, active_from FROM fence WHERE herd ORDER BY seq DESC LIMIT 1").fetchone()
    events = {row["name"]: row["n"] for row in conn.execute(
        "SELECT name, count(*) AS n FROM event WHERE time >= to_timestamp(%s) AND time <= to_timestamp(%s) "
        "AND name IN ('PULSE','ESCAPE','FENCE_ACTIVE') GROUP BY name", (now - 3600, now))}
    traffic = conn.execute(
        "SELECT count(*) AS reports, sum(warnings) AS warnings FROM report "
        "WHERE time >= to_timestamp(%s) AND time <= to_timestamp(%s)", (now - 3600, now),
    ).fetchone()
    metrics = {**herd, "report_interval_min": interval, "events_in_last_hour": events,
               "reports_in_last_hour": traffic["reports"], "warnings_in_last_hour": traffic["warnings"],
               "ranch_time": now}
    if target:
        metrics["target_fence"] = {**target, **fences.delivery_counts(conn, target["version"])}
    if movement is not None:
        metrics["modeled_activity"] = movement["activity"]
        metrics["modeled_destinations"] = movement["destinations"]
        metrics["modeled_moving"] = movement["moving"]
        metrics["modeled_herd_size"] = movement["animals"]
    # Export advances by ID. Keep allocation and commit in order across live and sandbox writers.
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (OBSERVATION_WRITE_LOCK,))
    conn.execute("INSERT INTO public.demo_observation (source,run_key,preset,build_id,ranch_hour,scenario,metrics) "
                 "VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (source,run_key,ranch_hour) DO NOTHING",
                 (source, key, preset, build, hour, json.dumps(scenario), json.dumps(metrics)))


def sandbox_observe(conn, *, build: str, scenario: dict, movement: dict):
    row = conn.execute("SELECT schema_name, preset FROM public.sandbox "
                       "WHERE schema_name=current_schema() AND research_opt_in").fetchone()
    if row:
        observe(conn, source="sandbox", run=row["schema_name"], preset=row["preset"], build=build,
                scenario=scenario, movement=movement)


def live_observe(conn, *, build: str, offline_s: int):
    sample = get_meta(conn, "ranch_clock")
    if not sample or datetime.now(timezone.utc).timestamp() - sample["wall"] > offline_s:
        return
    active = conn.execute("SELECT 1 FROM base_station WHERE last_seen > now()-make_interval(secs => %s) LIMIT 1",
                          (offline_s,)).fetchone()
    if active:
        observe(conn, source="live_demo", run="live_demo", preset="live-demo", build=build, scenario={})


def prune(conn):
    conn.execute("DELETE FROM public.demo_observation WHERE recorded_at < now()-make_interval(days => %s)",
                 (RETENTION_DAYS,))
    conn.execute("DELETE FROM public.demo_usage WHERE day < (now() AT TIME ZONE 'UTC')::date-%s", (RETENTION_DAYS,))


def settings_fingerprint(scenario: dict) -> str:
    """Compare configured simulator conditions across runs without exporting the inputs."""
    settings = {section: dict(values) for section, values in scenario.items()}
    run = settings.get("run", {})
    for key in ("speed", "track_s", "start"):
        run.pop(key, None)
    settings.get("pasture", {}).pop("origin", None)
    canonical = json.dumps(settings, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()
