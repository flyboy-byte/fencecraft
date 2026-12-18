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
