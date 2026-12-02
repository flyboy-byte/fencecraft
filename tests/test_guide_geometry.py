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
