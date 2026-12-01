"""Where and when each cow was pulsed, and playing the herd back."""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from engine import api
from engine.api import create_app
from engine.config import Settings
from test_engine import T0, Feed, login, square

ROOT = Path(__file__).resolve().parents[1]
PULSE = 3


def ranch(client):
    """Two collars over two hours: a fence, a pulse under it, a new fence, a pulse under that one."""
    h, feed = login(client), Feed(client)
    feed.send(feed.status(1000, T0), feed.status(1001, T0, lat=34.0520))
    assert client.post("/api/fences", json={"inclusion": square(), "accept_warnings": True}, headers=h).status_code == 200
    feed.send(*[feed.status(c, T0 + 600 * k, lat=34.0515 + 0.0001 * k) for k in range(1, 7) for c in (1000, 1001)])
    feed.send(feed.event(1000, T0 + 3000, PULSE, 1))
    assert client.post("/api/fences", json={"inclusion": square(d=0.0035), "accept_warnings": True},
                       headers=h).status_code == 200
    feed.send(*[feed.status(c, T0 + 600 * k, lat=34.0515 + 0.0001 * k) for k in range(7, 12) for c in (1000, 1001)])
    feed.send(feed.event(1000, T0 + 6650, PULSE, 2), feed.event(1001, T0 + 6700, PULSE, 1))
    feed.send(*[feed.status(c, T0 + 7200, lat=34.0527) for c in (1000, 1001)])  # newest last: it sets the ranch clock
    return h


@pytest.fixture
def client(fresh_db):
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token-123", tick_s=3600)
    with TestClient(create_app(settings)) as c:
        yield c


def test_a_cows_pulses_carry_time_place_and_the_fence_then(client):
    h = ranch(client)
    got = client.get("/api/collars/1000/track?hours=24", headers=h).json()
    assert [(p["t"], p["fence"], p["collar_id"]) for p in got["pulses"]] == [(T0 + 3000, 1, 1000), (T0 + 6650, 2, 1000)]
    assert abs(got["pulses"][0]["lat"] - 34.0515) < 1e-6 and abs(got["pulses"][0]["lon"] + 106.8985) < 1e-6
    recent = client.get("/api/collars/1000/track?hours=0.5", headers=h).json()["pulses"]
    assert [p["t"] for p in recent] == [T0 + 6650]


def test_history_gives_everything_to_play_back(client):
    h = ranch(client)
    got = client.get("/api/history?hours=24", headers=h).json()
    assert got["from"] == T0 and got["to"] >= T0 + 7200 and got["step_s"] < 600
    assert [c["id"] for c in got["collars"]] == [1000, 1001]
    times = [p[0] for p in got["collars"][0]["points"]]
    assert len(times) == 13 and times == sorted(times)
    assert [p["t"] for p in got["pulses"]] == [T0 + 3000, T0 + 6650, T0 + 6700]
    assert [f["version"] for f in got["fences"]] == [1, 2]
    # A stretch that starts after the second fence still gets the one in force.
    short = client.get("/api/history?hours=0.5", headers=h).json()
    assert [f["version"] for f in short["fences"]] == [2] and short["from"] >= T0 + 5400
    # Every cow has a place from the stretch's first moment: her last report before it.
    assert all(c["points"][0][0] <= short["from"] for c in short["collars"]) and len(short["collars"]) == 2
    assert client.get("/api/history").status_code == 401  # not a public ranch


def test_long_histories_are_thinned(client, monkeypatch):
    h = ranch(client)
    monkeypatch.setattr(api, "HISTORY_POINTS", 4)
    got = client.get("/api/history?hours=24", headers=h).json()
    assert got["step_s"] >= 1800
    points = got["collars"][0]["points"]
    assert len(points) <= 6 and points[-1][0] == T0 + 7200  # the newest position is kept


def test_a_history_with_too_many_fence_changes_says_where_they_start(client, monkeypatch):
    h = ranch(client)
    assert client.get("/api/history?hours=24", headers=h).json()["fences_from"] is None
    monkeypatch.setattr(api, "HISTORY_FENCES", 1)
    got = client.get("/api/history?hours=24", headers=h).json()
    assert [f["version"] for f in got["fences"]] == [2]
    assert got["fences_from"] == max(got["fences"][0]["active_from"], got["fences"][0]["created"]) > got["from"]


def test_an_empty_ranch_has_an_empty_history(client):
    got = client.get("/api/history", headers=login(client)).json()
    assert got["collars"] == [] and got["pulses"] == [] and got["fences"] == []


def test_phone_shows_a_cows_shocks_and_plays_the_herd_back(fresh_db, tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    chromium = shutil.which("chromium")
    if chromium is None:
        pytest.skip("install Chromium for the phone-width history check")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    env = {**os.environ, "OP_DB": fresh_db, "OP_PASSWORD": "ranch-password", "OP_AGENT_TOKEN": "agent-token-123",
           "OP_HOST": "127.0.0.1", "OP_PORT": str(port), "OP_PUBLIC": "1", "OP_SANDBOX": "1",
           "OP_APP_DIR": str(ROOT / "app" / "web")}
    with (tmp_path / "engine.log").open("w") as log:
        engine = subprocess.Popen([sys.executable, "-m", "engine.main"], cwd=ROOT, env=env, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 30
            while True:
                try:
                    httpx.get(f"{url}/healthz", timeout=2).raise_for_status()
                    break
                except httpx.HTTPError:
                    assert time.monotonic() < deadline
                    time.sleep(.2)
            with httpx.Client(base_url=url) as web:
                ranch(web)
            with playwright.sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=chromium, args=["--enable-unsafe-swiftshader"])
                page = browser.new_page(viewport={"width": 390, "height": 844})
                page.add_init_script('localStorage.setItem("seen-help", "1"); localStorage.setItem("background", "none")')
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(url)
                expect = playwright.expect
                page.get_by_role("button", name="Herd", exact=True).click()
                page.get_by_text("#1000", exact=True).click()
                sheet = page.locator("#sheet")
                expect(sheet).to_contain_text("2 shocks, last 1 day")
                expect(sheet.locator(".shock")).to_have_count(2)
                sheet.locator(".shock").last.click()  # the older one
                expect(page.locator(".maplibregl-popup-content")).to_contain_text("Shocked")
                expect(sheet.locator(".shock.on")).to_have_count(1)
                page.screenshot(path=str(tmp_path / "sheet.png"))
                sheet.get_by_role("button", name="Play back").click()
                bar = page.locator("#playbar")
                expect(bar).to_contain_text("Following #1000")
                expect(bar).to_contain_text("1 of 2 shocks")  # starts at the shock that was picked
                bar.get_by_role("button", name="Shock ›").click()
                expect(bar).to_contain_text("2 of 2 shocks")
                bar.get_by_role("button", name="Whole herd").click()
                expect(bar).to_contain_text("2 of 3 shocks")
                bar.get_by_role("slider").fill(str(T0))
                expect(bar).to_contain_text("0 of 3 shocks")
                bar.get_by_role("button", name="Play", exact=True).click()
                expect(bar).not_to_contain_text("0 of 3 shocks", timeout=15000)
                bar.get_by_role("button", name="Pause").click()
                bar.get_by_label("Stretch of history").select_option("168")
                expect(bar).to_contain_text("0 of 3 shocks")
                page.screenshot(path=str(tmp_path / "playback.png"))
                bar.get_by_role("button", name="Close playback").click()
                expect(bar).to_be_hidden()
                page.get_by_role("button", name="History", exact=True).click()
                expect(bar).to_contain_text("3 shocks")
                page.get_by_role("button", name="Fence", exact=True).click()
                expect(bar).to_be_hidden()
                assert not errors, errors
        finally:
            engine.terminate()
            engine.wait(timeout=10)
