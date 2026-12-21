"""Phone editor against a real ranch API. Reviewing the draft must not send it."""
import httpx
import pytest

from test_engine import Feed, T0, square
from test_pwa import phone_page  # noqa: F401


@pytest.mark.parametrize("width", [390, 412])
def test_phone_review_before_sending(phone_page, width, tmp_path, monkeypatch):  # noqa: F811
    playwright, page, url = phone_page
    monkeypatch.setattr("test_engine.AGENT", {"Authorization": "Bearer agent-token"})
    page.set_viewport_size({"width": width, "height": 844})
    with httpx.Client(base_url=url) as client:
        feed = Feed(client)
        feed.send(feed.status(1000, T0, lat=34.0505), feed.status(1001, T0, lat=34.06),
                  feed.status(1002, T0), feed.status(1003, T0, valid=False),
                  feed.status(1004, T0, lat=34.05005))
    sent = []
    page.on("request", lambda r: sent.append(r.url) if r.method == "POST" and r.url == url + "/api/fences" else None)
    page.goto(url)
    expect = playwright.expect
    expect(page.locator("#summary")).to_have_text("5 head", timeout=15000)
    page.locator('[data-tab="fence"]').click()
    page.evaluate("() => window.openPasture.refreshing")
    rings = [square(), square(-106.899, 34.051, 0.001)]
    page.evaluate("rings => window.openPasture.fence.start(rings, 15)", rings)
    panel = page.locator("#panel")
    expect(panel).to_contain_text("4 to check")
    for label in ("Outside", "In keep-out", "Inside warning zone", "No recent fix"):
        expect(panel).to_contain_text(label)
    expect(page.get_by_role("button", name="Locate #1003")).to_have_count(0)
    page.get_by_role("button", name="Locate #1001").click()
    page.evaluate("""async () => {
        const map = window.openPasture.map.map;
        if (map.isMoving()) await new Promise(resolve => map.once("moveend", resolve));
    }""")
    assert page.evaluate("window.openPasture.map.map.getCenter().lat") == pytest.approx(34.06)
    assert page.evaluate("window.openPasture.fence.draft") == rings
    with page.expect_response("**/api/fences/validate?details=true"):
        page.get_by_text("Recheck positions").click()
    expect(panel).to_contain_text("4 to check")
    assert panel.evaluate("e => e.scrollWidth <= e.clientWidth")
    page.screenshot(path=str(tmp_path / "preview.png"))
    assert not sent
