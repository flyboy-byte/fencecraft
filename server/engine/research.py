"""Bounded demo research data. Modeled outputs and operator actions have separate provenance."""
from datetime import datetime, timezone
import hashlib
import json

from opcodec import Config

from . import fences
from .db import get_meta, ranch_now

RETENTION_DAYS = 90
OBSERVATION_WRITE_LOCK = 0x4F55


def usage(conn, preset: str, action: str):
    day = datetime.now(timezone.utc).date()
    conn.execute("INSERT INTO public.demo_usage VALUES (%s,%s,%s,1) "
                 "ON CONFLICT (day,preset,action) DO UPDATE SET count=demo_usage.count+1",
                 (day, preset, action))


def sandbox_usage(conn, action: str):
    row = conn.execute("SELECT preset FROM public.sandbox WHERE schema_name=current_schema() AND research_opt_in").fetchone()
    if row:
        usage(conn, row["preset"], action)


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
    target = conn.execute("SELECT version, active_from FROM fence ORDER BY seq DESC LIMIT 1").fetchone()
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
