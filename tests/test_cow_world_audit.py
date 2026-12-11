"""Regressions for Codex's cow/world audit (docs/history/audits/codex-cows-world-engine-2026-12-02.md, PR #57): C1 calves and
real wire, C2 touching wall pieces, C3 learning credit for a missed beep. Probes adapted from that report."""
import numpy as np

from opsim.cattle import herd as H
from opsim.cattle import movement
from opsim.cattle.calves import C_SEEK
from opsim.simulation import Scenario, Simulation

WALL = [[300, 0, 300, 400, 0]]
SPLIT = [[300, 0, 300, 200, 0], [300, 200, 300, 400, 0]]


def test_a_calf_does_not_walk_through_real_wire():
    s = Simulation(Scenario(cows=1, cattle="pairs", seed=1, pasture={"fences": WALL}))
    h, c = s.herd, s.herd.calves
    h.x[:], h.y[:] = 310, 200
    c.x[:], c.y[:] = 299.5, 200
    c.activity[:], c.hungry[:], c.left[:] = C_SEEK, 1.1, 600
    for _ in range(20):
        s.step()
    assert c.x[0] < 300


def test_a_split_wall_stops_like_a_whole_one_and_gates_still_open():
    single = Simulation(Scenario(cows=1, pasture={"fences": WALL})).pasture
    split = Simulation(Scenario(cows=1, pasture={"fences": SPLIT})).pasture
    gate = Simulation(Scenario(cows=1, pasture={"fences": [[300, 0, 300, 190, 0], [300, 190, 300, 210, 1],
                                                             [300, 210, 300, 400, 0]]})).pasture
    assert single.crossing(299, 200, 301, 200) >= 0 and split.crossing(299, 200, 301, 200) >= 0
    assert single.crossing(299.5, 200, 300, 200) >= 0       # stepping onto the wire is hitting it
    assert single.crossing(300, 200, 301, 200) < 0          # stepping off it is allowed (no sticking)
    assert single.crossing(300, 100, 300, 150) < 0          # walking along it is allowed
    assert gate.crossing(299, 200, 301, 200) < 0            # an open gate is a way through


class _Draws:
    def __init__(self, r):
        self.r = r

    def random(self, size=None):
        return np.full(size, self.r)

    def normal(self, loc=0, scale=1, size=None):
        return np.full(size, loc)

    def lognormal(self, mean=0, sigma=1, size=None):
        return np.full(size, 1.0)


def test_an_adult_is_stopped_by_touching_wall_pieces():
    s = Simulation(Scenario(cows=1, cattle="dry", pasture={"fences": SPLIT}))
    h = s.herd
    h.rng = _Draws(0.999999)
    h.x[:], h.y[:], h.h[:], h.tx[:], h.ty[:] = 299.5, 200, 0, 350, 200
    h.activity[:], h.goal[:], h.walk_left[:], h.bout_left[:] = H.WALK, H.TO_PATCH, 600, 600
    h.pace[:], h.stop_left[:], h.away_left[:] = 1, 0, 0
    movement.update(h, 1, s.weather.sample(s.now))
    assert h.x[0] <= 300


def test_a_missed_beep_earns_no_learning_credit():
    s = Simulation(Scenario(cows=1, cattle="dry", seed=1))
    h = s.herd
    h.rng = _Draws(0.999999)  # both tries fail
    before = float(h.assoc[0])
    for _ in range(7):
        h.hear_audio(np.array([True]), 10)
    h.hear_audio(np.array([False]), 10)  # the sound ends with no pulse
    assert float(h.assoc[0]) <= before
