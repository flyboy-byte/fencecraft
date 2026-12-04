"""Move system v7, the push fence (sim/docs/guided-move.md "Move system v7: the plan"; owner 2026-12-02). The next
version of the guided move, behind the move's "guide_version" until its gate passes (decision #107).

v6 stops the back line behind the rearmost cow. v7 steps for the herd: the line goes where no more than a couple of
cows are likely to be left behind it, and each of those gets a closing fence of her own, from the whole opened ground,
which follows the v6 rule for her alone (never past her worst predicted position). When she is clear of the herd's
line she rejoins the herd's fence. So one cow standing still no longer stops the move.

"Likely" is two voices per cow: her trend (guide.trends) and the cow model run forward on collar reports
(forecast.py), less a little for a cow who has often lagged before.

Nothing here cues a cow or sends her anywhere (#97): it only chooses fences. The collar's pulse rules are unchanged.
"""
from __future__ import annotations

import math

from . import alerts, forecast, guide
from .db import get_meta, set_meta
from .ingest import when

STEP_SHARE = 0.9          # share of the herd expected ahead of the new line
PRESS_MAX_PER_STEP = 2    # and never more than this many newly left behind at one step
LAG_HISTORY_M = 30.0      # a cow who always lagged is projected this much further back
NEAR_WATER_M = 30.0
HISTORY_KEY = "guide_history"  # {collar: [steps she was left behind, steps]}


def room_behind(herd: int, behind: int) -> int:
    """NOT USED (reverted 2026-12-04, see step()). How many more cows the next step may leave behind: at most
    PRESS_MAX_PER_STEP at once, and never more than the
    STEP_SHARE rule's share of the herd behind in all. The v7 trial with the trough at the front (2026-12-04) had no
    total cap: cows behind piled up to 8 of 30, and they drew the extra cues and pulses, and the 17-minute loose cow,
    that failed the gate."""
    share = max(1, int((1 - STEP_SHARE) * herd + 1e-9))  # (1 - 0.9) * 30 is 2.9999...: without this, 2
    return max(0, min(share, PRESS_MAX_PER_STEP, share - behind))


def dry_minutes(conn, cows: list[dict], now: int, water_xy: list[tuple], to) -> dict:
    """Minutes since each cow was last seen near water, from her own fixes (a day back; a day if never)."""
    out = {c["id"]: 24 * 60 for c in cows}
    if not water_xy:
        return out
    rows = conn.execute(
        "SELECT collar_id, extract(epoch FROM time)::bigint AS t, ST_X(geom) AS lon, ST_Y(geom) AS lat FROM report "
        "WHERE geom IS NOT NULL AND time > %s AND collar_id = ANY(%s)",
        (when(now - 86400), [c["id"] for c in cows])).fetchall()
    for r in rows:
        x, y = to((r["lon"], r["lat"]))
        if any(math.hypot(x - wx, y - wy) <= NEAR_WATER_M for wx, wy in water_xy):
            out[r["collar_id"]] = min(out[r["collar_id"]], (now - r["t"]) / 60)
    return out


def project(conn, plan: dict, cows: list[dict], trend: dict, now: int, interval: int) -> dict:
    """{cow: her likely position along the axis when the next fence lands}."""
    to, _ = guide._frame(*plan["origin"])
    w = guide.way(plan)
    water = [tuple(p) for p in plan.get("waters_xy", [])]
    dry = dry_minutes(conn, cows, now, water, to)
    seen = [{"id": c["id"], "x": to((c["lon"], c["lat"]))[0], "y": to((c["lon"], c["lat"]))[1],
             "vx": trend[c["id"]][2], "vy": trend[c["id"]][3], "dry_min": dry[c["id"]]} for c in cows]
    area = [to(p) for p in plan["opened_rings"][0]]
    runs = forecast.forecast(seen, area, water, interval, now, plan["origin"][1], plan["origin"][0])
    history = get_meta(conn, HISTORY_KEY) or {}
    out = {}
    for c in cows:
        x, v = trend[c["id"]][:2]
        guesses = [x + v * (now - c["last_fix"] + interval)]
        guesses += [w.along(px, py) for px, py in runs.get(c["id"], [])]
        lagged, steps = history.get(str(c["id"]), [0, 0])
        out[c["id"]] = sum(guesses) / len(guesses) - (LAG_HISTORY_M * lagged / steps if steps else 0.0)
    return out


def herd_line(ahead: list[float], zone: float, dest_m: float) -> float:
    """The furthest the line can go: all but the allowed few are projected beyond its warning zone and v6's margin
    (guide.BACK_MARGIN_M: a report is up to an interval old and the fence lands a report later). Without the margin
    (v7 until 2026-12-04) a cow a few metres inside counted as held, and one that drifted back before the fence reached
    her was outside it with no fence of her own (front-water trial, seed 1, 148 min loose)."""
    n = len(ahead)
    allowed = min(int((1 - STEP_SHARE) * n + 1e-9), PRESS_MAX_PER_STEP)
    return min(sorted(ahead)[allowed] - zone - guide.BACK_MARGIN_M, dest_m)


def worst(c: dict, trend: dict, now: int, interval: int) -> float:
    """v6's rule for one cow: how far back along the axis she could be when a fence reaches her."""
    x, v = trend[c["id"]][:2]
    age = now - c["last_fix"]
    return x + min(v, 0.0) * (age + interval) - guide.SPREAD_MPS * max(0, age - interval - 60)


def step(conn, plan: dict, now: int, cows: list[dict], trend: dict, interval: int, zone: float,
         most_across: bool) -> dict:
    """What to send now: {"herd": rings or None, "back_m", "final", "own": {cow: rings}, "rejoin": [cow], "reason"}."""
    lagging = plan.setdefault("lagging", {})  # {str(cow): {"line": m, "since": t, "sent": t}}
    by_id = {c["id"]: c for c in cows}
    out = {"herd": None, "back_m": plan["back_m"], "final": False, "own": {}, "rejoin": [], "reason": None}
    to, back = guide._frame(*plan["origin"])
    with_herd = [c for c in cows if str(c["id"]) not in lagging]
    ahead = project(conn, plan, with_herd, trend, now, interval) if with_herd else {}
    target = herd_line(list(ahead.values()), zone, plan["dest_m"]) if ahead else plan["dest_m"]
    # The old water stays inside until 9 in 10 are across, as in v6. The sheet's relaxation ("most drank lately") was
    # tried 2026-12-02: the line passed the trough, cows came back thirsty hours later and ended up outside.
    if plan.get("water_m") is not None and not most_across:
        target = min(target, plan["water_m"] - zone - guide.BACK_MARGIN_M)
    left = []
    final = target >= plan["dest_m"] - 1
    if final or target - plan["back_m"] >= guide.MIN_STEP_M:
        rings = plan["destination"] if final else guide._cut(plan, target)
        if rings is None:
            out["reason"] = "Waiting: this step would disconnect the ground or the route to the new paddock."
        else:
            # Whoever the new fence wouldn't safely hold is left behind it, with a fence of her own.
            left = [c for c in with_herd  # held means held with v6's margin, not just inside
                    if not guide._contains(rings, [c], trend, now, interval, to, back, margin=guide.BACK_MARGIN_M,
                                           previous=plan["opened_rings"])]
            # The per-step limit only. A cap on cows behind in all (room_behind) was tried 2026-12-04 and reverted: it
            # stopped the pile-up but the rerun had a herd fence switch on with two cows outside it and no fence of
            # their own (148 min loose, seed 1; guided-move.md). Kept for the next design pass, not used.
            allowed = max(1, min(int((1 - STEP_SHARE) * len(cows) + 1e-9), PRESS_MAX_PER_STEP))
            if len(left) > allowed:
                out["reason"] = (f"Waiting: {len(left)} cows would be left behind the next fence"
                                 + (f" ({len(lagging)} already are)." if lagging else "."))
                left = []
            else:
                out.update(herd=rings, back_m=target, final=final)
    else:
        out["reason"] = "Waiting for the herd to walk on."
    for c in left:
        lagging[str(c["id"])] = {"line": plan["start_m"], "since": now, "sent": 0}
    line_now = out["back_m"]
    for key, lag in list(lagging.items()):
        c = by_id.get(int(key))
        if c is None:  # retired or taken off the fence mid-move
            del lagging[key]
            continue
        if c["id"] not in trend:
            continue
        safe_line = worst(c, trend, now, interval) - guide.BACK_MARGIN_M - zone
        herd_rings = out["herd"] or plan.get("herd_rings") or plan["opened_rings"]
        if safe_line >= line_now and guide._contains(herd_rings, [c], trend, now, interval, to, back,
                                                     margin=guide.BACK_MARGIN_M, previous=plan["opened_rings"]):
            del lagging[key]
            out["rejoin"].append(c["id"])
            continue
        line = max(lag["line"], min(safe_line, line_now))
        gained = line - lag["line"] >= guide.MIN_STEP_M and now - lag["sent"] >= 2 * interval
        if lag["sent"] and not gained and not out["herd"]:  # a new herd fence ends own fences: send hers again
            continue
        if not lag["sent"] or gained:
            rings = guide._cut(plan, line) if line > plan["start_m"] + 1 else plan["opened_rings"]
            if rings and guide._contains(rings, [c], trend, now, interval, to, back, previous=lag.get("rings")):
                lag.update(line=line, sent=now, rings=rings)
        out["own"][c["id"]] = lag.get("rings") or plan["opened_rings"]
    if out["herd"] and not final:
        history = get_meta(conn, HISTORY_KEY) or {}
        for c in cows:
            lagged, steps = history.get(str(c["id"]), [0, 0])
            history[str(c["id"])] = [lagged + (str(c["id"]) in lagging), steps + 1]
        set_meta(conn, HISTORY_KEY, history)
    if lagging and now - min(v["since"] for v in lagging.values()) > guide.STALL_S:
        alerts.raise_alert(conn, "move_waiting", f"Move to {plan['name']}: {len(lagging)} cow(s) still behind after "
                           f"{guide.STALL_S // 3600} h. Have a look.", t=now)
        plan["guide_alert"] = True
    return out
