import pytest

from engine import planner
from opsim.planner_trial import layouts, trial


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
