"""The report tab must explain required-read failures instead of remaining on its loading message."""
import json

import pytest

from test_pwa import phone_page  # noqa: F401


def report_button(playwright, page, url):
    page.goto(url)
    playwright.expect(page.locator("#summary")).to_have_text("0 head")
    page.evaluate("() => window.openPasture.refreshing")
    page.evaluate("""async () => {
        const {weeklyReport} = await import('/report.js');
        const button = document.createElement('button');
        button.textContent = 'Open report fixture';
        button.style.cssText = 'position:fixed;top:100px;left:20px;z-index:9999';
        button.onclick = () => { window.reportTask = weeklyReport(window.openPasture).catch(error => { window.reportError = error.message; }); };
        document.body.append(button);
    }""")
    return page.get_by_role("button", name="Open report fixture", exact=True)


def test_phone_weekly_report_required_read_failure_is_visible_in_its_tab(phone_page, tmp_path):
    playwright, page, url = phone_page
    button = report_button(playwright, page, url)
    page.route("**/api/stats/hourly?hours=168", lambda route: route.fulfill(
        status=503, content_type="application/json", body='{"detail":"Unavailable <img src=x>"}'))
    with page.expect_popup() as popup:
        button.click()
    report = popup.value
    playwright.expect(report.get_by_role("heading", name="Couldn't make the report", exact=True)).to_be_visible()
    playwright.expect(report.locator("body")).to_contain_text("Unavailable <img src=x>")
    playwright.expect(report.locator("body")).not_to_contain_text("Making the report")
    report.screenshot(path=str(tmp_path / "report-failure.png"), full_page=True)
    assert report.locator("img").count() == 0
    assert report.get_by_role("button", name="Print or save as PDF", exact=True).count() == 0
    report.close()


def test_phone_weekly_report_optional_health_failure_still_produces_report(phone_page):
    playwright, page, url = phone_page
    button = report_button(playwright, page, url)
    page.route("**/api/fleet/health", lambda route: route.fulfill(
        status=503, content_type="application/json", body='{"detail":"health unavailable"}'))
    with page.expect_popup() as popup:
        button.click()
    report = popup.value
    playwright.expect(report.get_by_role("button", name="Print or save as PDF", exact=True)).to_be_visible()
    playwright.expect(report.locator("body")).to_contain_text("Couldn't check collar health")
    report.evaluate("() => { window.printCount = 0; window.print = () => { window.printCount++; }; }")
    report.get_by_role("button", name="Print or save as PDF", exact=True).click()
    assert report.evaluate("() => window.printCount") == 1
    report.close()


def test_phone_closing_the_report_during_loading_does_not_raise_an_error(phone_page):
    playwright, page, url = phone_page
    button = report_button(playwright, page, url)
    page.evaluate("""() => {
        const fetch = window.fetch;
        window.fetch = (...args) => args[0] === '/api/stats/hourly?hours=168'
            ? new Promise(resolve => { window.releaseReportRead = () => resolve(fetch(...args)); })
            : fetch(...args);
    }""")
    with page.expect_popup() as popup:
        button.click()
    report = popup.value
    assert page.evaluate("() => typeof window.releaseReportRead") == "function"
    report.close()
    page.evaluate("async () => { window.releaseReportRead(); await window.reportTask; }")
    assert page.evaluate("() => window.reportError ?? null") is None


@pytest.mark.parametrize("with_animal, spare_batt", [(True, 12), (False, 80)])
def test_phone_report_separates_animals_from_shelf_spares_but_keeps_device_health(phone_page, with_animal, spare_batt):
    playwright, page, url = phone_page
    button = report_button(playwright, page, url)
    now = page.evaluate("""withAnimal => {
        const app = window.openPasture;
        clearInterval(app.timer);
        app.state.collars = [{id: 2, name: '#2', spare: true, learning: {status: 'too_few'}}];
        if (withAnimal) app.state.collars.push({id: 1, name: 'Daisy', spare: false, learning: {status: 'learned'}});
        return app.state.ranch_time;
    }""", with_animal)
    readings = [{"id": 2, "name": "#2", "batt": spare_batt, "last_rx": now, "stale_since": None}]
    if with_animal:
        readings.append({"id": 1, "name": "Daisy", "batt": 80, "last_rx": now, "stale_since": None})
    page.route("**/api/fleet/health", lambda route: route.fulfill(
        content_type="application/json", body=json.dumps({"collars": readings})))
    with page.expect_popup() as popup:
        button.click()
    report = popup.value
    playwright.expect(report.get_by_role("button", name="Print or save as PDF", exact=True)).to_be_visible()
    playwright.expect(report.locator("body")).to_contain_text(f"{int(with_animal)} collared animal")
    playwright.expect(report.locator("body")).to_contain_text("0 too few warnings to tell")
    if with_animal:
        playwright.expect(report.locator("body")).to_contain_text("#2 (12 %)")
    else:
        playwright.expect(report.locator("body")).to_contain_text("No low-battery flags in the received readings")
    report.close()
