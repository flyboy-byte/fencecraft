"""The simulator's fake owner: it carries on after a restart, and its random edits come as often as set
(docs/history/audits/sim-and-moves-audit-2026-11-30.md S1, S2)."""
import numpy as np

from opsim.scenario import FakeOwner
from opsim.world import Pasture

DAY = 86400


def owner(**kw):
    return FakeOwner(Pasture(), np.random.default_rng(1), move_days=1.0, **kw)


def test_a_restarted_owner_moves_the_fence_forward_not_back():
    sent = []
    first = owner(edits_per_week=0)
    first.initial(0, lambda rings, *_: sent.append(rings) or len(sent))
    for day in (1, 2):
        first.tick(day * DAY, np.zeros(3), lambda rings, *_: sent.append(rings) or len(sent))
    assert first.front == 280

    again = owner(edits_per_week=0)
    again.load_state(first.save_state())
    again.tick(3 * DAY, np.zeros(3), lambda rings, *_: sent.append(rings) or len(sent))
    assert max(x for x, _ in sent[-1][0]) == 320


def test_a_run_saved_before_owners_were_saved_carries_on_from_its_newest_fence():
    o = owner(edits_per_week=0)
    o.guess_state([[(5, 5), (280, 5), (280, 395), (5, 395)]], created_s=10 * DAY, now_s=10 * DAY + 3600)
    assert (o.front, o.next_move, o.exclusion) == (280, 11 * DAY, None)


def test_the_strip_holds_at_the_end_of_the_field_instead_of_jumping_back():
    sent = []
    o = owner(edits_per_week=0)
    o.front, o.next_move = 580, DAY
    o.tick(DAY, np.zeros(3), lambda rings, *_: sent.append(rings) or 1)
    assert sent == [] and o.front == 580


def test_edits_come_as_often_as_set_when_called_once_a_minute():
    o = owner(edits_per_week=70)  # 10 a day
    o.next_move = None
    made = []
    for t in range(0, 20 * DAY, 60):
        o.tick(t, np.linspace(0, 150, 30), lambda rings, *_: made.append(t) or 1)
    # About 200 tries in 20 days, a third of which do nothing (a keep-out already there, or none to clear).
    # Before the fix it made about 3.
    assert 90 <= len(o.log) <= 220
