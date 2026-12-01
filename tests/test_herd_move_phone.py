"""On a phone: save paddocks, put the herd in one, move it to another along a lane, cancel a move, close one."""
from test_pwa import phone_page  # noqa: F401  (the fixture: a local engine and a phone-sized browser)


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

    # Keep the map where it is when the first fence arrives, so places on the screen stay places on the ranch.
    page.wait_for_function("window.openPasture.map")
    page.evaluate("window.openPasture.map.fitted = true")
    paddock("West", (.08, .45), (.34, .45), (.34, .8), (.08, .8))
    expect(panel.get_by_role("button", name="Move herd here")).to_be_disabled()  # no fence yet: nowhere to move from

    panel.get_by_role("button", name="Edit West").click()
    page.once("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.accept()))
    panel.get_by_role("button", name="Put the herd here now").click()
    expect(panel.get_by_text("Herd is here")).to_be_visible()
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
    expect(panel).to_contain_text("The fence opens")
    expect(panel.get_by_role("button", name="Move herd here")).to_be_disabled()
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
    assert all("old fence stays" in text for text in dialogs[-2:]), dialogs
    expect(panel.get_by_text("Herd is here")).to_be_visible()  # still in West

    # Again, closed by hand: the herd ends up in East side.
    panel.get_by_role("button", name="Move herd here").click()
    expect(panel).to_contain_text("doesn't touch the herd's paddock")
    draw((.27, .55), (.61, .55), (.61, .7), (.27, .7))
    expect(panel).to_contain_text("The opened fence (dashed) switches on")
    panel.get_by_role("button", name="Start move").click()
    expect(panel.get_by_role("heading", name="Moving to East side")).to_be_visible()
    page.once("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.accept()))
    panel.get_by_role("button", name="Close now").click()
    expect(panel).to_contain_text("Finished: move to East side")
    assert "Give everyone the new paddock now?" in dialogs[-1]
    expect(panel.locator("li", has_text="East side")).to_contain_text("Herd is here")
    page.screenshot(path=str(tmp_path / "moved.png"))
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    assert not errors, errors
