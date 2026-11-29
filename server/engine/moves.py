"""Staged sandbox fence moves. The runner offers one fence to the radio at a time."""
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from opcodec import Config

from . import fences
from .db import get_meta, ranch_now, set_meta

KEY = "staged_move"


class Stage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=1, le=65535)
    hold_s: int = Field(default=3600, ge=0, le=7 * 86400)


class StagedMove(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stages: list[Stage] = Field(min_length=2, max_length=6)


def latest(conn):
    return conn.execute("SELECT version, active_from FROM fence ORDER BY seq DESC LIMIT 1").fetchone()


def lock(conn):
    # Serialize with fence creation so an operator edit never races a staged publication.
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (0x4F51,))


def create(conn, body: StagedMove):
    lock(conn)
    old = get_meta(conn, KEY)
    if old and old["state"] == "running":
        raise HTTPException(409, "stop the current move first")
    current = latest(conn)
    if current and current["active_from"] > ranch_now(conn):
        raise HTTPException(409, "wait for the scheduled fence to activate first")
    stages = []
    for request in body.stages:
        row = conn.execute("SELECT name, rings, zone_width_m FROM fence WHERE version=%s", (request.version,)).fetchone()
        if row is None:
            raise HTTPException(422, f"saved fence {request.version} is unavailable")
        stages.append({**row, **request.model_dump()})
    if any(a["version"] == b["version"] for a, b in zip(stages, stages[1:])):
        raise HTTPException(422, "choose different fences for consecutive stages")
    plan = {"state": "running", "index": 0, "stages": stages, "expected": current["version"] if current else None,
            "issued": None, "reason": None}
    set_meta(conn, KEY, plan)
    return plan


def stop(conn):
    lock(conn)
    plan = get_meta(conn, KEY)
    if not plan:
        raise HTTPException(404, "no staged move")
    if plan["state"] == "running":
        plan["state"] = "stopped"
        plan["reason"] = ("Later stages stopped. The issued fence stays scheduled."
                          if plan["issued"] else "Stopped before a stage was sent.")
        set_meta(conn, KEY, plan)
    return plan


def advance(conn):
    plan = get_meta(conn, KEY)
    if not plan or plan["state"] != "running":
        return
    lock(conn)
    plan = get_meta(conn, KEY)
    if not plan or plan["state"] != "running":
        return

    now = ranch_now(conn)
    current = latest(conn)
    current_version = current["version"] if current else None
    previous = plan["reason"]
    if current_version != plan["expected"]:
        plan.update(state="stopped", reason="A different fence was sent. Later stages stopped.")
    else:
        issued = plan["issued"]
        if issued is not None:
            timing_changed = False
            delivery = fences.delivery_counts(conn, issued["version"])
            waiting = delivery["target"] - delivery["running"]
            if now < issued["activate_at"]:
                plan["reason"] = "Waiting for the scheduled switch."
            elif delivery["target"] == 0 or waiting:
                if issued.get("confirmed_at") is not None:
                    issued.update(confirmed_at=None, eligible_at=None)
                    timing_changed = True
                plan["reason"] = ("No active collars to confirm the switch." if not delivery["target"] else
                                  f"Waiting for {waiting} {'collar' if waiting == 1 else 'collars'} to confirm activation.")
            else:
                if issued.get("confirmed_at") is None:
                    issued.update(confirmed_at=now, eligible_at=now + plan["stages"][plan["index"]]["hold_s"])
                    timing_changed = True
                if now < issued["eligible_at"]:
                    plan["reason"] = "Holding this paddock until the stage time is up."
                else:
                    plan["index"] += 1
                    plan["issued"] = None
                    if plan["index"] == len(plan["stages"]):
                        plan.update(state="complete", reason=None)
                        set_meta(conn, KEY, plan)
                        return
                    issued = None
            if issued is not None:
                if timing_changed or plan["reason"] != previous:
                    set_meta(conn, KEY, plan)
                return
        if not conn.execute("SELECT 1 FROM collar WHERE NOT retired LIMIT 1").fetchone():
            plan["reason"] = "Waiting for the first collar report."
        else:
            stage = plan["stages"][plan["index"]]
            cfg = fences.current_config(conn)
            interval = cfg["settings"]["report_interval_min"] if cfg else Config(1).report_interval_min
            activate = now + 2 * interval * 60
            try:
                sent = fences.create(conn, stage["rings"][0], stage["rings"][1:], stage["zone_width_m"],
                                     activate, 0, stage["name"] or f"Stage {plan['index'] + 1}", True)
            except fences.Invalid as error:
                plan.update(state="stopped", reason=str(error))
            else:
                plan["issued"] = {"version": sent["version"], "activate_at": activate,
                                  "confirmed_at": None, "eligible_at": None, "warnings": sent["warnings"]}
                plan["expected"] = sent["version"]
                plan["reason"] = "Waiting for the scheduled switch."
    if plan["reason"] != previous or plan["issued"] is not None or plan["state"] != "running":
        set_meta(conn, KEY, plan)
