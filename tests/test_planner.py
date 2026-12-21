from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from shapely.geometry import Polygon
from shapely.ops import unary_union

from engine import fences, planner

OUTLINE = [[-107, 34], [-106.992, 34], [-106.992, 34.008], [-107, 34.008]]
ROW = dict(id=1, name="South", rings=[OUTLINE], zone_width_m=15)
WATER = [dict(lon=-106.999 + i * .002, lat=34.001 + i * .002) for i in range(4)]
BODY = planner.PlanIn(days=3, rest=8)


def test_equal_area_complete_and_repeatable():
    result = planner.preview(ROW, BODY, WATER, 10, None)
    assert result == planner.preview(ROW, BODY, WATER, 10, None)
    assert len(result["drafts"]) == 2, result
    for draft in result["drafts"]:
        assert not draft["dry"] and draft["rest"] == 9
        shapes = [Polygon(c["rings"][0]) for c in draft["cells"]]
        assert len(shapes) == 4
        assert unary_union(shapes).equals(Polygon(OUTLINE))
        assert max(p.area for p in shapes) / min(p.area for p in shapes) < 1.001


def test_l_shape_and_hole():
    ring = OUTLINE[:2] + [[-106.992, 34.003], [-106.996, 34.003], [-106.996, 34.008], OUTLINE[-1]]
    hole = [[-106.9997, 34.001], [-106.999, 34.001], [-106.999, 34.002], [-106.9997, 34.002]]
    result = planner.preview(ROW | dict(rings=[ring, hole]), BODY, WATER[:1], 10, None)
    assert result["drafts"], result
    for draft in result["drafts"]:
        assert draft["dry"]
        parts = [Polygon(c["rings"][0], c["rings"][1:]) for c in draft["cells"]]
        assert unary_union(parts).symmetric_difference(Polygon(ring, [hole])).area < 1e-12


def test_no_implicit_write_and_recheck(monkeypatch):
    conn = Mock()
    water = list(WATER)
    monkeypatch.setattr(planner.marks, "waters", lambda _: water)
    monkeypatch.setattr(planner.marks, "land", lambda _: None)
    monkeypatch.setattr(planner.paddocks, "get", lambda *_: ROW)
    monkeypatch.setattr(fences, "audio_scale", lambda _: 10)
    add = Mock(side_effect=[dict(id=i) for i in range(5, 9)])
    monkeypatch.setattr(planner.paddocks, "add", add)
    key = planner.plan(conn, 1, BODY)["drafts"][0]["key"]
    approval = BODY.model_copy(update={"approve": key})
    water.clear()
    with pytest.raises(HTTPException) as e:
        planner.plan(conn, 1, approval)
    assert e.value.status_code == 409
    dry = planner.plan(conn, 1, BODY)["drafts"][0]
    with pytest.raises(fences.Invalid):
        planner.plan(conn, 1, BODY.model_copy(update={"approve": dry["key"]}))
    add.assert_not_called()
    water.extend(WATER)
    assert planner.plan(conn, 1, approval) == dict(loop=False, steps=[dict(paddock_id=i, days=3) for i in range(5, 9)])
    assert all(not c.args[1].herd_fence for c in add.call_args_list)


def test_too_many_or_too_narrow():
    with pytest.raises(fences.Invalid):
        planner.preview(ROW, planner.PlanIn(days=1, rest=365), [], 10, None)
    result = planner.preview(ROW | dict(zone_width_m=50), planner.PlanIn(days=1, rest=18), [], 10, None)
    assert not result["drafts"] and len(result["problems"]) == 2


def test_preview_and_approval_in_one_transaction(fresh_db):
    from fastapi.testclient import TestClient
    from engine.api import create_app
    from engine.config import Settings
    from test_engine import login
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token-123", tick_s=3600)
    with TestClient(create_app(settings)) as client:
        headers = login(client)

        def post(route, body):
            return client.post("/api/" + route, json=body, headers=headers)

        pid = post("paddocks", dict(name="South", inclusion=OUTLINE)).json()["id"]
        for mark in WATER:
            assert post("marks", dict(kind="water", **mark)).status_code == 201
        url = f"paddocks/{pid}/plan"
        args = dict(days=3, rest=8)
        draft = post(url, args).json()["drafts"][0]
        assert len(client.get("/api/state", headers=headers).json()["paddocks"]) == 1
        args["approve"] = draft["key"]
        steps = post(url, args).json()["steps"]
        assert len(steps) == 4
        assert post(url, args).status_code == 422
        ranch = client.get("/api/state", headers=headers).json()
        assert len(ranch["paddocks"]) == 5
        assert not ranch["rotation"] and not ranch["fence"]


def test_wedges_round_one_trough_all_reach_the_water():
    """With one trough in the middle, strips leave most paddocks dry; wedges round it give every paddock the water."""
    trough = [dict(lon=-106.996, lat=34.004)]
    result = planner.preview(ROW, BODY, trough, 10, None)
    wedge = result["drafts"][0]
    assert wedge["label"] == "Around the water" and not wedge["dry"] and not wedge["warnings"], result
    shapes = [Polygon(c["rings"][0]) for c in wedge["cells"]]
    assert len(shapes) == 4
    assert unary_union(shapes).symmetric_difference(Polygon(OUTLINE)).area / Polygon(OUTLINE).area < 1e-3
    sizes = sorted(p.area for p in shapes)
    assert sizes[-1] / sizes[0] < 1.05  # equal grazing, the shared hub counted in each
    assert all(d["dry"] for d in result["drafts"][1:])
    assert result == planner.preview(ROW, BODY, trough, 10, None)  # the approval key repeats
