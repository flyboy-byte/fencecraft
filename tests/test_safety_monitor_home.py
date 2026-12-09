"""The sim's safety monitor and the way home (#112): a pulse guiding an escaped cow home may follow a 3 s beep once
she has been warned on earlier turns; any other pulse still needs the full rising tone."""
from types import SimpleNamespace

import numpy as np

from opsim.scenario import STATE_PULSING, Metrics


def _monitor_flags(audio_ms, homing):
    m = Metrics(1, np.array([1]), 10, None, False)
    herd = SimpleNamespace(truly_standing=lambda: np.array([False]), speed=np.array([1.0]), h=np.array([0.0]))
    p = SimpleNamespace(collar=0, commanded=1, energy_j=0.1, audio_ms=audio_ms, state=STATE_PULSING, event_id=1,
                        homing=homing, audio_scale_s=0)  # 0: the run's own scale (bf159e9)
    m.on_pulse(p, 100.0, herd, {"out_x": np.array([1.0]), "out_y": np.array([0.0])})
    return [v["kind"] for v in m.violations]


def test_a_way_home_pulse_after_a_short_beep_is_allowed():
    assert _monitor_flags(3000, 1) == []


def test_a_zone_pulse_after_a_short_beep_is_still_a_violation():
    assert _monitor_flags(3000, 0) == ["pulse_without_full_audio"]


def test_a_way_home_pulse_with_no_beep_is_a_violation():
    assert _monitor_flags(500, 1) == ["pulse_without_full_audio"]
