"""On a phone: save paddocks, put the herd in one, move it to another along a lane, cancel a move, close one."""
import shutil
from pathlib import Path

import pytest

from test_pwa import phone_page  # noqa: F401  (the fixture: a local engine and a phone-sized browser)

WEB = Path(__file__).resolve().parents[1] / "app" / "web"


def test_phone_saves_paddocks_and_moves_the_herd_between_them(phone_page, tmp_path):  # noqa: F811
    playwright, page, url = phone_page
    expect = playwright.expect
    errors, dialogs = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url)
    page.get_by_role("link", name="Make your own ranch").click()
    page.get_by_label("Starting ranch").select_option("empty")  # no simulator: the move waits for reports
    page.get_by_role("button", name="Create ranch").click()
    page.get_by_role("button", name="Fence", exact=True).click()
    panel = page.locator("#panel")
    expect(panel).to_contain_text("No saved paddocks yet")

    def at(fx, fy):
        box = page.locator("#map").bounding_box()
        return box["x"] + box["width"] * fx, box["y"] + box["height"] * fy

    def draw(*corners):
        page.wait_for_timeout(1200)  # the map settles
        for corner in corners:
            page.mouse.click(*at(*corner))
            page.wait_for_timeout(300)

    def paddock(name, *corners):
        panel.get_by_role("button", name="+ Draw a paddock").click()
        expect(panel).to_contain_text("Saving a paddock sends nothing")
        panel.get_by_label("Name").fill(name)
        draw(*corners)
        expect(panel).to_contain_text("A collar can hold this paddock")
        panel.get_by_role("button", name="Save paddock").click()
        expect(panel.get_by_role("button", name=f"Edit {name}")).to_be_visible()

    def herd_here(name):
        return panel.locator(".paddocks .item", has_text=name).get_by_text("Herd here")

    # Keep the map where it is when the first fence arrives, so places on the screen stay places on the ranch.
    page.wait_for_function("window.openPasture.map")
    page.evaluate("window.openPasture.map.fitted = true")
    paddock("West", (.08, .45), (.34, .45), (.34, .8), (.08, .8))
    expect(panel.get_by_role("button", name="Move herd here")).to_be_disabled()  # no fence yet: nowhere to move from

    panel.get_by_role("button", name="Edit West").click()
    page.once("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.accept()))
    panel.get_by_role("button", name="Put the herd here now").click()
    expect(herd_here("West")).to_be_visible()
    assert "no cues until they walk in" in dialogs[-1]

    paddock("East side", (.54, .45), (.8, .45), (.8, .8), (.54, .8))
    panel.get_by_role("button", name="Move herd here").click()
    expect(panel.get_by_role("heading", name="Move herd to East side")).to_be_visible()
    expect(panel).to_contain_text("doesn't touch the herd's paddock")
    start = panel.get_by_role("button", name="Start move")
    expect(start).to_be_disabled()
    draw((.27, .55), (.61, .55), (.61, .7), (.27, .7))
    expect(panel).to_contain_text("The opened fence (dashed) switches on")
    assert page.locator(".vertex:not(.mid)").count() == 4  # only the lane is drawn
    page.screenshot(path=str(tmp_path / "setup.png"))
    expect(start).to_be_enabled()
    start.click()

    expect(panel.get_by_role("heading", name="Moving to East side")).to_be_visible()
    expect(panel.get_by_role("status")).to_contain_text("Opens")
    expect(panel.get_by_role("button", name="Move herd here")).to_be_disabled()
    page.screenshot(path=str(tmp_path / "opening.png"))
    page.get_by_role("button", name="Map", exact=True).click()
    expect(page.locator("#ranch-brief")).to_contain_text("Moving to East side")
    page.locator("#ranch-brief").get_by_role("button", name="Moving to East side").click()

    panel.get_by_text("Move controls", exact=True).click()
    page.once("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.dismiss()))
    panel.get_by_role("button", name="Cancel move").click()
    expect(panel.get_by_role("heading", name="Moving to East side")).to_be_visible()
    page.once("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.accept()))
    panel.get_by_role("button", name="Cancel move").click()
    expect(panel).to_contain_text("Cancelled: move to East side")
    expect(panel).to_contain_text("The old fence was requested again")
    assert all("send the old fence again" in text for text in dialogs[-2:]), dialogs
    expect(herd_here("West")).to_be_visible()  # still in West

    # Again, closed by hand: the herd ends up in East side.
    panel.get_by_role("button", name="Move herd here").click()
    expect(panel).to_contain_text("doesn't touch the herd's paddock")
    draw((.27, .55), (.61, .55), (.61, .7), (.27, .7))
    expect(panel).to_contain_text("The opened fence (dashed) switches on")
    panel.get_by_role("button", name="Start move").click()
    expect(panel.get_by_role("heading", name="Moving to East side")).to_be_visible()
    panel.get_by_text("Move controls", exact=True).click()
    page.once("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.accept()))
    panel.get_by_role("button", name="Close now").click()
    expect(panel).to_contain_text("Finished: move to East side")
    assert "Give everyone the new paddock now?" in dialogs[-1]
    expect(herd_here("East side")).to_be_visible()
    page.screenshot(path=str(tmp_path / "moved.png"))
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert not errors, errors


@pytest.mark.parametrize("width,path", [(390, "/"), (412, "/mine")])
def test_phone_move_card_distinguishes_arrival_delivery_and_silence(width, path):
    # The actual UI module and stylesheet, with one ranch snapshot. No database, radio, maps or network.
    playwright = pytest.importorskip("playwright.sync_api")
    chromium = shutil.which("chromium")
    if chromium is None:
        pytest.skip("install Chromium for the phone move card")
    with playwright.sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chromium)
        page = browser.new_page(viewport={"width": width, "height": 850})
        expect = playwright.expect
        errors, writes = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))
        def load_app(route):
            if route.request.url.endswith((".js", ".css")):
                route.fulfill(path=str(WEB / route.request.url.rsplit("/", 1)[-1]))
                return
            route.fulfill(content_type="text/html", body=(
                '<meta name="viewport" content="width=device-width, initial-scale=1">'
                # the app's panel padding: the pinned buttons reach out over it
                '<link rel="stylesheet" href="/app.css"><main style="padding:8px 16px 32px"></main>'
            ))

        def failed_cancel(route):
            writes.append(route.request.headers.get("x-ranch"))
            route.fulfill(status=409, json={"detail": "Refresh the move and try again"})

        page.route("https://fencecraft.test/**", load_app)
        page.route("https://fencecraft.test/api/move/cancel", failed_cancel)
        page.goto("https://fencecraft.test" + path)
        page.evaluate("""async () => {
            const {MoveHerd} = await import("/move.js");
            const panel = document.querySelector("main");
            const plan = {
                state: "running", stage: "closing", mode: "guide", name: "East pasture",
                total: 3, across: 3, dest: 11, begin: 3000, open: 11,
                reason: "Final fence sent", loose_if_closed: 2,
                cows: [
                    {id: 1, name: "Clover", running: 11, position: "across", report_fresh: true, status_fresh: true, last_rx: 9999},
                    {id: 2, name: "Juniper", running: 10, position: "unknown", report_fresh: false, status_fresh: false, last_rx: 2800},
                    {id: 3, name: "Hazel", running: 11, position: "across", report_fresh: true, status_fresh: false, last_rx: 9999},
                ],
            };
            const app = {
                state: {ranch_time: 10000, report_interval_min: 10, move: plan},
                snapshotStale: false, sandboxWaiting: () => false, refresh: () => {},
                show: (id) => { window.shown = id; },
            };
            const move = new MoveHerd(app, {render: () => panel.replaceChildren(move.card())});
            window.ranch = {app, move, plan};
            move.tab.render();
        }""")
        expect(page.get_by_role("status")).to_have_text("1 of 3 confirmed on the new fence")
        expect(page.get_by_text("2 of 3 observed across from recent positions.")).to_be_visible()
        expect(page.get_by_text("1 collar needs a fresh report.", exact=False)).to_be_visible()
        juniper = page.get_by_role("listitem").filter(has_text="Juniper")
        expect(juniper).to_contain_text("Last heard 2 h ago")
        expect(juniper).to_contain_text("No recent position")
        page.get_by_role("button", name="Show Juniper on map").click()
        assert page.evaluate("window.shown") == 2

        page.get_by_text("Move controls", exact=True).click()
        page.wait_for_function("ranch.move.recoveryOpen")  # <details> toggle fires after the click
        cancel = page.get_by_role("button", name="Cancel move")
        page.evaluate("ranch.app.state.base = {online:false}; ranch.move.tab.render()")
        notice = page.get_by_role("alert")
        expect(notice).to_contain_text("Base · offline")
        expect(notice).to_contain_text("Stored fences can still activate")
        expect(cancel).to_be_enabled()
        dialogs = []
        page.once("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
        cancel.click()
        assert "Base · offline" in dialogs[-1] and not writes
        page.evaluate("""() => {
            ranch.app.state.bases = [{id:'barn',online:true,radio_connected:false},
                                     {id:'well',online:true,radio_connected:true,downlink_ok:false}];
            ranch.move.tab.render();
        }""")
        expect(notice).to_contain_text("barn · radio disconnected")
        expect(notice).to_contain_text("well · fence updates unconfirmed")
        page.evaluate("ranch.app.snapshotStale = true; ranch.move.tab.render()")
        expect(cancel).to_be_disabled()
        expect(notice).to_have_count(0)
        page.evaluate("ranch.app.state.bases = [{online:true,radio_connected:true,downlink_ok:true}]")
        expect(page.get_by_role("status")).to_have_text("Updates paused · last known status")
        page.evaluate("ranch.app.snapshotStale = false; ranch.move.tab.render()")
        page.once("dialog", lambda dialog: dialog.accept())
        cancel.click()
        expect(page.get_by_role("alert")).to_have_text("Refresh the move and try again")
        assert writes == (["mine"] if path == "/mine" else [None])
        page.evaluate("""() => {
            Object.assign(ranch.plan.cows[1], {running: 11, position: "across", report_fresh: true, status_fresh: true});
            ranch.move.tab.render();
        }""")
        expect(page.get_by_role("status")).to_have_text("2 of 3 confirmed on the new fence")
        page.evaluate("""() => {
            ranch.move.draft = {
                paddock: {name: "East pasture"}, mode: "guide", lane: [], history: [],
                delay: 0, version: 6, report: 0, check: {ok: true},
            };
            document.querySelector("main").replaceChildren(...ranch.move.editor().filter(Boolean));
        }""")
        if path == "/mine":
            page.get_by_text("Simulation settings", exact=True).click()
            expect(page.get_by_label("Reports during the move")).to_be_visible()
        else:
            expect(page.get_by_text("Simulation settings", exact=True)).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        assert not errors, errors


def test_a_named_opening_that_has_slipped_to_another_day_is_shown_again_before_sending():
    playwright = pytest.importorskip("playwright.sync_api")
    chromium = shutil.which("chromium")
    if chromium is None:
        pytest.skip("install Chromium for the phone move card")
    with playwright.sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chromium)
        page = browser.new_page()
        sent = []

        def load_app(route):
            url = route.request.url
            if url.endswith("/api/move"):
                sent.append(route.request.post_data)
                route.fulfill(status=201, json={})
            elif url.endswith(".js"):
                route.fulfill(path=str(WEB / url.rsplit("/", 1)[-1]))
            else:
                route.fulfill(content_type="text/html", body="<main></main><div id=toast></div>")

        page.route("https://fencecraft.test/**", load_app)
        page.goto("https://fencecraft.test/")
        again = page.evaluate("""async () => {
            const {MoveHerd} = await import("/move.js");
            // 5:39 AM Mountain standard time; reports every 10 minutes, so 6 AM needs 20 minutes' notice.
            const app = {state: {ranch_time: Date.UTC(2026, 11, 4, 12, 39) / 1000, report_interval_min: 10}};
            const move = new MoveHerd(app, {render: () => {}});
            let again = 0;
            move.changed = () => { again++; };
            move.draft = {paddock: {id: 1, name: "East"}, delay: -6, lane: [], mode: "open", share: .9};
            move.draft.opensAt = app.state.ranch_time + move.body().delay_s;
            app.state.ranch_time += 120;
            await move.send(false);
            return again;
        }""")
        assert again == 1 and not sent
        browser.close()
