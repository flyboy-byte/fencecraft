import numpy as np
import pytest

from engine import planner
from opsim.planner_trial import endpoints, layouts, trial


def preview():
    ring = [[-107, 34], [-106.992, 34], [-106.992, 34.008], [-107, 34.008]]
    row = dict(id=1, name="South", rings=[ring], zone_width_m=15)
    return planner.preview(row, planner.PlanIn(days=4, rest=28, lanes=True),
                           [dict(lon=-106.996, lat=34.004)], 10, None)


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
