"""The cow model has to move like cattle before any run result means something."""
import numpy as np

from opsim.world import Herd, Pasture, local_hour


def test_herd_daily_budget_and_distance():
    pasture = Pasture()
    herd = Herd(20, pasture, np.random.default_rng(1), (5, 5, 200, 395))
    seconds = 2 * 86400
    dist, budget = np.zeros(20), np.zeros(3)
    for t in range(seconds):
        if t % 3600 == 0:
            pasture.regrow(3600)
        herd.step(1.0, local_hour(1780318800 + t, pasture.origin_lon))
        dist += herd.speed
        budget += np.bincount(herd.state, minlength=3)
    rest, graze, walk = budget / budget.sum()
    km = np.median(dist) / 1000 / (seconds / 86400)
    print(f"rest {rest:.2f} graze {graze:.2f} walk {walk:.2f}, {km:.1f} km/day")
    assert walk < 0.30
    assert rest > 0.30
    assert graze > 0.25
    assert 2.0 < km < 10.0
