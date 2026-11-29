"""Offline launch and reconnect through the installed app shell."""
import os
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_phone_pwa_reconnects_after_offline_launch(fresh_db, tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    chromium = shutil.which("chromium")
    if chromium is None:
        pytest.skip("install Chromium for the offline app check")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    env = {**os.environ, "OP_DB": fresh_db, "OP_PASSWORD": "ranch-password", "OP_AGENT_TOKEN": "agent-token",
           "OP_HOST": "127.0.0.1", "OP_PORT": str(port), "OP_PUBLIC": "1", "OP_SANDBOX": "1",
           "OP_APP_DIR": str(ROOT / "app" / "web")}

    with (tmp_path / "app.log").open("w") as log:
        engine = subprocess.Popen([sys.executable, "-m", "engine.main"], cwd=ROOT, env=env, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                try:
                    if httpx.get(url + "/healthz", timeout=2).is_success:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.2)
            else:
                pytest.fail("local engine did not become healthy")

            with playwright.sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=chromium, args=["--enable-unsafe-swiftshader"])
                page = browser.new_page(viewport={"width": 390, "height": 850})
                page.add_init_script('localStorage.setItem("seen-help", "1"); localStorage.setItem("background", "none")')
                page.goto(url)
                create_link = page.get_by_role("link", name="Make your own ranch")
                playwright.expect(create_link).to_be_visible()
                page.wait_for_function("navigator.serviceWorker.controller !== null")

                page.context.set_offline(True)
                for path in ("/mine", "/"):
                    page.goto(url + path, wait_until="domcontentloaded")
                    playwright.expect(page.get_by_text("Ranch unavailable", exact=True)).to_be_visible()
                    playwright.expect(page.locator('input[type="password"]')).not_to_be_visible()

                page.context.set_offline(False)
                page.get_by_role("button", name="Try again").click()
                playwright.expect(create_link).to_be_visible()
        finally:
            if engine.poll() is None:
                engine.terminate()
                engine.wait(timeout=10)
