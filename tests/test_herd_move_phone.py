"""On a phone: set up a herd move, watch it, close it and cancel one."""
import shutil

import psycopg

from test_pwa import phone_page  # noqa: F401  (the fixture: a local engine and a phone-sized browser)


def test_phone_makes_watches_and_cancels_a_move(phone_page, tmp_path):  # noqa: F811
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

    def at(fx, fy):
        box = page.locator("#map").bounding_box()
        return box["x"] + box["width"] * fx, box["y"] + box["height"] * fy

    def draw(*corners):
        page.wait_for_timeout(1200)  # the map settles
        for corner in corners:
            page.mouse.click(*at(*corner))
            page.wait_for_timeout(300)

    expect(panel.get_by_role("button", name="Move herd")).to_have_count(0)  # no fence yet
    # Keep the map where it is when the first fence arrives, so places on the screen stay places on the ranch.
    page.wait_for_function("window.openPasture.map")
    page.evaluate("window.openPasture.map.fitted = true")
    panel.get_by_role("button", name="Draw new").click()
    draw((.08, .45), (.34, .45), (.34, .8), (.08, .8))
    panel.get_by_label("Switch on").select_option("0")
    panel.get_by_role("button", name="Send to collars").click()
    expect(panel.get_by_role("button", name="Move herd")).to_be_visible()

    panel.get_by_role("button", name="Move herd").click()
    start = panel.get_by_role("button", name="Start move")
    expect(start).to_be_disabled()
    draw((.54, .45), (.8, .45), (.8, .8), (.54, .8))
    expect(panel).to_contain_text("draw a lane between them")
    expect(start).to_be_disabled()
    panel.get_by_role("button", name="Lane").click()
    draw((.27, .55), (.61, .55), (.61, .7), (.27, .7))
    expect(panel).to_contain_text("The opened fence (dashed) switches on")
    expect(panel).to_contain_text("New paddock:")
    assert page.locator(".vertex:not(.mid)").count() == 8  # every tap landed on the map
    panel.get_by_label("Name").fill("East side")
    page.screenshot(path=str(tmp_path / "setup.png"))
    expect(start).to_be_enabled()
    start.click()

    expect(panel.get_by_role("heading", name="Moving to East side")).to_be_visible()
    expect(panel).to_contain_text("The fence opens")
    expect(panel.get_by_role("button", name="Move herd")).to_have_count(0)
    page.screenshot(path=str(tmp_path / "opening.png"))
    page.get_by_role("button", name="Map", exact=True).click()
    expect(page.locator("#ranch-brief")).to_contain_text("Moving to East side")
    page.locator("#ranch-brief").get_by_role("button", name="Moving to East side").click()

    page.once("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.dismiss()))
    panel.get_by_role("button", name="Cancel move").click()
    expect(panel.get_by_role("heading", name="Moving to East side")).to_be_visible()
    page.once("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.accept()))
    panel.get_by_role("button", name="Cancel move").click()
    expect(panel).to_contain_text("Cancelled: move to East side")
    expect(panel).to_contain_text("The old fence stays")
    assert all("old fence stays" in text for text in dialogs), dialogs

    # Again, from a saved paddock, closed by hand.
    panel.get_by_role("button", name="Move herd").click()
    panel.get_by_label("Or use a saved paddock").select_option(label="Opened for East side")
    expect(panel).to_contain_text("The opened fence (dashed) switches on")
    panel.get_by_label("Name").fill("Both")
    panel.get_by_role("button", name="Start move").click()
    expect(panel.get_by_role("heading", name="Moving to Both")).to_be_visible()
    page.once("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.accept()))
    panel.get_by_role("button", name="Close now").click()
    expect(panel).to_contain_text("Finished: move to Both")
    assert "Give everyone the new paddock now?" in dialogs[-1]
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert not errors, errors
