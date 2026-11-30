from fastapi.testclient import TestClient

from engine import moves
from engine.api import create_app
from engine.config import Settings
from engine.db import SandboxDatabase, set_ranch_clock

MINE = {"X-Ranch": "mine"}


def rectangle(west):
    south = 34.05
    return [[west, south], [west + .003, south], [west + .003, south + .003], [west, south + .003]]


def test_stages_wait_for_each_collar_and_stop_on_manual_change(fresh_db):
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token",
                        public=True, sandbox=True, tick_s=3600)
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.get("/api/move").status_code == 404
        assert client.post("/api/sandbox", json={}).status_code == 201
        d = app.state.db
        with d.connection() as conn:
            row = conn.execute("UPDATE public.sandbox SET runner_state='paused' "
                               "RETURNING schema_name, browser_hash").fetchone()
        ranch = SandboxDatabase(d, row["schema_name"], row["browser_hash"])
        with ranch.connection() as conn:
            conn.execute("INSERT INTO collar (id, name) VALUES (1000, 'Cow 1'), (1001, 'Cow 2')")
            set_ranch_clock(conn, 1780000800, paused=True, sandbox=True, heartbeat=True)

        def fence(name, west):
            response = client.post("/api/fences", headers=MINE,
                                   json={"name": name, "inclusion": rectangle(west), "accept_warnings": True})
            assert response.status_code == 200, response.text
            return response.json()["version"]

        meadow = fence("Meadow", -106.900)
        creek = fence("Creek", -106.899)
        payload = {"stages": [{"version": meadow, "hold_s": 300}, {"version": creek, "hold_s": 0}]}
        assert client.post("/api/move", headers=MINE, json=payload).status_code == 201
        assert client.post("/api/move", headers=MINE, json=payload).status_code == 409

        def advance(at=None, confirmed=()):
            with ranch.connection() as conn:
                if at is not None:
                    set_ranch_clock(conn, at, paused=True, sandbox=True, heartbeat=True)
                for collar in confirmed:
                    conn.execute("UPDATE collar SET fence_running=%s WHERE id=%s",
                                 (stage["version"], collar))
                moves.advance(conn)
            return client.get("/api/move", headers=MINE).json()

        first = advance()
        stage = first["issued"]
        assert first["index"] == 0 and stage["activate_at"] == 1780002000
        assert "Waiting for 1 collar" in advance(stage["activate_at"], (1000,))["reason"]
        assert stage["eligible_at"] is None
        late = stage["activate_at"] + 400
        confirmed = advance(late, (1001,))
        assert confirmed["index"] == 0
        assert confirmed["issued"]["confirmed_at"] == late
        assert confirmed["issued"]["eligible_at"] == late + 300
        assert advance(late + 299)["index"] == 0
        with ranch.connection() as conn:
            conn.execute("UPDATE collar SET fence_running=0 WHERE id=1001")
        assert advance(late + 300)["issued"]["confirmed_at"] is None
        regained = late + 301
        assert advance(regained, (1001,))["issued"]["eligible_at"] == regained + 300
        assert advance(regained + 299)["index"] == 0
        second = advance(regained + 300)
        assert second["index"] == 1 and second["issued"]["version"] != stage["version"]
        assert client.get("/api/fences", headers=MINE).json()[0]["name"] == "Creek"

        manual = fence("Operator override", -106.898)
        assert manual != second["issued"]["version"]
        stopped = advance()
        assert stopped["state"] == "stopped"
        assert "different fence" in stopped["reason"]

        assert client.post("/api/move", headers=MINE, json={"stages": [
            {"version": meadow, "hold_s": 0}, {"version": creek, "hold_s": 0},
        ]}).status_code == 201
        stage = advance()["issued"]
        stage = advance(stage["activate_at"], (1000, 1001))["issued"]
        assert advance(stage["activate_at"], (1000, 1001))["state"] == "complete"

        assert client.get("/api/fences").json() == []
        client.cookies.clear()
        assert client.get("/api/move", headers=MINE).status_code == 404
