"""Capture reproducible, credential-safe History Observatory screenshots.

Run the demo seed first, then run this script while the application is
available on port 8000. The local-only demo password is never rendered in a
captured page or written to screenshot metadata.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

from scripts.seed_demo_history import DEMO_EMAIL, DEMO_PASSWORD

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "images"


def capture(page: Page, filename: str, *, full_page: bool) -> None:
    page.screenshot(
        path=OUTPUT / filename,
        full_page=full_page,
        type="jpeg",
        quality=90,
    )


def login(page: Page, base_url: str) -> None:
    page.goto(f"{base_url}/login", wait_until="networkidle")
    page.locator("#loginIdentifier").fill(DEMO_EMAIL)
    page.locator("#loginPassword").fill(DEMO_PASSWORD)
    page.get_by_role("button", name="Sign in securely").click()
    page.wait_for_url("**/dashboard")


def capture_history(page: Page, base_url: str) -> None:
    login(page, base_url)
    page.goto(f"{base_url}/history", wait_until="networkidle")
    page.locator('[data-testid="history-total"]').wait_for(state="visible")
    page.locator(".skip-link").evaluate(
        "(element) => element.style.setProperty('display', 'none', 'important')"
    )

    capture(page, "history-observatory-hero.jpg", full_page=False)
    capture(page, "history-observatory-full.jpg", full_page=True)

    page.locator("#historyOperation").select_option("division")
    page.wait_for_function(
        "document.querySelector('[data-testid=history-total]').textContent.trim() === '4'"
    )
    page.locator(".operations-panel").scroll_into_view_if_needed()
    page.wait_for_timeout(400)
    capture(page, "history-observatory-filtered.jpg", full_page=False)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1440, "height": 1000},
            device_scale_factor=1,
            color_scheme="light",
            reduced_motion="reduce",
        )
        page = context.new_page()
        capture_history(page, args.base_url.rstrip("/"))
        context.close()
        browser.close()

    print(f"Captured History Observatory evidence in {OUTPUT}")


if __name__ == "__main__":
    main()
