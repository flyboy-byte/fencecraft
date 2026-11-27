"""The herd has to move like cattle before any run result means something. Targets from published GPS-collar studies
(docs/cow-model.md, "Checked against published studies")."""
import math

import numpy as np

from opsim.world import Herd, Pasture, local_hour


def test_herd_daily_rhythm_matches_studies():
    pasture = Pasture()
    herd = Herd(40, pasture, np.random.default_rng(1), (5, 5, 595, 395))
    t0, days = 1780318800, 3
    by_hour, dist = np.zeros((24, 3)), np.zeros(40)
    for t in range(days * 86400):
        hour = local_hour(t0 + t, pasture.origin_lon)
        if t % 3600 == 0:
            pasture.regrow(3600)
        herd.step(1.0, hour, 24 + 10 * math.cos(2 * math.pi * (hour - 15) / 24))
        by_hour[int(hour)] += np.bincount(herd.state, minlength=3)
        dist += herd.speed
    rest_h, graze_h, _ = 24 * by_hour.sum(0) / by_hour.sum()
    km = np.median(dist) / 1000 / days
    share = by_hour[:, 1] / by_hour.sum(1)
    print(f"rest {rest_h:.1f} h, graze {graze_h:.1f} h, {km:.1f} km/day")
    assert 7 <= graze_h <= 11      # 7-10.5 h (Vandermark review; Cunningham 2024: 8.3 h; Brennan 2020: 8.7-10.5 h)
    assert 9 <= rest_h <= 13       # ~11 h
    assert 3 <= km <= 10           # several km; ~7 km reported
    morning_evening = share[[6, 7, 8, 17, 18, 19]].mean()
    midday = share[[12, 13, 14]].mean()
    assert morning_evening > 1.5 * midday  # heaviest grazing morning and evening (Brennan 2020)
