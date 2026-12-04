"""tools/live_ranch_trial.py: hourly samples count from the observation start (Codex audit #68 P2)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from live_ranch_trial import sample_due  # noqa: E402


def test_every_hour_is_sampled_whatever_the_warm_up():
    for begin in (0, 60, 61, 1234):  # the sync calls back every 60 s of simulated time from 0
        nxt, got = begin + 3600, 0
        for now in range(60, begin + 2 * 3600 + 60, 60):
            due, nxt = sample_due(nxt, now)
            got += due
        assert got == 2, begin
