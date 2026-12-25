from functools import partial
from os import environ
from urllib.parse import parse_qs, urlsplit
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def exercise(page):

    assert page.locator("#cards article").count() == 2
    page.locator('#cards [data-day="86"]').first.hover()
    assert "2025-01-26" in page.inner_text(".daily")
    page.locator("#day").press("ArrowRight")
    assert "2025-01-27" in page.inner_text("#date")
    page.click("#go-reader")
    page.select_option("#match", "split")
    assert "No matches" in page.inner_text("#rink-matches")
    page.click("#other-winter")
    assert page.input_value("#winter") == "2021"
    first_day = page.inner_text("#date")
    assert "Closed" in page.inner_text("#conditions")
    page.click("#next")
    assert page.inner_text("#date") != first_day
    page.click("#prior")
    assert page.inner_text("#date") == first_day
    page.fill("#q", "zznomatch")
    assert not page.locator("#cards article").count()
    page.fill("#q", "la fontaine")
    assert page.locator("#cards article").count()
    page.select_option("#second", "")
    page.select_option("#winter", "2025")
    assert "Partial" in page.inner_text("#scope")
    page.click("#share")
    page.reload()
    page.wait_for_selector("#work")
    assert (
        page.input_value("#winter") == "2025"
        and page.locator("#cards article").count() == 1
    )


def check_guides(page, width):
    links = page.locator(".skate-links a").evaluate_all("els => els.map(el => el.href)")
    assert len(links) == 4
    for url in links:
        page.goto(url)
        assert page.locator("article table").count()
        if page.locator("summary").count():
            page.locator("summary").first.press("Enter")
            assert page.locator("details[open] li").count() == 10
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        slug = url.strip("/").split("/")[-1]
        page.screenshot(path=root / f"browser-checks/{slug}-{width}.png")
        link = page.locator("article a").first
        args = parse_qs(urlsplit(link.get_attribute("href")).fragment, keep_blank_values=True)
        link.click()
        page.wait_for_selector("#work", timeout=60000)
        for key in ["first", "second", "winter", "threshold"]:
            assert page.input_value("#" + key) == args[key][0]
        assert page.inner_text("#date") == args["date"][0]


def check_ice(page, url, width):
    page.goto(url)
    if width < 780:
        page.locator('#ice-invite').click()
    page.wait_for_selector('#ice-answer:not(:empty)')
    assert '108 of 148 open' in page.inner_text('#ice-score-a')
    assert page.locator('#ice-select optgroup').first.locator('option').count() == 17
    assert '148 of 148 open' in page.inner_text('#ice-score-b')
    page.locator('#ice-change').press('Enter')
    assert page.locator('#ice-grid-b span').count() == 40
    assert '0 of 40 open' in page.inner_text('#ice-score-a')
    page.locator('#ice-grid-b span').nth(2).click()
    selected=page.input_value('#ice-rink')
    assert page.locator('#ice-grid-a .id-selected').get_attribute('data-rink') == selected
    share=page.locator('#ice-share').get_attribute('href')
    page.goto(url+share)
    page.wait_for_selector('#ice-answer:not(:empty)')
    assert page.input_value('#ice-rink') == selected
    assert page.locator('#ice-grid-a span').count() == 40
    page.get_by_role('button', name='Three days', exact=True).click()
    assert '27 of 34 open' in page.inner_text('#ice-score-a')
    assert '5 of 34 open' in page.inner_text('#ice-score-b')
    page.locator('#ice-next').click()
    assert page.input_value('#ice-select') not in share
    page.get_by_role('button',name='Next day',exact=True).click()
    assert '93 of 118 open' in page.inner_text('#ice-score-a')
    page.locator('#ice-days summary').click()
    assert '7025251' in page.inner_text('#ice-method')
    assert page.locator('#ice-city').get_attribute('href').endswith('l29-patinoire.csv')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    expected=page.input_value('#ice-rink')
    page.locator('#ice-second').click()
    page.wait_for_selector('#work')
    assert page.input_value('#first')==expected and not page.input_value('#second')
    assert '2024-02-20' in page.inner_text('#date')
    page.goto(url+'?ice=unknown#ice-days')
    page.wait_for_selector('#ice-warning')
    assert '108 of 148 open' in page.inner_text('#ice-score-a')


def main():
    with ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(Quiet, directory=root / "dist")
    ) as server, sync_playwright() as p:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = p.chromium.launch(executable_path=environ.get("CHROMIUM_PATH"))
        for width in [360, 1280]:
            page = browser.new_page(viewport={"width": width, "height": 900})
            errors = []
            foreign = []
            page.on("pageerror", lambda e: errors.append(str(e)))

            def route(req):
                if req.request.url.startswith("http://127.0.0.1:"):
                    req.continue_()
                else:
                    foreign.append(req.request.url)
                    req.abort()

            page.route("**/*", route)
            page.goto(f"http://127.0.0.1:{server.server_port}/")
            page.wait_for_selector("#work", timeout=60000)
            assert page.locator("#sources a").count() > 0
            page.screenshot(path=root / f"browser-checks/{width}.png", full_page=True)
            page.click('a[href="#rideau"]')
            page.locator('#rideau summary').first.click()
            details = page.locator('#rideau details').first
            assert details.locator("tbody tr").count() == 14
            assert "Layer last edited" in details.inner_text() and "Retrieved" in details.inner_text()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            with page.expect_download() as download:
                page.click('#rideau a[download]')
            assert download.value.suggested_filename == "rideau.csv"
            exercise(page)
            check_guides(page, width)
            check_ice(page, f"http://127.0.0.1:{server.server_port}/", width)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors and not foreign, (errors, foreign)
            page.close()
        browser.close()
        server.shutdown()


if __name__ == "__main__":
    main()
