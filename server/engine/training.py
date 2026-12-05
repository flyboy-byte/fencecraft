"""Training week (PLAN B1; Monil-rancher audit 2026-12-01 §1.3): a new herd learns the virtual fence in three phases,
and the app answers "has every cow met the sound and the pulse?".

Phases follow Monil's documented week (adapt 1 d, exposure 2 d, control 4 d), done in a small paddock with a physical
fence behind the virtual one:
- settle (1 d): collars on, **sound only** (the collar's training setting): they hear the tone at the line, no pulse.
- exposure (2 d): full cues: each cow should hear the sound and then feel a pulse at least once.
- control (4 d): full cues; pulses should fall as they learn to turn on the sound.
The phases change the ranch's collar settings through the normal config path. The settling and exposure clocks
wait for application acknowledgements. The firmware's hard limits are untouched (pulse never sent by air).
Per cow, from what collars report since the start: warnings (`report.warnings`) and PULSE events.
"""
from __future__ import annotations

from fastapi import HTTPException
from opcodec import ACK_OK, DG_CONFIG, Config

from .db import get_meta, ranch_now, set_meta
from . import fences, moves

KEY = "training"
D = 86400
PHASES = [("settle", 1, "Sound only: collars on, the fence plays its tone but never pulses"),
          ("exposure", 2, "Full cues: each cow should meet the sound and the pulse"),
          ("control", 4, "Full cues: pulses should fall as they turn back on the sound")]


def _settings(conn) -> dict:
    cfg = fences.current_config(conn)
    if cfg:
        return dict(cfg["settings"])
    c = Config(1)
    return {k: getattr(c, k) for k in ("audio_scale_s", "level", "training", "report_interval_min", "fix_interval_min")}


def active(conn) -> bool:
    return (get_meta(conn, KEY) or {}).get("state") == "running"


def _eligible(conn) -> list[dict]:
    return conn.execute("SELECT id, name FROM collar WHERE NOT retired AND fence_off_at IS NULL ORDER BY id").fetchall()


def _request_phase(conn, plan: dict, phase: int):
    plan.update(phase=phase, phase_started=None,
                config_version=fences.set_config(conn, {**_settings(conn), "training": phase == 0}))


def _roster(conn, plan: dict) -> list[dict]:
    """The collars that began the week and are still on a fence: one retired or taken off must not hold the clock."""
    eligible = _eligible(conn)
    if "cohort" not in plan:
        return eligible
    still = {cow["id"] for cow in eligible}
    return [cow for cow in plan["cohort"] if cow["id"] in still]


def swapped(conn, old: int, spare: int):
    """A spare took this cow's record (swap.py, Codex #77): she stays in the training week under the spare's id, and the
    phase clock waits for the spare to confirm the current setting like any other collar."""
    plan = get_meta(conn, KEY)
    if not plan or plan.get("state") != "running" or "cohort" not in plan:
        return
    if any(cow["id"] == old for cow in plan["cohort"]):
        plan["cohort"] = [{**cow, "id": spare} if cow["id"] == old else cow for cow in plan["cohort"]]
        set_meta(conn, KEY, plan)


def _pending_collars(conn, plan: dict, roster: list[dict]) -> list[dict]:
    if plan.get("config_version") is None:
        return roster
    confirmed = {row["collar_id"] for row in conn.execute(
        "SELECT collar_id FROM delivery WHERE grp=%s AND version=%s AND status=%s",
        (DG_CONFIG, plan["config_version"], ACK_OK))}
    return [cow for cow in roster if cow["id"] not in confirmed]


def start(conn) -> dict:
    moves.lock(conn)
    if active(conn):
        return status(conn)
    move = moves.running(conn) or {}
    settings = _settings(conn)
    if settings.get("ttl_q") or move.get("lag_report_min"):
        raise HTTPException(409, "Finish the move with faster collar reports before starting training")
    roster = _eligible(conn)
    if not roster:
        raise HTTPException(409, "Training needs at least one collar on fence")
    plan = {"state": "running", "started": ranch_now(conn), "was_training": bool(settings.get("training")),
            "cohort": roster}
    _request_phase(conn, plan, 0)
    set_meta(conn, KEY, plan)
    return status(conn)


def stop(conn) -> dict:
    moves.lock(conn)
    plan = get_meta(conn, KEY)
    if plan and plan["state"] == "running":
        plan.update(state="stopped", ended=ranch_now(conn))
        fences.set_config(conn, {**_settings(conn), "training": plan.get("was_training", False)})
        set_meta(conn, KEY, plan)
    return status(conn)


def advance(conn):
    """Time in a phase starts only once the requested config has been acknowledged."""
    if not active(conn):
        return
    moves.lock(conn)
    plan = get_meta(conn, KEY)
    if not plan or plan.get("state") != "running":
        return
    now = ranch_now(conn)
    phase = plan["phase"]
    if "config_version" not in plan:  # Existing in-flight weeks did not record delivery evidence.
        plan["cohort"] = _eligible(conn)
        if phase >= 1:  # past settling: count from its start, as it did, or its cows read as never having heard
            plan.setdefault("settled_at", plan["started"])
            plan.setdefault("exposure_at", plan["started"] + PHASES[0][1] * D)
        _request_phase(conn, plan, phase)
    elif plan["phase_started"] is None:
        roster = _roster(conn, plan)
        if not roster or _pending_collars(conn, plan, roster):
            return
        plan["phase_started"] = now
        if phase == 0:
            plan["settled_at"] = now
        if phase == 1:
            plan.setdefault("exposure_at", now)
    elif now < plan["phase_started"] + PHASES[phase][1] * D:
        return
    elif phase == 0:
        _request_phase(conn, plan, 1)
    elif phase == 1:
        plan.update(phase=2, phase_started=now)
    else:
        plan.update(state="done", phase=len(PHASES), ended=now)
    set_meta(conn, KEY, plan)


def status(conn) -> dict | None:
    plan = get_meta(conn, KEY)
    if not plan:
        return None
    now = ranch_now(conn)
    end = plan.get("ended") or now
    i = plan["phase"]
    running = plan["state"] == "running"
    phase_start = plan.get("phase_started")
    phase_end = phase_start + PHASES[i][1] * D if running and phase_start is not None else None
    delivery_pending = running and phase_start is None
    since = plan.get("settled_at", end + 1 if running or "config_version" in plan else plan["started"])
    exposure = plan.get("exposure_at", end + 1 if running or "config_version" in plan else since + D)
    warns = {r["collar_id"]: int(r["n"]) for r in conn.execute(
        "SELECT collar_id, sum(warnings) AS n FROM report WHERE time >= to_timestamp(%s) AND time <= to_timestamp(%s) "
        "GROUP BY collar_id", (since, end))}
    pulses = {r["collar_id"]: int(r["n"]) for r in conn.execute(
        "SELECT collar_id, count(*) AS n FROM event WHERE name='PULSE' AND time >= to_timestamp(%s) "
        "AND time <= to_timestamp(%s) GROUP BY collar_id", (exposure, end))}
    # Warnings since full cues began: only those could end in a pulse. A report's warnings are a counter difference
    # since her previous report, so they count here only when that previous report was already after the switch
    # (Codex #75): one spanning the switch mixes sound-only warnings in, and is shown apart as uncertain.
    cued, unsure = {}, {}
    for r in conn.execute(
            "SELECT collar_id, sum(warnings) FILTER (WHERE prev >= to_timestamp(%(x)s)) AS n, "
            " sum(warnings) FILTER (WHERE prev IS NULL OR prev < to_timestamp(%(x)s)) AS u FROM ("
            " SELECT collar_id, time, warnings, lag(time) OVER (PARTITION BY collar_id ORDER BY time) AS prev "
            " FROM report WHERE time > to_timestamp(%(x)s) - interval '1 day' AND time <= to_timestamp(%(e)s)) r "
            "WHERE time > to_timestamp(%(x)s) GROUP BY collar_id", {"x": exposure, "e": end}):
        cued[r["collar_id"]], unsure[r["collar_id"]] = int(r["n"] or 0), int(r["u"] or 0)
    roster = _roster(conn, plan)
    cows = []
    for c in roster:
        w, p = warns.get(c["id"], 0), pulses.get(c["id"], 0)
        cows.append({"id": c["id"], "name": c["name"], "warnings": w, "pulses": p, "cue_warnings": cued.get(c["id"], 0),
                     "cue_warnings_unsure": unsure.get(c["id"], 0), "heard": w > 0, "felt": p > 0})
    return {**plan, "now": now, "phase": i, "phase_end": phase_end,
            "phases": [{"name": n, "days": d, "what": what} for n, d, what in PHASES],
            "ends": end if not running else None,
            "delivery_pending": delivery_pending, "pending_collars": _pending_collars(conn, plan, roster) if delivery_pending else [],
            "total": len(cows), "heard": sum(c["heard"] for c in cows), "felt": sum(c["felt"] for c in cows),
            "cows": cows}
