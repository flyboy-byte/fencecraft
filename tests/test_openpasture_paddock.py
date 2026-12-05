"""PLAN F1: one OpenPasture paddock, as they wrote it, through a sandbox's own fence checks."""
import json
from pathlib import Path

from fastapi.testclient import TestClient

from engine.api import create_app
from engine.config import Settings

FIXTURE = Path(__file__).parent / "fixtures" / "openpasture" / "ames-paddock.geojson"
MINE = {"X-Ranch": "mine"}


def test_their_paddock_is_checked_saved_and_kept_and_bad_geometry_is_refused(fresh_db):
    feature = json.loads(FIXTURE.read_text())
    outer, *keep_outs = feature["geometry"]["coordinates"]
    paddock = {"name": "Ames", "inclusion": outer, "exclusions": keep_outs}
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token", sandbox=True, tick_s=3600)
    with TestClient(create_app(settings)) as client:
        assert client.post("/api/sandbox", json={"preset": "empty"}).status_code == 201
        check = client.post("/api/paddocks/validate", headers=MINE, json=paddock)
        assert check.status_code == 200 and check.json()["ok"], check.text
        saved = client.post("/api/paddocks", headers=MINE, json=paddock)
        assert saved.status_code == 201, saved.text
        [kept] = client.get("/api/paddocks", headers=MINE).json()
        # their corners, in their order or reversed, without moving any (the closing point may be dropped)
        flat = json.dumps(kept)
        assert all(str(v) in flat for ring in [outer, *keep_outs] for point in ring for v in point), flat
        crossed = [outer[0], outer[2], outer[1], outer[3]]  # a bow tie
        bad = client.post("/api/paddocks", headers=MINE, json={"name": "Bad", "inclusion": crossed})
        assert bad.status_code != 201
        assert len(client.get("/api/paddocks", headers=MINE).json()) == 1
