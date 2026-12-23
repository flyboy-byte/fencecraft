import numpy as np
import pytest

from engine import planner
from opsim.planner_trial import endpoints, layouts, trial


def preview():
    # Eight stays need enough room for a wide lane under the 10% cap.
    ring = [[-107, 34], [-106.988, 34], [-106.988, 34.012], [-107, 34.012]]
    row = dict(id=1, name="South", rings=[ring], zone_width_m=15)
    return planner.preview(row, planner.PlanIn(days=4, rest=28, lanes=True),
                           [dict(lon=-106.994, lat=34.006)], 10, None)


def test_common_enclosure_and_water():
    data = preview()
    drafts, pasture = layouts(data)
    assert len(drafts) > 1 and all(not d["dry"] for d in drafts)
    assert pasture["water"] == pytest.approx((pasture["width"]/2, pasture["height"]/2))
    drafts[-1]["days"] += 1
    with pytest.raises(ValueError, match="one preview"):
        layouts(data)


def test_late_activation_cannot_score_as_contained():
    from opsim.native import find_lib

    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("requires host firmware")
    drafts, pasture = layouts(preview())
    run = trial(drafts[0], pasture, 1, 3, 1)
    assert run == trial(drafts[0], pasture, 1, 3, 1)
    assert not run["complete"] and len(run["stays"]) == 1
    assert run["stays"][0]["wrong_version_cow_s"] == 3
    assert run["stays"][0]["first_all_inside_s"] is None


def test_each_start_resets_herd_and_reports_original_cell_number():
    from opsim.native import find_lib

    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("requires host firmware")
    drafts, pasture = layouts(preview())
    lane = next(d for d in drafts if d["label"].startswith("West to east"))
    first = trial(lane, pasture, 1, 6, 30, start_only=0)
    last = trial(lane, pasture, 1, 6, 30, start_only=7)
    assert first["stays"][0] == trial(lane, pasture, 1, 6, 30)["stays"][0]
    assert len(last["stays"]) == 1
    assert last["stays"][0]["stay"] == 8
    assert first["stays"][0]["outside_before_send"] < last["stays"][0]["outside_before_send"]
    assert last == trial(lane, pasture, 1, 6, 30, start_only=7)


def test_equal_outside_totals_can_hide_different_animals():
    before = np.array([True, True, False, False])
    after = np.array([True, False, True, False])
    assert endpoints(before, after) == dict(outside_before_send=2, outside_at_end=2,
                                             started_out_ended_in=1, started_in_ended_out=1)


def irregular_preview(rotated=False):
    ring = [[-107, 34], [-106.992, 34], [-106.992, 34.004], [-106.996, 34.004],
            [-106.996, 34.008], [-107, 34.008]]
    hole = [[-106.998, 34.002], [-106.997, 34.002], [-106.997, 34.003], [-106.998, 34.003]]
    diamond = [[-107, 34.004], [-106.996, 34], [-106.992, 34.004], [-106.996, 34.008]]
    row = dict(id=1, name="West", rings=[diamond] if rotated else [ring, hole], zone_width_m=15)
    water = [dict(lon=x, lat=y) for x, y in [(-106.998, 34.006), (-106.994, 34.002),
                                           (-106.995, 34.003), (-106.997, 34.005)]]
    return planner.preview(row, planner.PlanIn(days=4, rest=4, lanes=True), water, 10, None)


def test_outline_and_keepout_are_walls_not_virtual_paddock_edges():
    from shapely.geometry import box
    from opsim.planner_trial import start_box
    from opsim.world import Pasture

    data = irregular_preview()
    drafts, settings = layouts(data)
    area = settings.pop("outline")
    p = Pasture(**settings)
    assert area.covers(box(*start_box(area)))
    assert p.crossing(100, 275, 250, 275) >= 0  # into the hole
    assert p.crossing(100, 650, 500, 650) >= 0  # across the missing corner
    assert p.crossing(100, 100, 600, 100) == -1  # free to cross virtual cuts
    assert len(drafts) >= 2
    data["outline"] = data["outline"][:1]
    with pytest.raises(ValueError, match="one preview"):
        layouts(data)


def test_legacy_rectangles_and_invalid_water():
    data = preview()
    data.pop("outline")
    assert "fences" not in layouts(data)[1]
    data = irregular_preview()
    data["drafts"][0]["water"] = [[-106.9975, 34.0025]]
    with pytest.raises(ValueError, match="water"):
        layouts(data)


@pytest.mark.parametrize("rotated", [False, True])
def test_irregular_start_is_repeatable_with_host_firmware(rotated):
    from opsim.native import find_lib

    try:
        find_lib()
    except FileNotFoundError:
        pytest.skip("requires host firmware")
    drafts, pasture = layouts(irregular_preview(rotated))
    assert "fences" in pasture
    assert trial(drafts[0], pasture, 1, 6, 60) == trial(drafts[0], pasture, 1, 6, 60)


def test_excluded_ground_has_no_forage_and_stops_trial_for_calf():
    from types import SimpleNamespace
    from shapely import contains_xy
    from opsim.planner_trial import check_herd
    from opsim.world import Pasture

    _, settings = layouts(irregular_preview())
    area = settings.pop("outline")
    p = Pasture(**settings)
    p.land_mask = lambda x, y: contains_xy(area, x, y)
    grass = p.grass_at(np.array([100, 250, 500]), np.array([275, 275, 650]))
    assert grass[0] > 0 and grass[1] == grass[2] == 0
    calves = SimpleNamespace(x=np.array([250]), y=np.array([275]))
    herd = SimpleNamespace(x=np.array([100]), y=np.array([275]), calves=calves)
    with pytest.raises(ValueError, match="Trial stopped"):
        check_herd(SimpleNamespace(herd=herd, pasture=p))
