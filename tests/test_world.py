"""The herd has to move like cattle before any run result means something. A quick check of a few of the targets in
sim/docs/cow-model.md §4 (the whole set: python -m opsim.cattle.calibrate), plus what the owner has said a cow does."""
import numpy as np

from opsim.cattle import DRINK, GRAZE, LIE, LIE_CHEW, STAND_CHEW, WALK, Herd, Weather
from opsim.world import Pasture

T0 = 1780318800  # 2026-06-01 13:00 UTC


def make(n=40, seed=1):
    pasture = Pasture()
    herd = Herd(n, pasture, np.random.default_rng(seed), (5, 5, 595, 395))
    return pasture, herd, Weather(seed, pasture.origin_lat, pasture.origin_lon)


def run(pasture, herd, weather, seconds, start=0):
    for k in range(start, start + seconds):
        if k % 3600 == 0:
            pasture.regrow(3600)
        herd.step(1.0, weather.sample(T0 + k))
        yield k


def test_a_summer_day_looks_like_cattle():
    pasture, herd, weather = make()
    for _ in run(pasture, herd, weather, 43200):  # settle in
        pass
    time_in, dist = np.zeros(7), np.zeros(herd.n)
    for _ in run(pasture, herd, weather, 86400, 43200):
        time_in += np.bincount(herd.activity, minlength=7)
        dist += herd.speed
        assert herd.speed.max() < 1.5  # no trotting (owner)
    h = time_in / herd.n / 3600
    km = np.median(dist) / 1000
    print(dict(graze=h[GRAZE], lie=h[LIE] + h[LIE_CHEW], chew=h[LIE_CHEW] + h[STAND_CHEW], walk=h[WALK],
               drink=h[DRINK], km=km))
    # One day of 40 cows, so a bit wider than the week-long targets.
    assert 7.5 <= h[GRAZE] <= 13
    assert 7.5 <= h[LIE] + h[LIE_CHEW] <= 13
    assert 4 <= h[LIE_CHEW] + h[STAND_CHEW] <= 10
    assert 3 <= km <= 9


def test_a_trained_cow_stops_for_the_sound_and_turns_on_a_pulse():
    pasture, herd, weather = make(200)
    for _ in run(pasture, herd, weather, 600):
        pass
    heading = herd.h.copy()
    for k in range(10):
        herd.hear_audio(np.ones(herd.n, dtype=bool), 10)
        herd.step(1.0, weather.sample(T0 + 600 + k))
    stopped = (herd.stop_left > 0) | (herd.away_left > 0)
    assert stopped.mean() > 0.75
    i = int(np.flatnonzero(~stopped)[0])
    before, link = herd.h[i], herd.assoc[i]
    herd.feel_pulse(i)
    assert np.cos(herd.h[i] - before) < 0 or abs(np.cos(herd.h[i] - before)) < 0.5  # turned away
    assert herd.assoc[i] > link and herd.speed.max() < 1.5
    assert heading.shape == herd.h.shape


def test_a_cow_cut_off_comes_back_unless_she_is_way_out():
    pasture, herd, weather = make(20)
    # Mild day: on a hot one she may walk to a shade tree that happens to sit near the herd, which tests the trees,
    # not whether she can find the herd.
    weather = Weather(1, pasture.origin_lat, pasture.origin_lon, "mild")
    for _ in run(pasture, herd, weather, 3600):
        pass
    herd.x[:], herd.y[:] = 100 + herd.rng.uniform(-10, 10, 20), 100 + herd.rng.uniform(-10, 10, 20)
    herd.x[0], herd.y[0] = 220, 100     # 120 m off
    herd.x[1], herd.y[1] = 580, 390     # far out
    herd.water_owed[1] = 0.0            # just drunk: this is about finding the herd, not the trough she knows
    from opsim.cattle.herd import WHY_ID
    cut_off = WHY_ID["cut off from the herd"]
    for _ in run(pasture, herd, weather, 5400, 3600):  # she may finish chewing first
        # Way out, she doesn't head for the herd (she may graze her way closer, and then she does: seen 2026-12-01).
        if herd.why[1] == cut_off:
            assert np.hypot(herd.x[1] - herd.cx, herd.y[1] - herd.cy) <= herd.par.far_from_herd_m + 5
    assert np.hypot(herd.x[0] - herd.cx, herd.y[0] - herd.cy) < 80


def test_a_saved_herd_carries_on():
    pasture, herd, weather = make(10)
    for _ in run(pasture, herd, weather, 1800):
        pass
    data = {k: np.asarray(v) for k, v in herd.save().items()}
    other = make(10, seed=9)[1]
    assert other.load(data)
    for key in ("x", "fill", "assoc", "mem_w", "activity"):
        assert np.array_equal(getattr(other, key), getattr(herd, key))
    del data["model"]  # saved by the first cow model
    third = make(10, seed=9)[1]
    assert not third.load(data)
    assert np.array_equal(third.x, herd.x) and not np.array_equal(third.fill, herd.fill)


def test_calves_stay_by_their_mothers_and_nurse():
    pasture = Pasture()
    herd = Herd(12, pasture, np.random.default_rng(2), (5, 5, 595, 395), cattle="pairs=6,dry=3,yearlings=3")
    weather = Weather(2, pasture.origin_lat, pasture.origin_lon)
    calves = herd.calves
    assert calves.m == 6 and herd.mass[herd.kind == 2].mean() < herd.mass[herd.kind == 0].mean() - 100
    far = []
    for k in run(pasture, herd, weather, 43200):
        if k % 600 == 0:
            far.append(np.hypot(calves.x - herd.x[calves.dam], calves.y - herd.y[calves.dam]))
    assert calves.bouts.min() >= 1 and np.median(far) < 60
    data = {k: np.asarray(v) for k, v in herd.save().items()}
    other = Herd(12, Pasture(), np.random.default_rng(5), (5, 5, 595, 395), cattle="pairs=6,dry=3,yearlings=3")
    assert other.load(data) and np.array_equal(other.calves.x, calves.x)
