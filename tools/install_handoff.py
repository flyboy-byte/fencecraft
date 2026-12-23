"""Browser leg of install_check.sh. Only run against its disposable Compose projects."""
import re
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def check_handoff(browser, url, password, switch):
    # Keep one browser context, including cookies, service worker and local storage.
    context = browser.new_context(base_url=url)
    context.route("**/*", lambda r: r.continue_() if r.request.url.startswith(url + "/") else r.abort())

    def open_ranch(practice, expected, absent):
        page = context.new_page()
        page.goto("/", wait_until="domcontentloaded")
        page.locator("#password:visible, #summary:visible").first.wait_for()
        if page.locator("#password").is_visible():
            page.locator("#password").fill(password)
            page.locator("#password").press("Enter")
        expect(page.locator("#summary")).to_have_text(heads if practice else "0 head", timeout=30000)
        response = context.request.get("/api/state")
        assert response.ok, response.status
        state = response.json()
        assert bool(state["collars"]) == practice
        names = {pad["name"] for pad in state["paddocks"]}
        assert absent not in names, names
        if expected:
            assert expected in names, names
        else:
            assert not names, names
        page.get_by_role("button", name="Fence", exact=True).click()
        if expected:
            expect(page.get_by_text(expected, exact=True).first).to_be_visible()
        expect(page.get_by_text(absent, exact=True)).to_have_count(0)
        return page, state

    def save(page, name, ring):
        response = context.request.post("/api/paddocks", data={"name": name, "inclusion": ring})
        assert response.ok, response.text()
        page.reload(wait_until="domcontentloaded")
        page.get_by_role("button", name="Fence", exact=True).click()
        expect(page.get_by_text(name, exact=True).first).to_be_visible(timeout=15000)
        page.close()

    heads = re.compile(r"[1-9]\d* head")
    practice, own = "Practice west", "Own north"
    page, state = open_ranch(True, None, own)
    ring = state["fence"]["current"]["rings"][0]
    save(page, practice, ring)
    switch(False)
    page, _ = open_ranch(False, None, practice)
    save(page, own, ring)
    switch(True)
    page, _ = open_ranch(True, practice, own)
    page.close()
    switch(False)
    page, _ = open_ranch(False, own, practice)
    page.close()
    context.close()
    print("handoff OK: only practice had collars and both ranches retained their own paddock")


def main():
    folder, name, port = sys.argv[1:]
    deploy = Path(folder) / "deploy"
    password = next(line.split("=", 1)[1] for line in (deploy / ".env").read_text().splitlines()
                    if line.startswith("OP_PASSWORD="))

    def compose(practice, *args):
        project = name if practice else name + "-own"
        profile = ["--profile", "sim"] if practice else []
        subprocess.run(["docker", "compose", "-p", project, *profile, *args], cwd=deploy, check=True)

    def switch(practice):
        compose(not practice, "down")
        compose(practice, "up", "-d", "--no-build", "--wait", "--wait-timeout", "180")

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        check_handoff(browser, f"http://127.0.0.1:{port}", password, switch)
        browser.close()


if __name__ == "__main__":
    main()
