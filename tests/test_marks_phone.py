"""On a phone: acres follow a fence as it is drawn, marks stay, and a fence that leaves the water out says so."""
import re

from test_pwa import phone_page  # noqa: F401  (the fixture: a local engine and a phone-sized browser)


def test_phone_draws_with_acres_and_marks_water(phone_page, tmp_path):  # noqa: F811
    playwright, page, url = phone_page
    expect = playwright.expect
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url)
    page.get_by_role("link", name="Make your own ranch").click()
    page.get_by_label("Starting ranch").select_option("empty")  # no simulator needed
    page.get_by_role("button", name="Start this ranch").click()
    page.get_by_role("button", name="Fence", exact=True).click()
    panel = page.locator("#panel")

    def at(fx, fy):
        box = page.locator("#map").bounding_box()
        return box["x"] + box["width"] * fx, box["y"] + box["height"] * fy

    # A water mark near the top of the map.
    panel.get_by_role("button", name="+ Water").click()
    save = panel.get_by_role("button", name="Save mark")
    expect(save).to_be_disabled()
    panel.get_by_label("Name").fill("Tank")
    page.wait_for_timeout(1500)  # the map settles
    page.mouse.click(*at(.5, .3))
    expect(save).to_be_enabled()
    save.click()
    expect(panel.get_by_role("button", name="Delete Tank")).to_be_visible()
    page.reload()
    page.get_by_role("button", name="Fence", exact=True).click()
    expect(panel.get_by_role("button", name="Delete Tank")).to_be_visible()
    page.wait_for_timeout(1000)
    page.screenshot(path=str(tmp_path / "marks.png"))

    # A fence below the water.
    panel.get_by_text("Advanced: send a fence straight to the collars").click()
    panel.get_by_role("button", name="Draw a fence to send").click()
    size = panel.locator("p.paddock-size")
    expect(size).to_contain_text("Acres show")
    page.wait_for_timeout(1500)
    for corner in ((.2, .55), (.7, .55), (.7, .9), (.2, .9)):
        page.mouse.click(*at(*corner))
        page.wait_for_timeout(250)
    expect(size).to_have_text(re.compile(r"^[\d.,]+ acres · .+ of fence$"))
    expect(panel).to_contain_text("no water inside this fence")
    before = size.inner_text()

    # The number follows a corner while it is still being dragged.
    handle = page.locator(".vertex:not(.mid)").nth(1)
    box = handle.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(*at(.92, .5), steps=15)
    expect(size).not_to_have_text(before)
    page.mouse.up()
    expect(size).not_to_have_text(before)
    page.screenshot(path=str(tmp_path / "draw.png"))

    panel.get_by_role("button", name="Cancel").click()
    page.once("dialog", lambda dialog: dialog.accept())
    panel.get_by_role("button", name="Delete Tank").click()
    expect(panel).to_contain_text("Nothing marked yet")
    assert not errors, errors


def test_phone_shows_the_simulated_land_boundary(phone_page, tmp_path):
    playwright, page, url = phone_page
    page.goto(url)
    page.get_by_role('link', name='Make your own ranch').click()
    page.get_by_label('Starting ranch').select_option('empty')
    page.get_by_role('button', name='Start this ranch').click()
    playwright.expect(page.locator('#summary')).to_have_text('0 head')
    land = [[-104.953,34.298],[-104.944,34.298],[-104.944,34.305],[-104.953,34.305]]
    seeded = page.evaluate('''async (land) => {
      const response = await fetch('/api/marks/seed', {method:'POST', headers:{
        'Content-Type':'application/json','X-Ranch':'mine'}, body:JSON.stringify({water:[],land})});
      return response.status;
    }''', land)
    assert seeded == 200
    page.get_by_role('button', name='Fence', exact=True).click()
    playwright.expect(page.locator('.land-note')).to_contain_text('Brown dashed outline')
    page.wait_for_timeout(1500)
    page.screenshot(path=str(tmp_path / 'land-boundary.png'))
