from functools import partial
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


def main():
    with ThreadingHTTPServer(
        ("127.0.0.1", 0), partial(Quiet, directory=root / "dist")
    ) as server, sync_playwright() as p:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = p.chromium.launch()
        for width in [1280, 360]:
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
            page.wait_for_selector("#work", timeout=10000)
            assert page.locator("#sources a").count() > 0
            page.screenshot(path=root / f"browser-checks/{width}.png", full_page=True)
            exercise(page)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors and not foreign, (errors, foreign)
            page.close()
        browser.close()
        server.shutdown()


if __name__ == "__main__":
    main()
