import runpy
import sqlite3
from contextlib import closing
from pathlib import Path

import httpx
import pytest

export = runpy.run_path(str(Path(__file__).resolve().parents[1] / "tools" / "research-export.py"))["export"]


def test_archive_resumes_and_rolls_back_failed_export(tmp_path):
    archive = tmp_path / "research.db"
    observation_ids = [1, 2]
    count = 3
    fail_usage = False
    cursors = []

    def handle(request):
        if request.url.path == "/api/research/observations":
            after = int(request.url.params["after"])
            cursors.append(after)
            available = [item for item in observation_ids if item > after]
            rows = [{"id": available[0]}] if available else []
            return httpx.Response(200, json={"format": 1, "observations": rows,
                                             "next_after": available[0] if len(available) > 1 else None})
        if fail_usage:
            return httpx.Response(503)
        return httpx.Response(200, json={"format": 1, "usage": [
            {"day": "2026-11-29", "preset": "range", "action": "fence_sent", "count": count},
        ]})

    with httpx.Client(base_url="https://example.test", transport=httpx.MockTransport(handle)) as client:
        assert export(client, archive) == (2, 1)
        assert cursors == [0, 1]
        observation_ids.append(3)
        count = 4
        fail_usage = True
        with pytest.raises(httpx.HTTPStatusError):
            export(client, archive)
        with closing(sqlite3.connect(archive)) as db:
            assert db.execute("SELECT id FROM observation ORDER BY id").fetchall() == [(1,), (2,)]
            assert db.execute("SELECT value FROM metadata WHERE key='cursor'").fetchone() == ("2",)
            assert db.execute("SELECT count FROM usage").fetchone() == (3,)

        fail_usage = False
        assert export(client, archive) == (1, 1)
        assert export(client, archive) == (0, 1)
        assert cursors == [0, 1, 2, 2, 3]
        with closing(sqlite3.connect(archive)) as db:
            assert db.execute("SELECT id FROM observation ORDER BY id").fetchall() == [(1,), (2,), (3,)]
            assert db.execute("SELECT count FROM usage").fetchone() == (4,)
