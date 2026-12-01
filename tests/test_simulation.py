"""The independent cows: reproducibility, enclosure, observations and optional cue input. No DB or firmware."""

import json
import subprocess
import sys

import numpy as np
import pytest

from opsim.simulation import Scenario, Simulation


def same(a, b):
    assert a.elapsed_s == b.elapsed_s
    assert a.observe(grass=True) == b.observe(grass=True)
    assert np.array_equal(a.pasture.grass, b.pasture.grass)
    for key, value in a.herd.save().items():
        assert np.array_equal(value, b.herd.save()[key]), key


def test_saved_world_follows_the_exact_uninterrupted_trajectory(tmp_path):
    cfg = Scenario(
        cows=12,
        cattle="pairs=6,dry=3,yearlings=3",
        seed=42,
        pasture={"margin": 100, "more_water": [[500, 200]]},
    )
    whole = Simulation(cfg)
    whole.step(3601)  # an odd tick: cached social geometry must also be restored
    whole.audio([0, 3])
    whole.pulse(1)
    whole.save(tmp_path / "world.npz")
    resumed = Simulation.load(tmp_path / "world.npz")
    same(whole, resumed)
    whole.step(1203)
    resumed.step(1203)
    same(whole, resumed)
    # Calf and adult RNGs, cue memory and weather all participate in this continuation.
    assert resumed.herd.calves.m == 6


def test_separate_seeded_worlds_match_and_cannot_share_custom_weather():
    scenario = Scenario(cows=3, weather=[5, 15, 30, 0.1, 2, 0, 1])
    a, b = Simulation(scenario), Simulation(scenario)
    other = Simulation(Scenario(cows=3, weather=[30, 40, 90, 0.8, 5, 0, 1]))
    a.step(65)
    b.step(65)
    same(a, b)
    assert a.weather.sample(a.now).temp_c < other.weather.sample(other.now).temp_c
    assert a.scenario.pasture == {}  # no caller-owned settings were mutated


def test_checkpoint_continues_in_a_new_process(tmp_path):
    a = Simulation(Scenario(cows=4))
    a.step(61)
    a.save(tmp_path / "before.npz")
    code = "from opsim.simulation import Simulation; import sys; s=Simulation.load(sys.argv[1]); s.step(75); s.save(sys.argv[2])"
    subprocess.run(
        [
            sys.executable,
            "-c",
            code,
            str(tmp_path / "before.npz"),
            str(tmp_path / "after.npz"),
        ],
        check=True,
    )
    a.step(75)
    same(a, Simulation.load(tmp_path / "after.npz"))


def test_enclosure_and_observations_include_uncollared_calves():
    s = Simulation(Scenario(cows=6, cattle="pairs", pasture={"margin": 100}))
    s.step(100)
    seen = s.observe(grass=True)
    assert len(seen["calves"]) == 6
    x0, y0, x1, y1 = seen["world"]["bounds"]
    assert all(
        x0 <= c["x"] <= x1 and y0 <= c["y"] <= y1 for c in seen["cows"] + seen["calves"]
    )
    assert all("destination" in c and "body" in c for c in seen["cows"])
    assert "fence" not in seen and "radio" not in seen


@pytest.mark.parametrize(
    "kwargs",
    [
        {"cows": 0},
        {"pasture": {"margin": -1}},
        {"pasture": {"cell": 0}},
        {"pasture": {"margin": 10000}},
        {"cow_params": {"choice_temperature": 0}},
        {"start_box": [1, 1, 3, 3]},
        {"weather": [1, 2, 20, 1, 1, -1, 1]},
    ],
)
def test_invalid_scenario_is_rejected(kwargs):
    with pytest.raises(ValueError):
        Simulation(Scenario(**kwargs))


def test_collar_adapter_cues_do_not_accept_destinations():
    s = Simulation(Scenario(cows=3))
    s.audio([0])
    s.pulse(1)
    with pytest.raises(ValueError):
        s.audio([-1])
    with pytest.raises(TypeError):
        s.step(destination=[100, 200])
    with pytest.raises(ValueError):
        s.step(0.5)


def test_batch_cli_saves_resumes_and_refuses_to_overwrite(tmp_path):
    out = tmp_path / "cli"
    base = [sys.executable, "-m", "opsim.cows", "--out", str(out), "--seconds", "61"]
    subprocess.run(
        base + ["--cows", "4", "--cattle", "pairs"], check=True, capture_output=True
    )
    assert Simulation.load(out / "world.npz").elapsed_s == 61
    assert subprocess.run(base, capture_output=True).returncode == 2
    subprocess.run(base + ["--resume"], check=True, capture_output=True)
    assert Simulation.load(out / "world.npz").elapsed_s == 122
    assert (
        subprocess.run(
            base + ["--resume", "--seed", "9"], capture_output=True
        ).returncode
        == 2
    )
    track = [
        json.loads(line)
        for line in (out / "observations.jsonl").read_text().splitlines()
    ]
    assert [x["clock"]["elapsed_s"] for x in track] == [0, 60, 120]
    assert len(track[-1]["calves"]) == 4


def test_viewer_controls_are_atomic_and_cannot_set_cow_goals(tmp_path):
    from opsim.cows import Run

    run = Run(Simulation(Scenario(cows=2)), tmp_path)
    try:
        assert run.control({"paused": True, "speed": 240}) == {
            "paused": True,
            "speed": 240,
        }
        with pytest.raises(ValueError):
            run.control({"speed": 5, "paused": "false"})
        assert (
            run.speed == 240
        )  # an invalid control cannot partly mutate valid settings
        with pytest.raises(ValueError):
            run.control({"destination": [100, 200]})
        run.control({"save": True})
        assert (tmp_path / "world.npz").exists()
    finally:
        run.close()


def test_core_imports_and_steps_without_fencecraft_dependencies():
    code = """
import importlib.abc, sys
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name.split('.')[0] in ('opcodec','engine','fastapi','psycopg','shapely','httpx') or name=='opsim.native':
            raise AssertionError(name)
sys.meta_path.insert(0, Block())
from opsim.simulation import Scenario, Simulation
from opsim import cows, score
sim=Simulation(Scenario(cows=2)); sim.step(3)
assert sim.observe()['clock']['elapsed_s']==3
"""
    subprocess.run([sys.executable, "-c", code], check=True, capture_output=True)


def test_checkpoint_is_self_contained_and_rejects_partial_or_different_models(tmp_path):
    a = Simulation(Scenario(cows=3))
    path = tmp_path / "world.npz"
    a.save(path)
    with np.load(path, allow_pickle=False) as data:
        content = {key: data[key] for key in data.files}
    meta = json.loads(content["meta"].tobytes())
    assert meta["scenario"]["pasture"]["width"] == 600
    assert "night_makeup" in meta["scenario"]["cow_params"]
    partial = dict(content)
    partial.pop("herd.calf.rng_state")
    np.savez(tmp_path / "partial.npz", **partial)
    with pytest.raises(ValueError, match="incomplete"):
        Simulation.load(tmp_path / "partial.npz")
    meta["model_sha256"] = "another-version"
    content["meta"] = np.frombuffer(json.dumps(meta).encode(), dtype=np.uint8)
    np.savez(tmp_path / "other.npz", **content)
    with pytest.raises(ValueError, match="same cow/world source"):
        Simulation.load(tmp_path / "other.npz")


def test_resume_drops_truth_rows_written_after_the_checkpoint(tmp_path):
    from opsim.cows import Run

    run = Run(Simulation(Scenario(cows=2)), tmp_path, track_s=30)
    for _ in range(90):
        run.step()  # rows at 0, 30, 60, 90; the checkpoint is at 60; then a hard stop
    run.track.close()
    run = Run(Simulation.load(tmp_path / "world.npz"), tmp_path, resume=True, track_s=30)
    try:
        for _ in range(60):
            run.step()
    finally:
        run.close()
    track = [json.loads(x)["clock"]["elapsed_s"] for x in (tmp_path / "observations.jsonl").read_text().splitlines()]
    assert track == [0, 30, 60, 90, 120]


def test_viewer_refuses_controls_from_a_rebound_name(tmp_path):
    import http.client
    import threading
    from opsim.cows import Run, serve

    run = Run(Simulation(Scenario(cows=2)), tmp_path, paused=True)
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    thread = threading.Thread(target=serve, args=(run, "127.0.0.1", port), daemon=True)
    thread.start()
    try:
        for _ in range(100):
            try:
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                conn.request("GET", "/api/state")
                conn.getresponse().read()
                break
            except OSError:
                import time

                time.sleep(0.05)

        def post(host):
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
            conn.request("POST", "/api/control", body=b'{"speed": 5}',
                         headers={"Host": host, "Origin": f"http://{host}", "Content-Type": "application/json"})
            return conn.getresponse().status

        assert post(f"evil.example:{port}") == 403
        assert run.speed == 60
        assert post(f"127.0.0.1:{port}") == 200
        assert run.speed == 5
    finally:
        run.stop.set()
        thread.join(5)
        run.close()


def test_each_cow_says_why_and_the_reason_never_changes_her_path():
    from opsim.cattle.herd import WHY

    s = Simulation(Scenario(cows=8, cattle="pairs", seed=3))
    s.step(7200)
    cows = s.observe()["cows"]
    assert all(c["why"] in WHY for c in cows)
    assert all(abs(sum(c["odds"].values()) - 1) < 0.01 for c in cows if c["why"] == "her own choice")
    # The reason is bookkeeping only: wiping it mid-run leaves the herd's future identical.
    a, b = Simulation(Scenario(cows=8, seed=3)), Simulation(Scenario(cows=8, seed=3))
    a.step(600), b.step(600)
    b.herd.why[:] = 0
    b.herd.choice_p[:] = 0
    a.step(1800), b.step(1800)
    assert np.array_equal(a.herd.x, b.herd.x)


def test_troughs_and_shade_can_be_added_and_removed_while_it_runs(tmp_path):
    s = Simulation(Scenario(cows=6, seed=5))
    s.step(600)
    s.add_place("water", 500, 300)
    s.add_place("shade", 450, 100)
    assert len(s.pasture.waters) == 2 and s.herd.shade_fear.shape == (6, len(s.pasture.shade))
    s.step(600)
    s.save(tmp_path / "w.npz")
    back = Simulation.load(tmp_path / "w.npz")  # the edited world is part of the checkpoint
    assert len(back.pasture.waters) == 2 and len(back.pasture.shade) == len(s.pasture.shade)
    s.remove_place("water", 1)
    s.remove_place("shade", 0)
    s.step(600)
    assert len(s.pasture.waters) == 1 and s.herd.shade_fear.shape[1] == len(s.pasture.shade)
    with pytest.raises(ValueError):
        s.remove_place("water", 0)  # the ranch's own trough stays
    with pytest.raises(ValueError):
        s.add_place("water", 1e6, 0)


def test_cows_go_round_a_real_fence_through_its_gate():
    # A fence splits the field at x=300 with one open gate at y 190-210; the only trough is on the west side and the
    # herd starts on the east. Thirsty cows must walk through the gate, and nobody may cross the wire.
    fences = [[300, 0, 300, 190, 0], [300, 190, 300, 210, 1], [300, 210, 300, 400, 0]]
    s = Simulation(Scenario(cows=8, seed=2, pasture={"fences": fences}, start_box=[350, 50, 550, 350]))
    s.herd.water_owed[:] = 60.0  # all thirsty now
    px, py = s.herd.x.copy(), s.herd.y.copy()
    for _ in range(4 * 3600):
        s.step()
        h = s.herd
        crossed = (px - 300) * (h.x - 300) < 0
        assert not (crossed & ((h.y < 189) | (h.y > 211))).any(), "a cow went through the wire"
        px, py = h.x.copy(), h.y.copy()
    assert (s.herd.drunk_l > 0).sum() >= 6
