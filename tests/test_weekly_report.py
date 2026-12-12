"""The report tab must explain required-read failures instead of remaining on its loading message."""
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
