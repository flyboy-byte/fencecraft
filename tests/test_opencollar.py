"""F14: OpenCollar's unchanged core as collars in our world (Codex #58 gates 1-3).

Needs the pinned checkout (`python -m opsim.opencollar --clone`) and a C compiler; skipped without them. Every
expectation here is what their core did at de11033, kept raw (their state numbers and 32-bit versions), not what we
think it should do.
"""
import json
import time

import numpy as np
import pytest

oc = pytest.importorskip("opsim.opencollar")
try:
    oc.build()
except (FileNotFoundError, RuntimeError, OSError) as e:  # no checkout, wrong pin, or no compiler
    pytest.skip(f"OpenCollar core not built: {e}", allow_module_level=True)

from opsim.opencollar import Fix, OpenCollarBank, sign, vectors  # noqa: E402

V = vectors()
T0 = 1790510400
SQUARE = [[-92.41, 38.12], [-92.4, 38.12], [-92.4, 38.13], [-92.41, 38.13]]
IN, WARN, OUT, FAR = (38.125, -92.405), (38.125, -92.40998), (38.125, -92.4101), (38.125, -92.42)


def command(**kw):
    return sign(V["seed_hex"], {"command_id": "bnd_t", "herd_id": "herd_A", "version": 5, "boundary": SQUARE,
                                "warn_m": 5.0, "hysteresis_m": 1.0, **kw})


class Collar:
    """One provisioned collar with its own clock: uptime from boot, GNSS UTC from the world."""

    def __init__(self, bank, i, collar_id="col_A", herd_id="herd_A"):
        self.b, self.i, self.t = bank, i, 0
        bank.boot(i)
        assert bank.provision(i, collar_id, herd_id, V["public_key"]) == f"ok {collar_id}"

    def fix(self, where, acc=2.0, valid=True, utc=None):
        self.t += 1
        return self.b.fix(self.i, Fix(where[0], where[1], acc, valid, T0 + self.t if utc is None else utc,
                                      self.t * 1000))

    def reboot(self):
        self.b.boot(self.i, 0)
        self.t = 0


@pytest.fixture
def bank():
    b = OpenCollarBank(2)
    yield b
    b.close()


def test_their_published_vectors_pass_and_fail_as_listed(bank):
    """Every command vector goes through the real validator: valid ones aren't refused for their signature or
    format, and each invalid one is refused with its listed code."""
    c = Collar(bank, 0, "col_01J9SIMCOLLAR", "herd_01J7GOLDEN")
    for case in V["cases"]:
        got = bank.boundary(c.i, case["wire"])["code"]
        if case["valid"]:
            assert got not in ("bad_sig", "bad_json", "too_large"), case["name"]
        else:
            assert got == case["code"], (case["name"], got)


def test_no_fence_stays_quiet(bank):
    c = Collar(bank, 0)
    for where in (IN, WARN, OUT, FAR) * 5:
        r = c.fix(where)
        assert not r["fenced"] and r["cue"] is None and r["version"] == 0


def test_a_bad_signature_changes_nothing(bank):
    c = Collar(bank, 0)
    assert bank.boundary(0, command())["ack"] == "applied"
    forged = json.loads(command(version=6, command_id="bnd_forged"))
    forged["boundary"][0][0] = -92.5  # changed after signing
    r = bank.boundary(0, json.dumps(forged))
    assert r["code"] == "bad_sig" and r["ack"] == "rejected"
    assert c.fix(IN)["version"] == 5


def test_another_herd_or_collar_is_refused(bank):
    c = Collar(bank, 0)
    assert bank.boundary(0, command(herd_id="herd_B"))["code"] == "wrong_herd"
    assert bank.boundary(0, command(collar_id="col_B"))["code"] == "wrong_collar"
    assert bank.boundary(0, command(collar_id="col_A"))["code"] == "none"
    assert c.fix(IN)["version"] == 5


def test_a_staged_boundary_waits_for_its_time(bank):
    c = Collar(bank, 0)
    c.fix(IN)  # GNSS time known: T0 + 1
    at = T0 + 3600
    r = bank.boundary(0, command(effective_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at))))
    assert r["ack"] == "received" and r["version"] == 5
    assert not c.fix(IN, utc=at - 1)["fenced"]
    r = c.fix(IN, utc=at)
    assert r["applied"] and r["applied_version"] == 5 and r["fenced"] and r["version"] == 5


def test_versions_above_16_bits_are_kept_raw(bank):
    c = Collar(bank, 0)
    assert bank.boundary(0, command(version=70000))["version"] == 70000
    assert c.fix(IN)["version"] == 70000
    assert bank.boundary(0, command(version=65536, command_id="bnd_low"))["code"] == "stale"


def test_poor_or_no_fix_changes_nothing(bank):
    c = Collar(bank, 0)
    bank.boundary(0, command())
    assert c.fix(IN)["state_name"] == "inside"
    poor = c.fix(FAR, acc=50.0)  # worse than their 10 m limit: state held, no cue
    assert poor["degraded"] and poor["state_name"] == "inside" and poor["cue"] is None
    none = c.fix(FAR, valid=False)  # an invalid fix returns no fence result at all (raw state 0)
    assert none["state"] == 0 and none["cue"] is None
    assert c.fix(WARN)["cue"].kind == "warn"  # still armed from the last good fix


def test_cues_are_timed_sounds_never_a_pulse(bank):
    c = Collar(bank, 0)
    bank.boundary(0, command())
    c.fix(IN)
    assert c.fix(WARN)["cue"] == oc.Cue("warn", 2730, 2, 300)
    out = [c.fix(OUT)["cue"] for _ in range(6)]
    assert out[:3] == [oc.Cue("outside", 1000, 4, 300)] * 3 and out[3:] == [None] * 3  # 3 per crossing
    assert "pulse" not in bank.capabilities


def test_a_reboot_outside_stays_quiet_until_back_inside(bank):
    c = Collar(bank, 0)
    bank.boundary(0, command())
    c.fix(IN)
    c.fix(OUT)
    c.reboot()
    assert [c.fix(OUT)["cue"] for _ in range(3)] == [None] * 3  # the boundary held, but not armed outside
    assert c.fix(OUT)["version"] == 5
    c.fix(IN)
    assert c.fix(WARN)["cue"].kind == "warn"


def test_track_mode_and_the_caretaker_rearm(bank):
    c = Collar(bank, 0)
    bank.boundary(0, command())
    c.fix(IN)
    for _ in range(3):  # three escapes and returns: their auto shut-off
        for _ in range(3):
            c.fix(OUT)
        c.fix(IN), c.fix(IN)
    r = c.fix(WARN)
    assert r["enforcement_off"] and r["cue"] is None and r["escape_cycles"] == 3
    assert bank.line(0, "rearm") == "ok enforcement on"
    c.fix(IN)
    assert c.fix(WARN)["cue"].kind == "warn"
    assert bank.boundary(0, command(version=6, cue_mode="track", command_id="bnd_tr"))["ack"] == "applied"
    track = [c.fix(p) for p in (IN, WARN, OUT, OUT)]
    assert all(r["cue"] is None and r["mode_name"] == "track" for r in track)
    assert [r["state_name"] for r in track] == ["inside", "warning", "outside", "outside"]


def test_observed_a_reboot_clears_the_auto_shutoff(bank):
    """Observed at de11033, not judged: the escape-cycle count and auto shut-off live in RAM."""
    c = Collar(bank, 0)
    bank.boundary(0, command())
    c.fix(IN)
    for _ in range(3):
        for _ in range(3):
            c.fix(OUT)
        c.fix(IN), c.fix(IN)
    assert c.fix(IN)["enforcement_off"]
    c.reboot()
    r = c.fix(IN)
    assert not r["enforcement_off"] and r["escape_cycles"] == 0


def test_a_pause_changes_nothing():
    """The collar's clock is only what it is given: the same trace with a wall-clock pause in it gives the same
    results."""
    trace = [IN, WARN, OUT, OUT, IN, IN, WARN, OUT]

    def run(pause):
        b = OpenCollarBank(1)
        try:
            c = Collar(b, 0)
            b.boundary(0, command())
            got = []
            for k, p in enumerate(trace):
                if pause and k == 4:
                    time.sleep(1.2)
                r = c.fix(p)
                got.append((r["state"], r["cue"], r["outside_cues"], r["armed"]))
            return got
        finally:
            b.close()

    assert run(False) == run(True)


def test_two_collars_keep_their_own_flash(bank):
    a, b = Collar(bank, 0, "col_A"), Collar(bank, 1, "col_B")
    assert bank.boundary(0, command(version=5))["ack"] == "applied"
    assert bank.boundary(1, command(version=9, collar_id="col_B", command_id="bnd_b"))["ack"] == "applied"
    assert bank.boundary(1, command(version=10, collar_id="col_A", command_id="bnd_x"))["code"] == "wrong_collar"
    for _ in range(3):  # interleaved
        assert a.fix(IN)["version"] == 5 and b.fix(IN)["version"] == 9
    b.reboot()  # one reboots: each keeps its own identity and boundary
    assert b.fix(IN)["version"] == 9 and a.fix(IN)["version"] == 5
    assert bank.line(0, "status").startswith("collar col_A") and bank.line(1, "status").startswith("collar col_B")
    # A's power is cut while it writes a new boundary: after the reboot it holds the old one or the new one, B
    # holds its own, and A's flash image is still its own.
    before_b = bank.store_export(1)
    bank.cut_power(0, 40)
    assert bank.boundary(0, command(version=7, command_id="bnd_cut")) is None or bank.is_off(0)
    assert bank.is_off(0) and a.fix(IN) is None and b.fix(IN)["version"] == 9
    a.reboot()
    assert a.fix(IN)["version"] in (5, 7) and b.fix(IN)["version"] == 9
    assert bank.store_export(1) == before_b
    assert bank.line(0, "status").startswith("collar col_A")


def test_the_flash_image_carries_a_collar_over(bank):
    """A checkpoint keeps the flash, not the core's RAM: put back, the collar boots into what it held."""
    a = Collar(bank, 0)
    bank.boundary(0, command(version=8))
    img = bank.store_export(0)
    Collar(bank, 1, "col_Z")  # some other collar's life in between
    bank.store_import(1, img)
    bank.boot(1, 0)
    assert bank.fix(1, Fix(*IN, 2.0, True, T0 + 5, 1000))["version"] == 8
    assert bank.line(1, "status").startswith("collar col_A")
    assert a.fix(IN)["version"] == 8


def test_the_world_runs_their_core_without_ours(monkeypatch):
    """Gate 1: the same world and fence with their collar never builds our firmware, and the cows get only sounds."""
    from opsim import devices, native
    from opsim.scenario import rect
    from opsim.simulation import Scenario, Simulation

    def refuse(*a, **k):
        raise AssertionError("NativeSim built in an OpenCollar run")

    monkeypatch.setattr(native.NativeSim, "__init__", refuse)
    world = Simulation(Scenario(cows=4, cattle="dry", seed=3))
    x0, y0 = world.herd.x.copy(), world.herd.y.copy()
    told = []
    monkeypatch.setattr(world, "audio", lambda cows, scale_s=10: told.append(("audio", list(cows))))
    monkeypatch.setattr(world, "pulse", lambda cow: told.append(("pulse", cow)))
    bank = devices.OpenCollarDevices(4, world.pasture)
    try:
        cx, cy = float(np.mean(x0)), float(np.mean(y0))
        r = devices.drive(world, bank, 120, ([rect(cx - 60, cy - 60, cx + 60, cy + 60)], 15.0))
    finally:
        bank.close()
    assert r["fence_versions"] == [1, 1, 1, 1] and r["pulses"] == 0
    assert all(kind == "audio" for kind, _ in told)
    assert "radio" not in r["capabilities"]


def test_a_second_bank_is_refused_while_one_is_open_and_a_closed_one_is_dead(bank):
    """Codex #68 P1: a second bank freed the first's device table under it, so the first read the second's flash."""
    Collar(bank, 0, "col_KEEP")
    flash = bank.store_export(0)
    with pytest.raises(RuntimeError, match="already open"):
        OpenCollarBank(1)
    assert bank.store_export(0) == flash  # the first bank is untouched
    bank.close()
    with pytest.raises(RuntimeError, match="closed"):
        bank.store_export(0)
    again = OpenCollarBank(1)  # after a close, a new one opens
    again.close()
