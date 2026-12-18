"""PLAN A5: one move workflow as a rancher sees it on a phone. Collars are played by hand (test_herd_move.Ranch);
the browser reads a real engine on the same database. Screenshots land in runs/phone-walk/<width>-<step>.png."""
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

from engine import rotation
from engine.api import create_app
from engine.config import Settings
from test_herd_move import COWS, IN_NEW, IN_OLD, NEW, OLD, Ranch

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "runs" / "phone-walk"


@pytest.mark.parametrize("width", [390, 412])
def test_phone_walk(fresh_db, tmp_path, width):
    playwright = pytest.importorskip("playwright.sync_api")
    chromium = shutil.which("chromium")
    if chromium is None:
        pytest.skip("install Chromium for the phone walk")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    # tick_s is long: the walk runs the ranch's jobs itself, one report at a time.
    env = {**os.environ, "OP_DB": fresh_db, "OP_PASSWORD": "ranch-password", "OP_AGENT_TOKEN": "agent-token-123",
           "OP_HOST": "127.0.0.1", "OP_PORT": str(port), "OP_TICK_S": "3600", "OP_APP_DIR": str(ROOT / "app" / "web")}
    settings = Settings(db=fresh_db, password="ranch-password", agent_token="agent-token-123", tick_s=3600)
    SHOTS.mkdir(parents=True, exist_ok=True)
    with TestClient(create_app(settings)) as client, (tmp_path / "engine.log").open("w") as log:
        ranch = Ranch(client)
        ids = {}
        for name, ring in (("West", OLD), ("East", NEW)):
            made = client.post("/api/paddocks", json={"name": name, "inclusion": ring}, headers=ranch.h)
            assert made.status_code == 201, made.text
            ids[name] = made.json()["id"]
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
            with playwright.sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=chromium, args=["--enable-unsafe-swiftshader"])
                page = browser.new_page(viewport={"width": width, "height": 850}, service_workers="block")
                page.add_init_script('localStorage.setItem("seen-help", "1"); localStorage.setItem("background", "none")')
                walk(playwright.expect, page, url, ranch, ids, width)
                browser.close()
        finally:
            engine.terminate()
            engine.wait(timeout=10)


def walk(expect, page, url, ranch, ids, width):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("dialog", lambda dialog: dialog.accept())
    page.goto(url)
    page.locator("#password").fill("ranch-password")
    page.get_by_role("button", name="Log in").click()
    expect(page.locator("#app")).to_be_visible()
    panel = page.locator("#panel")

    def look(step):
        page.reload()
        page.get_by_role("button", name="Fence", exact=True).click()
        expect(panel).to_contain_text("Paddocks")
        page.screenshot(path=str(SHOTS / f"{width}-{step}.png"))
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), step

    def controls(button):
        panel.get_by_text("Move controls", exact=True).click()
        panel.get_by_role("button", name=button).click()

    # 1. A move scheduled for later, then cancelled: the old fence is requested again.
    ranch.start(delay_s=3600, paddock_id=ids["East"], inclusion=[])
    look("1-scheduled")
    expect(panel.get_by_role("heading", name="Moving to East")).to_be_visible()
    expect(panel.get_by_role("status")).to_contain_text("Opens")
    controls("Cancel move")
    expect(panel).to_contain_text("The old fence was requested again")
    for _ in range(2):
        ranch.turn()
    look("2-cancelled")

    # 2. One collar goes quiet, another is across but hasn't confirmed the new fence yet.
    ranch.start(paddock_id=ids["East"], inclusion=[])
    ranch.turn(1300)
    ranch.turn()
    ranch.silent = {COWS[9]}
    ranch.walk(COWS[:9], IN_NEW)
    for _ in range(6):
        ranch.turn()
    late = COWS[8]
    ranch.report()
    ranch.advance()  # sent, but this time `late` doesn't take it
    ranch.runs[late] = ranch.runs[COWS[9]]
    ranch.report()
    ranch.advance()
    look("3-silent-and-late")
    expect(panel.get_by_role("status")).to_contain_text("confirmed on the new fence")
    expect(panel).to_contain_text("Last heard")

    scheduled_delays = page.evaluate("""async () => {
      const {MoveHerd} = await import("/move.js");
      const app = {state: {}};
      const move = new MoveHerd(app);
      move.draft = {paddock: {id: 1}, lane: [], delay: -6, mode: "open", share: .9};
      return ["2026-03-08T01:00:00Z", "2026-11-01T00:00:00Z", "2026-01-10T12:55:00Z"].map((time) => {
        app.state.ranch_time = Date.parse(time) / 1000;
        return move.body().delay_s;
      });
    }""")
    assert scheduled_delays == [11 * 3600, 13 * 3600, 24 * 3600 + 300]

    # Herd and cow views use the same move evidence, with a route back to the controls.
    snapshots = ranch.c.get("/api/state", headers=ranch.h).json()["collars"]
    silent_name = next(c["name"] for c in snapshots if c["id"] == COWS[9])
    page.get_by_role("button", name="Herd", exact=True).click()
    expect(panel.get_by_role("heading", name="Move to East")).to_be_visible()
    panel.get_by_role("button", name="Collars to check", exact=False).click()
    expect(panel.get_by_role("button", name="Show all cattle")).to_be_visible()
    panel.locator(".list .item").filter(has_text=silent_name).click()
    sheet = page.locator("#sheet")
    expect(sheet.get_by_role("heading", name="Move to East")).to_be_visible()
    expect(sheet).to_contain_text("No recent position")
    expect(sheet).to_contain_text("Reported speed")
    sheet.get_by_role("button", name="Open move").click()
    expect(panel.get_by_role("heading", name="Moving to East")).to_be_visible()

    # 3. Closed by hand: the herd's paddock is East.
    controls("Close now")
    expect(panel).to_contain_text("Finished: move to East")
    look("4-closed")

    # 4. A rotation leg back to West: the stay starts only when that move is over.
    ranch.silent = set()
    ranch.obey()
    ranch.report()
    ranch.post("rotation", {"steps": [{"paddock_id": ids["East"], "days": 1}, {"paddock_id": ids["West"], "days": 2}],
                            "loop": True, "accept_warnings": True}, expect=201)
    with ranch.db() as conn:
        rotation.advance(conn)
    ranch.turn(86400 + 600)
    with ranch.db() as conn:
        rotation.advance(conn)
    ranch.turn(1300)
    look("5-rotation-moving")
    expect(panel.get_by_role("heading", name="Guiding to West")).to_be_visible()
    ranch.walk(COWS, IN_OLD)
    for _ in range(8):
        ranch.turn()
    with ranch.db() as conn:
        rotation.advance(conn)
    look("6-rotation-staying")
    expect(panel).to_contain_text("Finished: move to West")
    assert not errors, errors
