"""Read the actual firmware simulator through the Pi agent, engine and phone UI."""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from test_pwa import phone_page  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.native
def test_phone_five_collars(phone_page, tmp_path):  # noqa: F811
    from opsim.native import find_lib

    try:
        lib = find_lib()
    except FileNotFoundError:
        pytest.skip("build libopsim for the five-collar check")
    playwright, page, url = phone_page
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "OPSIM_LIB": str(lib), "OP_AGENT_TOKEN": "agent-token",
           "OP_PASSWORD": "ranch-password"}
    children = []

    def start(module, *args):
        with (tmp_path / (module + ".log")).open("w") as log:
            children.append(subprocess.Popen([sys.executable, "-m", module, *args], cwd=ROOT,
                                             env=env, stdout=log, stderr=subprocess.STDOUT))

    try:
        start("base_agent.main", "--radio", f"tcp://127.0.0.1:{port}", "--engine", url,
              "--db", str(tmp_path / "outbox.db"))
        start("opsim.run", "--cows", "5", "--days", "0.2", "--out", str(tmp_path / "sim"),
              "--base-port", str(port), "--engine", url, "--speed", "120", "--track-s", "0")
        page.goto(url)
        expect = playwright.expect
        expect(page.locator("#summary")).to_have_text("5 head", timeout=60000)
        page.locator('[data-tab="herd"]').click()
        page.get_by_role("button", name="Check collars", exact=True).click()
        ids = page.get_by_label("Expected collar IDs")
        ids.fill("1000 1001 1002 1003 1005")
        start_check = page.get_by_role("button", name="Start check")
        start_check.click()
        dialog = page.get_by_role("dialog", name="Check collars")
        expect(dialog).to_contain_text("Never heard")
        ids.fill("1000 1001 1002 1003 1004")
        start_check.click()
        expect(dialog).to_contain_text("0/5 reporting")
        expect(dialog).to_contain_text("5/5 reporting · 5/5 GPS · 5/5 on current fence", timeout=75000)
        assert dialog.evaluate("d => d.scrollWidth <= d.clientWidth")
        page.screenshot(path=str(tmp_path / "five.png"))

        # Make a real edit through the owner UI on this isolated simulator.
        assert page.request.post(url + "/api/login", data={"password": "ranch-password"}).ok
        page.reload()
        expect(page.locator("#summary")).to_have_text("5 head", timeout=30000)
        before = page.request.get(url + "/api/state").json()["fence"]["current"]
        page.locator('[data-tab="fence"]').click()
        page.get_by_text("Advanced: send a fence straight to the collars").click()
        page.get_by_role("button", name="Edit the herd's fence").click()
        page.get_by_label("Switch on").select_option("0")
        zone = 16 if before["zone_width_m"] == 15 else 15
        field = page.get_by_label("Warning zone (m)")
        field.fill(str(zone))
        field.blur()
        expect(page.locator("#panel")).to_contain_text("Activate on delivery")

        def send(label):
            with page.expect_response(lambda r: r.url == url + "/api/fences" and r.request.method == "POST") as result:
                page.get_by_role("button", name=label, exact=True).click()
            return result.value

        response = send("Send to collars")
        if response.status == 409 and response.json().get("warnings"):
            response = send("Send anyway")
        assert response.ok, response.text()
        version = response.json()["version"]
        assert version != before["version"]

        # A successful POST only queues the fence. Wait for every radio to report it running.
        expected = {i: version for i in range(1000, 1005)}
        deadline = time.monotonic() + 75
        while True:
            state = page.request.get(url + "/api/state").json()
            running = {c["id"]: c["fence_running"] for c in state["collars"]}
            if running == expected:
                break
            assert time.monotonic() < deadline, (running, expected)
            time.sleep(1)
        assert state["fence"]["current"]["version"] == version
        assert state["fence"]["current"]["zone_width_m"] == zone
    finally:
        for child in children:
            child.terminate()
        for child in children:
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
