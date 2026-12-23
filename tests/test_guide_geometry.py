"""Guided fences protect real polygon membership, including concave ground and keep-outs."""
from engine import fences, guide
from shapely.geometry import Point


def scene():
    to, back = guide._frame(-105, 34)
    ring = lambda pts: [back(p) for p in pts]
    opened = [ring([(0, 0), (700, 0), (700, 100), (100, 100), (100, 300), (700, 300), (700, 500), (0, 500)])]
    dest = [ring([(500, 300), (700, 300), (700, 500), (500, 500)])]
    cows = [{"id": 1000 + i, "lon": back((150, y))[0], "lat": back((150, y))[1], "last_fix": 10000}
            for i, y in enumerate([50] + [450] * 7)]
    plan = guide.setup(opened, dest, cows)
    plan.update(opened_rings=opened, destination=dest, zone_width_m=15, begin=8000, name="East")
    fences.check(opened[0], [], 15, 10)
    fences.check(dest[0], [], 15, 10)
    return to, back, ring, plan, cows


class Result:
    def __init__(self, rows):
        self.rows = rows

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0]


class StationaryReports:
    def __init__(self, cows):
        self.cows = cows

    def execute(self, query, args):
        if "ST_X" in query:
            return Result([{"collar_id": c["id"], "t": t, "lon": c["lon"], "lat": c["lat"]}
                           for c in self.cows for t in (9400, 10000)])
        return Result([{"n": 0}])


def test_final_closure_waits_for_the_cow_beside_the_destination():
    to, back, _, plan, cows = scene()
    for i, c in enumerate(cows):
        c["lon"], c["lat"] = back((600, 50 if i == 0 else 450))
    assert not guide._poly(plan["destination"], to).covers(Point(to((cows[0]["lon"], cows[0]["lat"]))))
    assert guide.step(StationaryReports(cows), plan, 10000, cows, 600) is None
    assert "every cow" in plan["reason"]
    cows[0]["lon"], cows[0]["lat"] = back((600, 400))
    assert guide.step(StationaryReports(cows), plan, 10000, cows, 600) == {"final": True}


def test_a_shrinking_fence_never_discards_an_occupied_arm():
    _, back, _, plan, cows = scene()
    for i, c in enumerate(cows):
        c["lon"], c["lat"] = back((250, 50 if i == 0 else 450))
    assert guide.step(StationaryReports(cows), plan, 10000, cows, 600) is None
    assert "disconnect" in plan["reason"]
    assert plan["steps"] == 0  # no imaginary progress


def test_final_fence_checks_keepouts_and_margin_after_encoding():
    to, back, ring, _, cows = scene()
    rings = [ring([(0, 0), (700, 0), (700, 500), (0, 500)]),
             ring([(300, 200), (400, 200), (400, 300), (300, 300)])]
    c = cows[0]
    trend = {c["id"]: (0, 0, 0, 0)}
    for xy, inside in [((350, 250), False), ((290, 250), False), ((200, 250), True)]:
        c["lon"], c["lat"] = back(xy)
        assert guide._contains(rings, [c], trend, 10000, 600, to, back, 30) is inside
    c["lon"], c["lat"] = back((200, 250))
    # The last fix is inside, but the trend ends in the keep-out by delivery time.
    trend[c["id"]] = (0, 0, 0.25, 0)
    assert not guide._contains(rings, [c], trend, 10000, 600, to, back, 30)


def test_a_step_protects_removed_ground_without_stalling_at_unchanged_edges():
    to, back, ring, _, cows = scene()
    before = [ring([(0, 0), (700, 0), (700, 500), (0, 500)])]
    after = [ring([(200, 0), (700, 0), (700, 500), (200, 500)])]
    c = cows[0]
    c["lon"], c["lat"] = back((600, 490))  # near an unchanged edge
    trend = {c["id"]: (0, 0, 0, 0.1)}  # predicts past that old edge
    assert guide._contains(after, [c], trend, 10000, 600, to, back, 30, previous=before)
    c["lon"], c["lat"] = back((240, 250))
    trend[c["id"]] = (0, 0, -0.1, 0)  # instead predicts into ground removed by this step
    assert not guide._contains(after, [c], trend, 10000, 600, to, back, 30, previous=before)


def u_lane():
    """Herd paddock and new paddock side by side but apart; a U-shaped lane up, across and down joins them."""
    to, back = guide._frame(-105, 34)
    ring = lambda pts: [back(p) for p in pts]  # noqa: E731
    opened = [ring([(0, 0), (200, 0), (200, 350), (300, 350), (300, 0), (500, 0), (500, 200), (350, 200), (350, 400),
                    (150, 400), (150, 200), (0, 200)])]
    dest = [ring([(300, 0), (500, 0), (500, 200), (300, 200)])]
    cows = [{"id": 1000 + i, "lon": back((100, 100))[0], "lat": back((100, 100))[1], "last_fix": 10000}
            for i in range(5)]
    plan = guide.setup(opened, dest, cows)
    plan.update(opened_rings=opened, destination=dest, zone_width_m=15, begin=8000, name="East")
    return to, back, plan


def test_the_back_line_follows_a_u_lane():
    _, back, plan = u_lane()
    to, _ = guide._frame(*plan["origin"])  # the plan's own metre frame
    at = lambda p: to(back(p))  # noqa: E731  (this test's metres -> the plan's)
    assert len(plan["way"]) > 2  # round the lane's corners
    w = guide.way(plan)
    # Progress grows along the walk: herd paddock, up the lane, across, down, into the new paddock.
    steps = [(100, 100), (175, 250), (175, 380), (250, 380), (325, 300), (400, 100)]
    values = [w.along(*at(p)) for p in steps]
    assert values == sorted(values)
    # A line half-way up the lane crosses it: the lane's whole width above it stays, the paddock behind goes.
    line = w.along(*at((175, 300)))
    kept = guide._poly(guide._cut(plan, line), to)
    for p in [(152, 320), (198, 320), (175, 390), (250, 380), (400, 100)]:
        assert kept.covers(Point(at(p))), p
    for p in [(100, 100), (175, 250)]:
        assert not kept.covers(Point(at(p))), p
    assert kept.geom_type == "Polygon"
    a, b = guide._across(plan, line)  # the drawn line spans the lane, not along it
    test_to, _ = guide._frame(-105, 34)
    xa, ya = test_to(a)
    xb, yb = test_to(b)
    assert abs(xa - xb) > 45 and abs(ya - yb) < abs(xa - xb) / 2  # across the 50 m lane, near square to it


def test_a_straight_way_is_the_old_axis():
    _, back, _, plan, cows = scene()
    assert len(plan["way"]) == 2
    ux, uy = plan["axis"]
    assert abs(guide.way(plan).along(123.0, 45.0) - (123.0 * ux + 45.0 * uy)) < 1e-9


def test_a_trough_left_behind_holds_the_back_line():
    """A trough in the opened fence but outside the new paddock sets water_m along the way (the 2026-12-04 v7 trial
    crashed here: the loop over troughs reused the way's name). A trough inside the new paddock doesn't count."""
    to, back = guide._frame(-105, 34)
    ring = lambda pts: [back(p) for p in pts]  # noqa: E731
    opened = [ring([(0, 0), (600, 0), (600, 200), (0, 200)])]
    dest = [ring([(300, 0), (600, 0), (600, 200), (300, 200)])]
    cows = [{"id": 1000, "lon": back((50, 100))[0], "lat": back((50, 100))[1], "last_fix": 0}]
    old, new = back((200, 100)), back((450, 100))
    waters = [{"lon": old[0], "lat": old[1]}, {"lon": new[0], "lat": new[1]}]
    plan = guide.setup(opened, dest, cows, waters)
    px, py = guide._frame(*plan["origin"])[0](old)  # the plan's own frame starts at the new paddock's corner
    assert plan["water_m"] is not None and abs(plan["water_m"] - guide.way(plan).along(px, py)) < 1e-6
    assert plan["start_m"] < plan["water_m"] < plan["dest_m"] and len(plan["waters_xy"]) == 2
    assert guide.setup(opened, dest, cows, waters[1:])["water_m"] is None


def test_a_cow_just_inside_the_new_back_edge_is_not_held_with_the_margin():
    """v7's check that a step holds a cow used no margin, so one 5 m inside the new back edge counted as held and could
    end up outside before the fence reached her (2026-12-04, seed 1). With v6's margin she is left behind instead."""
    to, back = guide._frame(-105, 34)
    ring = lambda pts: [back(p) for p in pts]  # noqa: E731
    opened = [ring([(0, 0), (400, 0), (400, 100), (0, 100)])]
    step = [ring([(100, 0), (400, 0), (400, 100), (100, 100)])]  # the back edge moved from x=0 to x=100
    lon, lat = back((105, 50))
    cow = {"id": 1, "lon": lon, "lat": lat, "last_fix": 1000}
    trend = {1: (105.0, 0.0, 0.0, 0.0)}
    assert guide._contains(step, [cow], trend, 1000, 120, to, back, previous=opened)
    assert not guide._contains(step, [cow], trend, 1000, 120, to, back, margin=guide.BACK_MARGIN_M, previous=opened)


def test_the_wrapping_fence_closes_empty_ground_and_keeps_every_cow():
    """v8: a straggler keeps her own way forward; the empty sides and back close, which v6's line leaves open."""
    to, back = guide._frame(-105, 34)
    ring = lambda pts: [back(p) for p in pts]
    opened = [ring([(0, 0), (800, 0), (800, 400), (0, 400)])]
    dest = [ring([(600, 0), (800, 0), (800, 400), (600, 400)])]
    spots = [(150, 200)] + [(500, 180 + 10 * i) for i in range(8)]
    cows = [{"id": 1000 + i, "lon": back(p)[0], "lat": back(p)[1], "last_fix": 10000} for i, p in enumerate(spots)]
    plan = guide.setup(opened, dest, cows)
    plan.update(opened_rings=opened, destination=dest, zone_width_m=15, begin=8000, name="East", v=8)
    out = guide.step(StationaryReports(cows), plan, 10000, cows, 600)
    assert out["wrap"]
    fences.check(out["rings"][0], out["rings"][1:], 15, 10)
    area = guide._poly(out["rings"], to)
    for p in spots:
        assert area.buffer(-15).covers(Point(p))                      # nobody even in her warning zone
    assert not area.covers(Point(150, 30)) and not area.covers(Point(150, 370))  # empty corners beside the straggler
    assert not area.covers(Point(60, 200))                            # and the ground behind her
    plan["wrap_rings"] = out["rings"]
    assert guide.step(StationaryReports(cows), plan, 10000 + 1200, cows, 600) is None  # nothing new to close


def test_the_back_line_closes_past_the_old_water():
    """No water hold (owner LEANING, 2026-12-09). It used to wait for 9 in 10 across before passing a trough left
    behind; in a sandbox it re-armed after the back had passed the trough and the move sat for days. Now the back
    closes past the old water like any other ground, with no head count."""
    to, back = guide._frame(-105, 34)
    ring = lambda pts: [back(p) for p in pts]  # noqa: E731
    opened = [ring([(0, 0), (600, 0), (600, 200), (0, 200)])]
    dest = [ring([(300, 0), (600, 0), (600, 200), (300, 200)])]
    cows = [{"id": 1000 + i, "lon": back((x, 100))[0], "lat": back((x, 100))[1], "last_fix": 10000}
            for i, x in enumerate([280] + [450] * 7)]
    old, new = back((200, 100)), back((450, 100))
    plan = guide.setup(opened, dest, cows, [{"lon": old[0], "lat": old[1]}, {"lon": new[0], "lat": new[1]}])
    plan.update(opened_rings=opened, destination=dest, zone_width_m=15, begin=8000, name="East")
    plan["back_m"] = plan["water_m"] - 20  # just behind the trough
    out = guide.step(StationaryReports(cows), plan, 10000, cows, 600)
    assert out is not None and out["back_m"] > plan["water_m"]


def test_a_step_that_would_lose_a_keep_out_in_fallback_is_refused():
    """Codex #108 F1: in outer mode a collar checks the opened outline against the step's own keep-outs only
    (geofence.cpp), so a keep-out cut away behind the herd must stop the step, and one still ahead must not."""
    import pytest
    from opcodec import FenceSpec
    to, back = guide._frame(-105, 34)
    ring = lambda pts: [back(p) for p in pts]  # noqa: E731
    outline = ring([(0, 0), (600, 0), (600, 300), (0, 300)])
    behind = ring([(70, 110), (130, 110), (130, 170), (70, 170)])
    ahead = ring([(300, 110), (360, 110), (360, 170), (300, 170)])
    step = ring([(230, 0), (600, 0), (600, 300), (230, 300)])  # everything west of x=230 closed
    with pytest.raises(fences.Invalid, match="keep-out 1 would be lost"):
        fences._keepouts_survive_fallback(FenceSpec(1, step, [], 15), [behind])
    fences._keepouts_survive_fallback(FenceSpec(1, step, [ahead], 15), [ahead])  # kept: fine
    with pytest.raises(fences.Invalid, match="keep-out 1 would be lost"):
        fences._keepouts_survive_fallback(FenceSpec(1, step, [ahead], 15), [behind, ahead])


def test_a_deeper_strip_that_jumps_lobes_is_caught():
    """Codex #108 F2: on a U-shaped paddock the biggest piece at 190 m is the other lobe, which would close the strip
    the herd is on; a plain rectangle always grows."""
    from engine import strips
    _, back = guide._frame(-105, 34)
    ring = lambda pts: [back(p) for p in pts]  # noqa: E731
    u = ring([(0, 0), (200, 0), (200, 80), (90, 80), (90, 240), (400, 240), (400, 0), (550, 0), (550, 360), (0, 360)])
    assert not strips.grows([u], "N", 75, 190)
    rect = ring([(0, 0), (300, 0), (300, 400), (0, 400)])
    assert strips.grows([rect], "N", 75, 190)


def test_a_bent_way_draws_at_its_start():
    """2026-12-16: a sandbox crashed every tick here. With the line still at the start, nothing is behind a bent way."""
    to, back, _, plan, cows = scene()
    for c in cows:
        c["lon"], c["lat"] = back((600, 50))  # the far arm: the way to the new paddock goes round the notch
    plan.update(guide.setup(plan["opened_rings"], plan["destination"], cows))
    assert len(plan["way"]) > 2
    start = guide.way(plan).off
    plan["back_m"] = start
    assert guide._across(plan, start) is None
    trend = {c["id"]: (0.0, 0.0, 0.0, 0.0) for c in cows}
    assert guide._view(plan, cows, trend, 10000, 600, set())["arrows"]


def test_shared_lane_leaves_the_back_line_something_to_close():
    """Codex #195: both paddocks hold a water lane running the whole way, so the new one 'started' where the herd was."""
    def ring(*pts):
        return [[-107 + x / 92200, 34 + y / 111320] for x, y in pts]

    old = [ring((0, 0), (200, 0), (200, 180), (600, 180), (600, 220), (200, 220), (200, 400), (0, 400))]
    new = [ring((0, 180), (200, 180), (200, 0), (400, 0), (400, 180), (600, 180), (600, 220), (400, 220), (400, 400),
                (200, 400), (200, 220), (0, 220))]
    opened = [ring((0, 0), (400, 0), (400, 180), (600, 180), (600, 220), (400, 220), (400, 400), (0, 400))]
    cows = [dict(id=i, lon=-107 + 60 / 92200, lat=34 + (100 + 40 * i) / 111320) for i in range(3)]
    assert not guide.setup(opened, new, cows)["shared"]
    blind = guide.setup(opened, new, cows)
    plan = guide.setup(opened, new, cows, None, old)
    span = lambda p: p["dest_m"] - p["start_m"]  # noqa: E731
    assert plan["shared"] and 150 < span(plan) < 260
    assert span(blind) < span(plan) / 3  # the stall: next to nothing to close
    # Neighbours that only touch share nothing: unchanged.
    a, b = [ring((0, 0), (200, 0), (200, 400), (0, 400))], [ring((200, 0), (400, 0), (400, 400), (200, 400))]
    both = [ring((0, 0), (400, 0), (400, 400), (0, 400))]
    assert guide.setup(both, b, cows, None, a) == guide.setup(both, b, cows)


def test_way_points_at_the_new_ground_when_most_of_the_herd_is_there():
    """OW-20 F1: guiding again with 11 of 12 across aimed the way backwards and it waited for good."""
    def ring(*pts):
        return [[-107 + x / 92200, 34 + y / 111320] for x, y in pts]

    old = [ring((0, 0), (200, 0), (200, 180), (400, 180), (400, 220), (200, 220), (200, 400), (0, 400))]
    new = [ring((200, 0), (400, 0), (400, 400), (200, 400), (200, 220), (0, 220), (0, 180), (200, 180))]
    opened = [ring((0, 0), (400, 0), (400, 400), (0, 400))]
    at = [(320 + 4 * i, 100 + 10 * i) for i in range(11)] + [(100, 300)]
    cows = [dict(id=i, lon=-107 + x / 92200, lat=34 + y / 111320) for i, (x, y) in enumerate(at)]
    plan = guide.setup(opened, new, cows, None, old)
    assert plan["shared"] and plan["axis"][0] > .5  # east, toward the new ground
    assert plan["dest_m"] - plan["start_m"] > 100
