from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from engine.api import create_app
from engine.config import Settings
from engine.resources import MIB, Capacity, ResourceBudget, cgroup_memory
from engine.sandbox_runner import Supervisor


def test_cgroup_budget_uses_inherited_memory_limits(tmp_path):
    parent = tmp_path / "slice"
    leaf = parent / "worker"
    leaf.mkdir(parents=True)

    def controls(path, *, current, high, hard):
        for name, value in (("current", current), ("high", high), ("max", hard)):
            (path / f"memory.{name}").write_text("max" if value is None else str(value * MIB))

    controls(tmp_path, current=900, high=None, hard=1000)
    controls(parent, current=270, high=None, hard=300)
    controls(leaf, current=100, high=180, hard=None)
    assert cgroup_memory("/slice/worker", tmp_path) == (100, 180, -2)

    controls(parent, current=120, high=120, hard=300)
    assert cgroup_memory("/slice/worker", tmp_path) == (100, 180, 0)

    controls(parent, current=100, high=120, hard=300)
    assert cgroup_memory("/slice/worker", tmp_path) == (100, 180, 20)


def test_headroom_requires_stable_recovery(tmp_path):
    capacity = Capacity(512, 600, None, None)
    budget = ResourceBudget(tmp_path, probe=lambda _: capacity)
    assert budget.check(0) == "low_disk"
    capacity = Capacity(2048, 600, 180, 180, 0)
    assert budget.check(5) == "low_memory"
    capacity = Capacity(2048, 600, 120, 180, 60)
    assert budget.check(10) == "low_memory"
    assert budget.check(20) is None


def test_sandbox_admission_and_reset_budget(fresh_db, tmp_path):
    app = create_app(Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                              public=True, sandbox=True, tick_s=3600))
    with TestClient(app) as client:
        assert client.post("/api/sandbox", json={}).status_code == 201
        assert client.post("/api/sandbox/reset", json={}).status_code == 200
        assert client.post("/api/sandbox/reset", json={}).status_code == 429

        budget = SimpleNamespace(check=lambda _: "low_disk", reading=None)
        supervisor = Supervisor(app.state.db, Settings(), Path("sim/ranches"), tmp_path, 2, budget=budget)
        closed = []
        with app.state.db.connection() as conn:
            name = conn.execute("SELECT schema_name FROM public.sandbox").fetchone()["schema_name"]
        supervisor.sessions[name] = SimpleNamespace(close=lambda *, save: closed.append(save))
        supervisor.tick()
        assert closed == [False]  # low disk never starts another checkpoint
        assert client.get("/api/sandbox").json()["state"] == "resource_limited"
        assert client.post("/api/sandbox/reset", json={}).status_code == 503
        assert client.get("/api/state").status_code == 200
        client.cookies.clear()
        denied = client.post("/api/sandbox", json={})
        assert denied.status_code == 503 and denied.headers["retry-after"] == "30"


def test_owner_capacity_status_distinguishes_a_stale_worker(fresh_db):
    app = create_app(Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                              public=True, sandbox=True, tick_s=3600))
    with TestClient(app) as client:
        path = "/api/operations/sandbox"
        assert client.get(path).status_code == 401
        assert client.post("/api/sandbox", json={"preset": "empty"}).status_code == 201
        assert client.get(path).status_code == 401
        assert client.post("/api/login", json={"password": "ranch-password"}).status_code == 200
        assert client.get(path).json()["capacity"] == {"checked_at": None, "state": "no_report"}
        with app.state.db.connection() as conn:
            conn.execute("INSERT INTO public.sandbox_capacity (limited) VALUES (false)")
        available = client.get(path)
        assert available.json()["capacity"]["state"] == "available"
        assert available.headers["cache-control"] == "no-store"
        with app.state.db.connection() as conn:
            conn.execute("UPDATE public.sandbox_capacity SET limited=true")
        result = client.get(path).json()
        assert result["capacity"]["state"] == "limited"
        assert result["capacity"]["checked_at"]
        assert result["registered"] == sum(result["ranches_by_state"].values()) == 1
        with app.state.db.connection() as conn:
            conn.execute("UPDATE public.sandbox_capacity SET checked_at=now()-interval '2 minutes'")
            conn.execute("UPDATE public.sandbox SET expires_at=now()-interval '1 minute'")
        result = client.get(path).json()
        assert result["capacity"]["state"] == "stale"
        assert result["registered"] == 0
