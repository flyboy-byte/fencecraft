import runpy
import sqlite3
from contextlib import closing
from pathlib import Path

import httpx
import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
export = runpy.run_path(str(TOOLS / "research-export.py"))["export"]
inspect = runpy.run_path(str(TOOLS / "research-coverage.py"))["inspect"]


def test_archive_coverage_reports_only_gaps_inside_each_run(tmp_path):
    archive = tmp_path / "research.db"
    samples = [
        {"id": i, "source": source, "run_key": run, "ranch_hour": hour}
        for i, (source, run, hour) in enumerate(
            [("sandbox", "a", 10), ("sandbox", "b", 20), ("sandbox", "a", 13),
             ("live_demo", "live", 44), ("live_demo", "live", 45)], start=1)
    ]

    def respond(request):
        if request.url.path.endswith("/observations"):
            return httpx.Response(200, json={"format": 1, "observations": samples, "next_after": None})
        return httpx.Response(200, json={"format": 1, "usage": []})

    with httpx.Client(base_url="https://example.test", transport=httpx.MockTransport(respond)) as client:
        export(client, archive)
    result = inspect(archive)
    assert result["last_success_utc"] and result["cursor"] == 5
    expected = [("live_demo", 1, 2, 0, 0), ("sandbox", 2, 3, 2, 1)]
    assert [(s["source"], s["runs"], s["observed_hours"], s["interior_missing_hours"], s["runs_with_gaps"])
            for s in result["sources"]] == expected

    with closing(sqlite3.connect(archive)) as conn, conn:
        conn.execute("UPDATE metadata SET value='900' WHERE key='cursor'")
    with pytest.raises(ValueError, match="cursor"):
        inspect(archive)
