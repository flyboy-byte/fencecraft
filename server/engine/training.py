"""Training week (PLAN B1; Monil-rancher audit 2026-12-01 §1.3): a new herd learns the virtual fence in three phases,
and the app answers "has every cow met the sound and the pulse?".

Phases follow Monil's documented week (adapt 1 d, exposure 2 d, control 4 d), done in a small paddock with a physical
fence behind the virtual one:
- settle (1 d): collars on, **sound only** (the collar's training setting): they hear the tone at the line, no pulse.
- exposure (2 d): full cues: each cow should hear the sound and then feel a pulse at least once.
- control (4 d): full cues; pulses should fall as they learn to turn on the sound.
Done after the week. The phases change the ranch's collar settings (training on, then off) through the normal config
path, so the collars get them like any setting. The firmware's hard limits are untouched (pulse never sent by air).
Per cow, from what collars report since the start: warnings (`report.warnings`) and PULSE events.
"""
from __future__ import annotations

from .db import get_meta, ranch_now, set_meta
from . import fences

KEY = "training"
D = 86400
PHASES = [("settle", 1, "Sound only: collars on, the fence plays its tone but never pulses"),
          ("exposure", 2, "Full cues: each cow should meet the sound and the pulse"),
          ("control", 4, "Full cues: pulses should fall as they turn back on the sound")]


def _settings(conn) -> dict:
    cfg = fences.current_config(conn)
    if cfg:
        return dict(cfg["settings"])
    from opcodec import Config
    c = Config(1)
    return {k: getattr(c, k) for k in ("audio_scale_s", "level", "training", "report_interval_min", "fix_interval_min")}


def _set_training(conn, on: bool):
    s = _settings(conn)
    if bool(s.get("training")) != on:
        fences.set_config(conn, {**s, "training": on})


def phase_at(plan: dict, now: int) -> tuple[int, int | None]:
    """(index of the phase at `now`, when it ends); index len(PHASES) once the week is over."""
    t = plan["started"]
    for i, (_, days, _) in enumerate(PHASES):
        t += days * D
        if now < t:
            return i, t
    return len(PHASES), None


def start(conn) -> dict:
    now = ranch_now(conn)
    if (cur := get_meta(conn, KEY)) and cur.get("state") == "running":
        return status(conn)
    set_meta(conn, KEY, {"state": "running", "started": now, "phase": 0, "was_training": bool(_settings(conn).get("training"))})
    _set_training(conn, True)
    return status(conn)


def stop(conn) -> dict:
    plan = get_meta(conn, KEY)
    if plan and plan.get("state") == "running":
        plan.update(state="stopped", ended=ranch_now(conn))
        set_meta(conn, KEY, plan)
        _set_training(conn, False)
    return status(conn)


def advance(conn):
    """The job: move to the next phase when its days are up (settings change once, at the boundary)."""
    plan = get_meta(conn, KEY)
    if not plan or plan.get("state") != "running":
        return
    now = ranch_now(conn)
    i, _ = phase_at(plan, now)
    if i == plan["phase"]:
        return
    if plan["phase"] == 0 and i >= 1:
        _set_training(conn, False)  # exposure: pulses allowed (within the firmware's limits)
    plan["phase"] = i
    if i >= len(PHASES):
        plan.update(state="done", ended=now)
    set_meta(conn, KEY, plan)


def status(conn) -> dict | None:
    plan = get_meta(conn, KEY)
    if not plan:
        return None
    now = ranch_now(conn)
    end = plan.get("ended") or now
    since = plan["started"]
    i, phase_end = phase_at(plan, now) if plan["state"] == "running" else (plan.get("phase", 0), None)
    exposure = since + PHASES[0][1] * D
    warns = {r["collar_id"]: int(r["n"]) for r in conn.execute(
        "SELECT collar_id, sum(warnings) AS n FROM report WHERE time >= to_timestamp(%s) AND time <= to_timestamp(%s) "
        "GROUP BY collar_id", (since, end))}
    pulses = {r["collar_id"]: int(r["n"]) for r in conn.execute(
        "SELECT collar_id, count(*) AS n FROM event WHERE name='PULSE' AND time >= to_timestamp(%s) "
        "AND time <= to_timestamp(%s) GROUP BY collar_id", (exposure, end))}
    cows = []
    for c in conn.execute("SELECT id, name FROM collar WHERE NOT retired AND fence_off_at IS NULL ORDER BY id"):
        w, p = warns.get(c["id"], 0), pulses.get(c["id"], 0)
        cows.append({"id": c["id"], "name": c["name"], "warnings": w, "pulses": p, "heard": w > 0, "felt": p > 0})
    return {**plan, "now": now, "phase": i, "phase_end": phase_end,
            "phases": [{"name": n, "days": d, "what": what} for n, d, what in PHASES],
            "ends": since + sum(d for _, d, _ in PHASES) * D,
            "total": len(cows), "heard": sum(c["heard"] for c in cows), "felt": sum(c["felt"] for c in cows),
            "cows": cows}
