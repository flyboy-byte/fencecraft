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
    assert {d["label"] for d in result["drafts"]} == {"West to east", "South to north", "Around the water"}
    for draft in (d for d in result["drafts"] if "hub" not in d):  # only strips are disjoint, wedges share a hub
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
    conn.execute.return_value.fetchall.return_value = []
    water = list(WATER)
    monkeypatch.setattr(planner.marks, "waters", lambda _: water)
    monkeypatch.setattr(planner.marks, "barriers", lambda _: [])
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


def test_preview_and_approval_in_one_transaction(fresh_db, monkeypatch):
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
        again = post(url, dict(days=3, rest=8)).json()
        assert "South 1" in again["save_problem"]
        assert post(url, args | dict(prefix="Spring")).status_code == 409
        spare = post(url, dict(days=3, rest=8, prefix="Spring")).json()
        assert "save_problem" not in spare
        assert spare["drafts"][0]["cells"][0]["name"] == "Spring 1"
        monkeypatch.setattr(planner.paddocks, "MAX_PADDOCKS", 8)
        full = post(url, dict(days=3, rest=8, prefix="Spring")).json()
        assert "Only 3 spaces" in full["save_problem"]
        assert post(url, dict(days=3, rest=8, prefix="Spring", approve=spare["drafts"][0]["key"])).status_code == 422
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


def test_default_eight_stays_expand_hub_and_reject_edge_water():
    body = planner.PlanIn(days=4, rest=28)
    central = dict(lon=-106.996, lat=34.004)
    edge = dict(lon=-106.99999, lat=34.004)
    draft = planner.preview(ROW, body, [central], 10, None)["drafts"][0]
    assert len(draft["cells"]) == 8 and not draft["dry"]
    assert draft["hub"]["radius_m"] > 35
    assert all(d["dry"] for d in planner.preview(ROW, BODY, [edge], 10, None)["drafts"])
    near = [dict(lon=-106.99999, lat=w["lat"]) for w in WATER]
    assert all(len(d["dry"]) == 4 for d in planner.preview(ROW, BODY, near, 10, None)["drafts"])
    assert planner.preview(ROW, body, [edge, central], 10, None) == planner.preview(ROW, body, [central, edge], 10, None)


def test_water_inside_warning_zone_of_keepout_does_not_count():
    hole = [[-106.997, 34.003], [-106.995, 34.003], [-106.995, 34.005], [-106.997, 34.005]]
    spec, _ = fences.check(OUTLINE, [hole], 15, 10)
    assert not planner._water_inside(spec, [[-106.9971, 34.004]])
    assert planner._water_inside(spec, [[-106.998, 34.004]])


def test_water_lane_stops_at_end_strips_and_excludes_shared_ground():
    water = [dict(lon=-106.996, lat=34.004)]
    body = planner.PlanIn(days=4, rest=8, lanes=True)
    result = planner.preview(ROW, body, water, 10, None)
    lanes = [d for d in result["drafts"] if "lane_width_m" in d]
    assert len(lanes) == 2, result["problems"]
    outline = Polygon(OUTLINE)
    for axis, label in enumerate(("West to east", "South to north")):
        draft = next(d for d in lanes if d["label"].startswith(label))
        assert not draft["dry"] and draft["lane_width_m"] == 140
        polygons = [Polygon(c["rings"][0], c["rings"][1:]) for c in draft["cells"]]
        common = Polygon(draft["shared"])
        assert outline.contains(common) and common.area <= 0.1 * outline.area
        assert common.bounds[axis] == pytest.approx(outline.bounds[axis] + .008 / 3, abs=1e-7)
        assert common.bounds[axis + 2] == pytest.approx(outline.bounds[axis + 2] - .008 / 3, abs=1e-7)
        assert all(p.buffer(1e-8).covers(common) for p in polygons)
        assert unary_union(polygons).symmetric_difference(outline).area < 1e-12
        assert all(abs(c["exclusive_acres"] + draft["shared_acres"] - c["acres"]) < .02 for c in draft["cells"])
    assert all("lane_width_m" not in d for d in planner.preview(ROW, BODY, water, 10, None)["drafts"])


def test_lane_reaches_off_centre_water_without_running_to_the_far_fence():
    from shapely.geometry import box
    area = box(0, 0, 900, 900)
    strips = list(planner.pieces(area, 3, 0))
    parts, lane = planner._lane_layout(area, strips, 0, (200, 400), 70)
    assert lane.bounds == pytest.approx((130, 330, 600, 470))
    assert all(part.covers(lane) for part in parts)
    # The trough could pass the ordinary water clearance check but leave no room for the lane.
    with pytest.raises(fences.Invalid):
        planner._lane_layout(area, strips, 0, (450, 50), 70)


def test_lanes_do_not_shrink_to_fit_or_clip_around_a_keepout():
    water = [dict(lon=-106.996, lat=34.004)]
    small = planner.preview(ROW, planner.PlanIn(days=4, rest=28, lanes=True), water, 10, None)
    assert not any("lane_width_m" in d for d in small["drafts"])
    assert any("140 m wide" in problem for problem in small["problems"])
    assert any(d.get("hub") and not d["dry"] for d in small["drafts"])
    # A keep-out in the lane, clear of the trough, disqualifies just that axis.
    hole = [[-106.9972, 34.0038], [-106.9969, 34.0038], [-106.9969, 34.0042], [-106.9972, 34.0042]]
    result = planner.preview(ROW | dict(rings=[OUTLINE, hole]), planner.PlanIn(days=4, rest=8, lanes=True),
                             water, 10, None)
    assert not any(d["label"] == "West to east with water lane" for d in result["drafts"])
    assert any(d["label"] == "South to north with water lane" for d in result["drafts"])


def test_physical_fence_blocks_stale_approval_and_allows_split_edge(monkeypatch):
    from engine import marks
    conn = Mock()
    conn.execute.return_value.fetchall.return_value = []
    meta = {}
    monkeypatch.setattr(marks, "get_meta", lambda _, k, default=None: meta.get(k, default))
    monkeypatch.setattr(marks, "set_meta", lambda _, k, v: meta.update({k: v}))
    monkeypatch.setattr(marks, "waters", lambda _: WATER)
    monkeypatch.setattr(planner.paddocks, "get", lambda *_: ROW)
    monkeypatch.setattr(fences, "audio_scale", lambda _: 10)
    add = Mock()
    monkeypatch.setattr(planner.paddocks, "add", add)
    key = planner.plan(conn, 1, BODY)["drafts"][0]["key"]
    line = [[-106.996, 34], [-106.996, 34.008]]
    barrier = marks.BarrierIn(name="Division", line=line)
    rows = marks.change_barrier(conn, add=barrier)
    assert planner.plan(conn, 1, BODY)["barriers"] == rows
    assert planner.plan(conn, 1, BODY)["drafts"] == []
    with pytest.raises(HTTPException) as err:
        planner.plan(conn, 1, BODY.model_copy(update={"approve": key}))
    assert err.value.status_code == 409
    add.assert_not_called()
    west = ROW | dict(rings=[[OUTLINE[0], *line, OUTLINE[-1]]])
    assert not planner.crossing_lines(west, rows)
    with pytest.raises(HTTPException):
        marks.change_barrier(conn, add=barrier)
    assert not marks.change_barrier(conn, remove=rows[0]["id"])
    assert planner.plan(conn, 1, BODY)["drafts"]
    with pytest.raises(ValueError):
        marks.BarrierIn(name="Short", line=[line[0], line[0]])


def test_physical_fence_roundtrip(fresh_db):
    from fastapi.testclient import TestClient
    from engine.api import create_app
    from engine.config import Settings
    from test_engine import login
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token-123", tick_s=3600)
    with TestClient(create_app(settings)) as client:
        headers = login(client)
        payload = dict(name="East", line=[OUTLINE[0], OUTLINE[2]])
        response = client.post("/api/barriers", json=payload, headers=headers)
        assert response.status_code == 201
        assert client.get("/api/state", headers=headers).json()["barriers"] == response.json()
        bid = response.json()[0]["id"]
        assert client.delete("/api/barriers/" + bid, headers=headers).json() == []

def test_barriers_are_owner_only_and_local_to_each_sandbox(fresh_db):
    from fastapi.testclient import TestClient
    from engine.api import create_app
    from engine.config import Settings

    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        public=True, sandbox=True, tick_s=3600)
    mine = {"X-Ranch": "mine"}
    with TestClient(create_app(settings), base_url="https://testserver") as c:
        payload = dict(name="East", line=[OUTLINE[0], OUTLINE[2]])
        assert c.post("/api/barriers", json=payload).status_code == 401
        assert c.post("/api/sandbox", json={"preset": "empty"}).status_code == 201
        rows = c.post("/api/barriers", headers=mine, json=payload).json()
        assert rows[0]["name"] == "East"
        assert c.get("/api/state", headers=mine).json()["barriers"] == rows
        assert c.get("/api/state").json()["barriers"] == []
        path = "/api/barriers/" + rows[0]["id"]
        assert c.delete(path).status_code == 401
        c.cookies.clear()
        assert c.post("/api/sandbox", json={"preset": "empty"}).status_code == 201
        assert c.get("/api/state", headers=mine).json()["barriers"] == []
        assert c.delete(path, headers=mine).status_code == 404


@pytest.mark.parametrize("width, eligible", [(38, False), (45, True)])
def test_water_clearance_alone_does_not_guarantee_room_for_arrival(width, eligible):
    # With a 15 m zone a 38 m strip has water clearance but no arrival core.
    dx = width / 92200  # approximate longitude degrees at latitude 34
    east = -107 + 2 * dx
    ring = [[-107, 34], [east, 34], [east, 34.003], [-107, 34.003]]
    water = [dict(lon=-107 + dx * i, lat=34.0015) for i in (0.5, 1.5)]
    result = planner.preview(ROW | dict(rings=[ring]), planner.PlanIn(days=1, rest=1), water, 10, None)
    assert any(d["label"] == "West to east" and not d["dry"] for d in result["drafts"]) == eligible
    if not eligible:
        assert any("too narrow to tell who has arrived" in msg for msg in result["problems"])

def test_edge_share_uses_usable_ground_and_counts_inside_boundaries():
    from shapely.geometry import box

    square = box(0, 0, 200, 200)
    assert planner._edge_pct(square, 10) == 36  # 160 x 160 remains
    assert planner._edge_pct(box(0, 0, 39, 200), 10) == 100
    hole = box(80, 80, 120, 120)
    assert planner._edge_pct(square.difference(hole), 10) == 49.1


def test_compare_edge_share_only_after_water_access():
    water = [dict(lon=-106.996, lat=34.004)]
    drafts = planner.preview(ROW, planner.PlanIn(days=4, rest=8, lanes=True), water, 10, None)["drafts"]
    ready = [d for d in drafts if not d["dry"]]
    assert ready == drafts[:3]
    assert [d["edge_pct"] for d in ready] == pytest.approx([26.7, 28.4, 30.6], abs=.2)
    assert min(d["edge_pct"] for d in drafts[3:]) < ready[-1]["edge_pct"]
    for draft in drafts:
        assert draft["edge_pct"] == round(sum(c["edge_pct"] for c in draft["cells"]) / 3, 1)
