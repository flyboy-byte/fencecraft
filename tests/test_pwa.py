"""Phone-width ranch refresh, offline launch, and reconnect."""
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


@pytest.fixture
def phone_page(fresh_db, tmp_path):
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
                # The default 5 s is too short when three test groups share a busy computer: opening a new ranch missed it
                # 6 times in 40 (2026-12-23). A check that passes doesn't wait any longer for this.
                playwright.expect.set_options(timeout=30_000)
                yield playwright, page, url
        finally:
            if engine.poll() is None:
                engine.terminate()
                engine.wait(timeout=10)


def test_plain_map_never_requests_external_tiles_on_start(phone_page):
    playwright, page, url = phone_page
    tiles = []

    def record(route):
        tiles.append(route.request.url)
        route.abort()

    page.route("https://basemap.nationalmap.gov/**", record)
    page.route("https://tile.openstreetmap.org/**", record)
    page.goto(url)
    playwright.expect(page.locator("#summary")).to_have_text("0 head")
    assert not tiles
    # Selecting imagery later should still work. Never contact the actual provider in this test.
    page.evaluate("window.openPasture.map.basemap('aerial')")
    page.wait_for_function("window.openPasture.map.map.getLayoutProperty('aerial','visibility') === 'visible'")


def test_phone_pwa_reconnects_after_offline_launch(phone_page):
    playwright, page, url = phone_page
    page.goto(url)
    create_link = page.get_by_role("link", name="Make your own ranch")
    playwright.expect(create_link).to_be_visible()
    page.evaluate("""async () => {
        const worker = navigator.serviceWorker;
        if (worker.controller) return;
        await new Promise((resolve, reject) => {
            const timeout = setTimeout(() => reject(new Error("service worker did not take control")), 10000);
            worker.addEventListener("controllerchange", () => { clearTimeout(timeout); resolve(); }, {once: true});
        });
    }""")

    # Exercise a phone with the shell installed but no saved ranch, independent of how fast the
    # first online refresh finished relative to service worker activation.
    page.add_init_script("localStorage.removeItem('fencecraft-last-ranch'); localStorage.removeItem('fencecraft-last-mine')")
    page.context.set_offline(True)
    for path in ("/mine", "/"):
        page.goto(url + path, wait_until="domcontentloaded")
        playwright.expect(page.get_by_text("Ranch unavailable", exact=True)).to_be_visible()
        playwright.expect(page.locator('input[type="password"]')).not_to_be_visible()

    page.context.set_offline(False)
    page.get_by_role("button", name="Try again").click()
    playwright.expect(create_link).to_be_visible()

def test_slow_snapshot_coalesces_timer_and_tab_refreshes(phone_page):
    playwright, page, url = phone_page
    page.goto(url)
    playwright.expect(page.locator("#summary")).to_have_text("0 head")
    page.evaluate("() => window.openPasture.refreshing")
    result = page.evaluate("""async () => {
        const app = window.openPasture;
        clearInterval(app.timer);
        const fetch = window.fetch;
        let release;
        const gate = new Promise(resolve => { release = resolve; });
        let started = 0, active = 0, peak = 0;
        window.fetch = async (url, options) => {
            if (url !== "/api/state") return fetch(url, options);
            started++;
            peak = Math.max(peak, ++active);
            try {
                if (started === 1) await gate;
                return await fetch(url, options);
            } finally {
                active--;
            }
        };

        const poll = app.refresh();
        app.refresh();
        document.querySelector('[data-tab="herd"]').click();
        app.refresh(true);
        const beforeRelease = started;
        release();
        await poll;
        return {beforeRelease, started, peak};
    }""")
    assert result == {"beforeRelease": 1, "started": 2, "peak": 1}
    playwright.expect(page.locator("#panel")).to_be_visible()


def test_timed_out_snapshot_frees_the_next_read(phone_page):
    playwright, page, url = phone_page
    page.goto(url)
    playwright.expect(page.locator("#summary")).to_have_text("0 head")
    result = page.evaluate("""async () => {
        const app = window.openPasture;
        clearInterval(app.timer);
        await app.refreshing;
        const startTimer = window.setTimeout;
        const fetch = window.fetch;
        let stalled = false;
        window.setTimeout = (run, delay, ...args) => startTimer(run, delay === 12000 ? 40 : delay, ...args);
        window.fetch = async (url, options) => {
            if (url !== "/api/state" || stalled) return fetch(url, options);
            stalled = true;
            // Send headers immediately but stall while reading the response body.
            return {ok: true, status: 200, json: () => new Promise((resolve, reject) => {
                options.signal.addEventListener("abort", () => reject(options.signal.reason), {once: true});
            })};
        };
        try {
            await app.refresh();
            const notice = document.querySelector("#ranch-connection");
            const disconnected = document.querySelector("#base").textContent;
            const lastUpdate = notice.hidden ? "" : notice.textContent;
            window.setTimeout = startTimer;
            await app.refresh();
            const noticeCleared = notice.hidden;

            window.fetch = (url, options) => url === "/api/alerts" ?
                Promise.resolve(new Response("{}", {status: 503})) : fetch(url, options);
            app.setTab("alerts");
            await app.refreshing;
            const recovered = document.querySelector("#base").textContent;
            return {disconnected, lastUpdate, recovered, noticeCleared, panelFailureLeftMapCurrent: notice.hidden};
        } finally {
            window.setTimeout = startTimer;
            window.fetch = fetch;
        }
    }""")
    assert result.pop("lastUpdate").startswith("No signal · showing the ranch as of ")
    assert result == {"disconnected": "No connection", "recovered": "Base offline",
                      "noticeCleared": True, "panelFailureLeftMapCurrent": True}


@pytest.mark.parametrize("width", [390, 412])
def test_herd_search_keeps_focus_and_filters_without_a_network_round_trip(phone_page, tmp_path, width):
    playwright, page, url = phone_page
    page.set_viewport_size({"width": width, "height": 850})
    page.goto(url)
    playwright.expect(page.locator("#summary")).to_have_text("0 head")
    page.locator('[data-tab="herd"]').click()
    page.evaluate("() => window.openPasture.refreshing")
    page.evaluate("""async () => {
        const app = window.openPasture;
        clearInterval(app.timer);
        app.tab = 'herd';
        app.filter = '';
        app.state.collars = [
            {id: 1, name: 'Daisy', tag: '207', batt: 80, state: 0, flags: 1, last_rx: app.state.ranch_time},
            {id: 2, name: 'Clover', tag: '315', batt: 80, state: 0, flags: 1, last_rx: app.state.ranch_time},
        ];
        const {herdView} = await import('/views.js');
        app.panel.replaceChildren(...herdView(app).filter(Boolean));
        window.searchRequests = 0;
        window.fetch = () => { window.searchRequests++; return new Promise(() => {}); };
    }""")
    search = page.get_by_role("searchbox", name="Find an animal")
    search.focus()
    search.press_sequentially("Dai")
    playwright.expect(search).to_be_focused()
    playwright.expect(page.locator("#panel .item:visible .title")).to_have_text(["Daisy · 207"])
    assert page.evaluate("window.searchRequests") == 0
    # Changing the query and clearing it must restore rows, not filter an already reduced list.
    search.fill("315")
    playwright.expect(page.locator("#panel .item:visible .title")).to_have_text(["Clover · 315"])
    page.screenshot(path=str(tmp_path / f"herd-search-{width}.png"), full_page=True)
    assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
    search.fill("missing")
    playwright.expect(page.get_by_text("No animals match.", exact=True)).to_be_visible()
    search.fill("")
    playwright.expect(page.locator("#panel .item:visible .title")).to_have_count(2)
    playwright.expect(search).to_be_focused()
    assert page.evaluate("window.searchRequests") == 0


@pytest.mark.parametrize("width", [390, 412])
def test_phone_archived_paddock_records_open_from_more(phone_page, width):
    playwright, page, url = phone_page
    page.set_viewport_size({"width": width, "height": 850})
    from test_engine import square
    with httpx.Client(base_url=url) as client:
        token = client.post("/api/login", json={"password": "ranch-password"}).json()["token"]
        client.headers["Authorization"] = f"Bearer {token}"
        pad = client.post("/api/paddocks", json={"name": "Old North", "inclusion": square()}).json()["id"]
        sent = client.post(f"/api/paddocks/{pad}/send", json={"accept_warnings": True})
        assert sent.is_success, sent.text
        assert client.delete(f"/api/paddocks/{pad}").status_code == 204
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url)
    playwright.expect(page.locator("#summary")).to_have_text("0 head")
    page.locator('[data-tab="more"]').click()
    page.get_by_text("Reports and downloads", exact=True).click()
    page.get_by_role("button", name="Archived paddock records", exact=True).click()
    dialog = page.get_by_role("dialog", name="Archived paddock records")
    playwright.expect(dialog).to_be_visible()
    dialog.get_by_role("button", name="Old North").click()
    playwright.expect(dialog).not_to_be_visible()
    sheet = page.locator("#sheet")
    playwright.expect(sheet.get_by_text("Archived: retained for grazing records, not available for new plans. Dotted gray outline on the map.", exact=True)).to_be_visible()
    playwright.expect(sheet.locator("textarea")).to_be_disabled()
    playwright.expect(sheet.get_by_role("button", name="Edit shape", exact=True)).to_have_count(0)
    playwright.expect(sheet.get_by_role("link", name="Download this paddock's grazing record (CSV)")).to_be_visible()
    geometry = page.evaluate("() => window.openPasture.map.map.getSource('archive').serialize().data.features[0].geometry")
    assert geometry["type"] == "Polygon"
    assert geometry["coordinates"][0][0] == geometry["coordinates"][0][-1]
    assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
    sheet.get_by_role("button", name="Close", exact=True).click()
    assert page.evaluate("() => window.openPasture.map.map.getSource('archive').serialize().data.features") == []
    assert not errors


@pytest.mark.parametrize("width", [390, 412])
def test_saved_herd_is_searchable_offline_and_recovers(phone_page, width):
    playwright, page, url = phone_page
    page.set_viewport_size({"width": width, "height": 850})
    page.goto(url)
    playwright.expect(page.locator("#summary")).to_have_text("0 head")
    page.evaluate("""async () => {
        const app = window.openPasture;
        clearInterval(app.timer);
        await app.refreshing;
        app.state.collars = [
          {id: 1, name: 'Daisy', tag: '207', batt: 80, last_fix: app.state.ranch_time, lat: 34.05, lon: -106.9},
          {id: 2, name: 'Clover', tag: '315', batt: null},
          {id: 3, name: 'Retired', retired: true},
          {id: 4, name: 'Shelf', spare: true}
        ];
    }""")
    page.context.set_offline(True)
    page.locator('[data-tab="herd"]').click()
    saved = page.locator("#saved-herd")
    playwright.expect(saved.locator(".card")).to_have_count(2)
    playwright.expect(saved).to_contain_text("34.05000, -106.90000")
    playwright.expect(saved.locator("button")).to_have_count(0)
    search = saved.get_by_role("searchbox")
    search.fill("315")
    playwright.expect(saved).to_contain_text("Battery unknown")
    playwright.expect(saved).not_to_contain_text("Daisy")
    page.evaluate("() => window.openPasture.refresh(true)")
    playwright.expect(search).to_have_value("315")
    assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
    page.context.set_offline(False)
    page.evaluate("() => window.openPasture.refresh()")
    playwright.expect(saved).to_have_count(0)
    playwright.expect(page.locator("#ranch-connection")).to_be_hidden()


@pytest.mark.parametrize("width", [390, 412])
def test_planner_recovers_from_name_collision_without_starting_rotation(phone_page, width):
    playwright, page, url = phone_page
    from test_planner import OUTLINE
    page.set_viewport_size({"width": width, "height": 850})

    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    assert page.request.post(url + "/api/login", data={"password": "ranch-password"}).ok
    for name in ("South", "south 1"):
        result = page.request.post(url + "/api/paddocks", data={"name": name, "inclusion": OUTLINE})
        assert result.ok, result.text()
    assert page.request.post(url + "/api/marks", data={"kind": "water", "lon": -106.996, "lat": 34.004}).ok
    page.goto(url)
    playwright.expect(page.locator("#summary")).to_have_text("0 head")
    page.locator('[data-tab="fence"]').click()
    page.get_by_role("button", name="Plan grazing from a pasture").click(timeout=6000)
    dialog = page.get_by_role("dialog", name="Plan grazing")
    dialog.locator("select").select_option(label="South")
    dialog.get_by_text("Preview layouts").click()
    playwright.expect(dialog.get_by_text("Choose a different prefix.", exact=False)).to_be_visible()
    save = dialog.get_by_role("button", name="Save paddocks and review rotation")
    playwright.expect(save).to_have_count(0)
    dialog.get_by_label("Paddock name prefix").fill("Spring")
    dialog.get_by_text("Preview layouts").click()
    playwright.expect(dialog.get_by_text("New paddocks · Spring 1 through Spring 8")).to_be_visible()
    assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth")
    comparison = dialog.get_by_role("region", name="Compare GPS demand")
    playwright.expect(comparison.get_by_text("Around the water", exact=True)).to_be_visible()
    playwright.expect(comparison.locator("strong")).to_have_count(3)
    lanes = dialog.get_by_label("Try a shared lane to water")
    playwright.expect(lanes).not_to_be_checked()
    lanes.check()
    rest = dialog.get_by_label("Minimum rest days")
    rest.fill("8")
    dialog.get_by_text("Preview layouts").click()
    playwright.expect(dialog.get_by_text("Cows can stay on the shared lane", exact=False).first).to_be_visible()
    playwright.expect(comparison.locator("strong")).to_have_count(5)
    rest.fill("28")
    dialog.get_by_text("Preview layouts").click()
    playwright.expect(dialog.get_by_text("no 460 ft wide lane", exact=False).first).to_be_visible()
    playwright.expect(comparison.locator("strong")).to_have_count(3)
    dialog.get_by_text("View by paddock", exact=False).first.click()
    playwright.expect(dialog.get_by_text("Spring 8", exact=True).first).to_be_visible()
    assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth")
    save.first.click()
    playwright.expect(page.get_by_role("button", name="Start rotation")).to_be_visible()
    playwright.expect(page.locator(".steps li")).to_have_count(8)
    state = page.request.get(url + "/api/state").json()
    assert len(state["paddocks"]) == 10
    assert not state["rotation"] and not state["fence"]
    assert not errors


def test_planner_finds_the_most_paddocks_that_fit(phone_page):
    """A small pasture can't be cut into the eight paddocks the form starts with; one tap finds how many it can."""
    playwright, page, url = phone_page
    page.set_viewport_size({"width": 390, "height": 850})
    assert page.request.post(url + "/api/login", data={"password": "ranch-password"}).ok
    small = [[-107.0, 34.0], [-106.9968, 34.0], [-106.9968, 34.0036], [-107.0, 34.0036]]
    assert page.request.post(url + "/api/paddocks", data={"name": "Trap", "inclusion": small}).ok
    assert page.request.post(url + "/api/marks", data={"kind": "water", "lon": -106.9996, "lat": 34.0018}).ok
    page.goto(url)
    playwright.expect(page.locator("#summary")).to_have_text("0 head")
    page.locator('[data-tab="fence"]').click()
    page.get_by_role("button", name="Plan grazing from a pasture").click(timeout=6000)
    dialog = page.get_by_role("dialog", name="Plan grazing")
    dialog.locator("select").select_option(label="Trap")
    dialog.get_by_text("Preview layouts").click()
    dialog.get_by_role("button", name="Find the most that fits").click()
    playwright.expect(dialog.get_by_text("is the most that fits here", exact=False)).to_be_visible()
    assert int(dialog.get_by_label("Minimum rest days").input_value()) < 28
    playwright.expect(dialog.get_by_role("button", name="Save paddocks and review rotation").first).to_be_visible()
