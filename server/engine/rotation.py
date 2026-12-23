"""Rotation plan (#100, owner 2026-12-01): a list of saved paddocks with days in each. When the herd has had its days
in one, the engine starts a guided Move herd to the next (owner 2026-12-04; it closes in behind the herd). With "loop" it starts again
at the top. The cows still walk on their own (#97): the plan only decides when the enclosure changes.

The clock for a step starts when the herd is in that paddock (its fence came from it), not when the move began, so a
slow move doesn't eat a paddock's days. Where two paddocks don't touch, the move needs a lane: the plan uses the lane
last used between those two (remembered by moves.start); without one it waits and says so (an alert), and carries on
once someone moves the herd there by hand.

One plan per ranch, in the ranch's `meta`. PROPOSED (Claude) shape; the owner asked for a rotation plan."""
from __future__ import annotations

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import alerts, fences, marks, moves, paddocks
from .db import get_meta, ranch_now, set_meta

KEY = "rotation"
# A rotation's moves are guided (owner, 2026-12-04): the fence closes in behind the herd, so a herd that doesn't wander
# over on its own isn't waited on for days, as open moves were on the live ranch. Nothing pulls a cow anywhere (#97).
MOVE_MODE = "guide"
D = 86400


class StepIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paddock_id: int
    days: float = Field(ge=0.25, le=365)


class RotationIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    steps: list[StepIn] = Field(min_length=1, max_length=50)
    loop: bool = False
    accept_warnings: bool = False


def _pairs(conn, ids: list[int], loop: bool) -> list[tuple[int, int, str]]:
    """Each change of paddock the plan makes, as (from, to, which step), starting with the walk from where the herd is
    now to step 1 (Codex #77: that one was only found after the plan had started)."""
    here = paddocks.herd_in(conn, ranch_now(conn))
    first = [(here, ids[0], "step 1 (from where the herd is now)")] if here is not None and here != ids[0] else []
    later = list(zip(ids, ids[1:])) + ([(ids[-1], ids[0])] if loop and len(ids) > 1 and ids[-1] != ids[0] else [])
    return first + [(a, b, f"step {k + 2 if k + 1 < len(ids) else 1}") for k, (a, b) in enumerate(later)]


def missing_lanes(conn, body: RotationIn) -> list[list[int]]:
    """O17: the [from, to] paddock pairs in the plan that neither touch nor have a saved lane (the app offers to draw one)."""
    rows = {r["id"]: r for r in conn.execute("SELECT id, rings FROM paddock").fetchall()}
    lanes = get_meta(conn, moves.LANES_KEY) or {}
    ids = [s.paddock_id for s in body.steps]
    pairs = _pairs(conn, ids, body.loop)
    out = []
    for a, b, _ in pairs:
        try:
            moves.join(rows[a]["rings"], rows[b]["rings"], lanes.get(f"{a}>{b}"))
        except fences.Invalid:
            if [a, b] not in out and [b, a] not in out:  # one lane serves both ways (moves.save_lane)
                out.append([a, b])
    return out


def preflight(conn, body: RotationIn) -> list[str]:
    """F12: what would stop a step later, said when the plan is saved. Each change of paddock (and last -> first when
    it loops) needs the two to touch or a saved lane, and water inside the new one. The same checks still run at
    each step; this only says it up front."""
    from shapely.geometry import Point  # noqa: PLC0415 (only the preflight needs shapes here)
    rows = {r["id"]: r for r in conn.execute("SELECT id, name, rings FROM paddock").fetchall()}
    lanes, water = get_meta(conn, moves.LANES_KEY) or {}, marks.waters(conn)
    ids = [s.paddock_id for s in body.steps]
    pairs = _pairs(conn, ids, body.loop)
    out, dry = [], set()
    for a, b, step in pairs:
        try:
            moves.join(rows[a]["rings"], rows[b]["rings"], lanes.get(f"{a}>{b}"))
        except fences.Invalid:
            out.append(f"{step}: {rows[a]['name']} and {rows[b]['name']} don't touch and no lane is saved between them, "
                       "so the plan will stop there until you draw a lane for it (or move the herd by hand)")
        if b not in dry:
            local, area = moves._shape(rows[b]["rings"])
            if not any(area.covers(Point(local.frame().to_local(w["lat"] * 1e7, w["lon"] * 1e7))) for w in water):
                dry.add(b)
                out.append(f"{step}: no water marked in {rows[b]['name']}, so the plan won't move the herd there on its own")
    return out


def current(conn) -> dict | None:
    return get_meta(conn, KEY)


def status(conn) -> dict | None:
    """The plan for the app, with each step's planned in/out dates (later ones assume moves take no time)."""
    plan = current(conn)
    if not plan:
        return None
    now = ranch_now(conn)
    names = {p["id"]: p["name"] for p in conn.execute("SELECT id, name FROM paddock").fetchall()}
    steps, t = [], None
    for k, st in enumerate(plan["steps"]):
        if k < plan["i"]:
            steps.append({**st, "name": names.get(st["paddock_id"], "deleted paddock"), "done": True})
            continue
        if k == plan["i"]:
            t_in = plan.get("arrived_at")
            t = (t_in if t_in is not None else now) + st["days"] * D
            steps.append({**st, "name": names.get(st["paddock_id"], "deleted paddock"), "in": t_in, "out": t,
                          "now": True})
        else:
            steps.append({**st, "name": names.get(st["paddock_id"], "deleted paddock"), "in": t,
                          "out": t + st["days"] * D})
            t += st["days"] * D
    return {**{k: plan[k] for k in ("loop", "i", "state", "reason", "started")}, "steps": steps, "ranch_time": now}


def start(conn, body: RotationIn) -> dict:
    moves.lock(conn)
    fences.refuse_held(conn)
    known = {r["id"] for r in conn.execute("SELECT id FROM paddock WHERE NOT archived").fetchall()}
    if any(s.paddock_id not in known for s in body.steps):
        raise HTTPException(404, "a paddock in the plan is missing or archived")
    if any(a.paddock_id == b.paddock_id for a, b in zip(body.steps, body.steps[1:])):
        raise fences.Invalid(["the same paddock twice in a row: join them into one step"])
    warnings = preflight(conn, body)
    if warnings and not body.accept_warnings:
        return {"needs_confirmation": warnings, "needs_lane": missing_lanes(conn, body)}
    plan = {"steps": [s.model_dump() for s in body.steps], "loop": body.loop, "i": 0, "arrived_at": None,
            "state": "running", "reason": None, "started": ranch_now(conn)}
    set_meta(conn, KEY, plan)
    advance(conn)
    return status(conn)


def stop(conn) -> dict | None:
    moves.lock(conn)  # advance() holds the same lock, so a stop can't be written over (audit 2026-12-02 #5)
    plan = current(conn)
    if plan and plan["state"] != "stopped":
        plan.update(state="stopped", reason="Stopped by hand.")
        set_meta(conn, KEY, plan)
        alerts.clear(conn, "rotation_waiting")
    return status(conn)


def step_name(conn, step: dict) -> str:
    row = conn.execute("SELECT name FROM paddock WHERE id=%s", (step["paddock_id"],)).fetchone()
    return row["name"] if row else "the next paddock"


def _wait(conn, plan: dict, reason: str):
    if plan.get("reason") != reason:
        plan["reason"] = reason
        if not alerts.raise_alert(conn, "rotation_waiting", f"Rotation: {reason}"):
            conn.execute("UPDATE alert SET message=%s WHERE type='rotation_waiting' AND cleared_at IS NULL",
                         (f"Rotation: {reason}",))


def advance(conn):
    """Called with the ranch's other jobs, after moves.advance."""
    plan = current(conn)
    if not plan or plan["state"] != "running":
        return
    moves.lock(conn)
    plan = current(conn)  # read again under the lock: a stop may have just landed
    if not plan or plan["state"] != "running":
        return
    before = dict(plan)
    now = ranch_now(conn)
    step = plan["steps"][plan["i"]]
    here = paddocks.herd_in(conn, now)
    move = moves.running(conn)
    if (move and move.get("paddock_id") == step["paddock_id"]
            and plan["arrived_at"] is not None and plan["arrived_at"] >= move["started"]):
        plan.update(arrived_at=None, moving=True)
    last = moves.status(conn) if plan.get("moving") and not move else None
    cancelled = last and last["state"] == "cancelled" and last.get("paddock_id") == step["paddock_id"]
    # O18 (2026-12-04): the herd was moved by hand during a stay. Into the plan's next paddock: carry on from there.
    # Anywhere else: pause and say so. Before this the plan kept "running" and never moved on (it waits for the herd
    # to be in its paddock).
    if plan["arrived_at"] is not None and not move and not plan.get("moving") and here != step["paddock_id"]:
        nxt = plan["i"] + 1
        if nxt >= len(plan["steps"]) and plan["loop"]:
            nxt = 0
        if nxt < len(plan["steps"]) and here == plan["steps"][nxt]["paddock_id"]:
            plan.update(i=nxt, arrived_at=now, moving=False, reason=None)
            alerts.clear(conn, "rotation_waiting")
        else:
            where = conn.execute("SELECT name FROM paddock WHERE id=%s", (here,)).fetchone() if here else None
            plan.update(state="paused", arrived_at=None, moving=False)
            _wait(conn, plan, f"the herd was moved by hand to {where['name'] if where else 'a fence drawn on the map'} "
                              f"during its stay in {step_name(conn, step)}. Start the plan again when ready.")
        set_meta(conn, KEY, plan)
        return
    # A guided move sends the destination herd fence before collars report running it.
    if here == step["paddock_id"] and not move and not cancelled:
        if plan["arrived_at"] is None:
            plan.update(arrived_at=now, moving=False)
            plan["reason"] = None
            alerts.clear(conn, "rotation_waiting")
        if now >= plan["arrived_at"] + step["days"] * D:
            nxt = plan["i"] + 1
            if nxt >= len(plan["steps"]):
                if not plan["loop"]:
                    plan.update(state="complete", reason="Every paddock in the plan has had its days.")
                    set_meta(conn, KEY, plan)
                    return
                nxt = 0
            plan.update(i=nxt, arrived_at=None)
            step = plan["steps"][nxt]
    if plan["arrived_at"] is None and (here != step["paddock_id"] or cancelled) and not move:
        if plan.get("moving"):  # the move this plan started ended without the herd in the paddock
            plan["moving"] = False
            last = last or {}
            plan.update(state="paused")
            _wait(conn, plan, f"the move to {step_name(conn, step)} ended ({last.get('state', 'stopped')}"
                              f"{': ' + last['reason'] if last.get('reason') else ''}). Start the plan again when ready.")
            set_meta(conn, KEY, plan)
            return
        if now < plan.get("retry_at", 0):
            return
        lane = (get_meta(conn, moves.LANES_KEY) or {}).get(f"{here}>{step['paddock_id']}")
        try:
            # Warnings such as "would start in the warning zone" are accepted; no water is not: the plan never shuts
            # the herd away from water on its own (audit 2026-12-01: a 3-step plan walked into a dry paddock silently).
            out = moves.start(conn, moves.MoveIn(paddock_id=step["paddock_id"], lane=lane, mode=MOVE_MODE))
            dry = [w for w in out.get("needs_confirmation", []) if w.startswith("no water")]
            if dry:
                plan["retry_at"] = now + 600
                _wait(conn, plan, f"{step_name(conn, step)} has no water marked inside, so the plan won't move the herd "
                                  "there on its own. Mark its water on the map, or move them by hand.")
                if plan != before:
                    set_meta(conn, KEY, plan)
                return
            if "needs_confirmation" in out:
                moves.start(conn, moves.MoveIn(paddock_id=step["paddock_id"], lane=lane, mode=MOVE_MODE,
                                               accept_warnings=True))
            plan.update(reason=None, moving=True)
            alerts.clear(conn, "rotation_waiting")
        except (fences.Invalid, HTTPException) as e:
            text = "; ".join(getattr(e, "errors", None) or [str(getattr(e, "detail", e))])
            plan["retry_at"] = now + 600
            _wait(conn, plan, f"can't start the move to {step_name(conn, step)} ({text}). "
                              "Move the herd there by hand and the plan carries on.")
    if plan != before:
        set_meta(conn, KEY, plan)
