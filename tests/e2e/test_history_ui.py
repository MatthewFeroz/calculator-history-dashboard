"""Playwright journeys for the complete history dashboard experience."""

import re
from uuid import uuid4

import pytest
from playwright.sync_api import Page, expect


pytestmark = pytest.mark.e2e


@pytest.fixture
def base_url(live_server: str) -> str:
    return live_server.rstrip("/")


def register_and_login(page: Page, base_url: str) -> None:
    unique = uuid4().hex[:10]
    username = f"history_{unique}"
    password = "SecurePass123!"
    page.goto(f"{base_url}/register")
    page.locator("#firstName").fill("History")
    page.locator("#lastName").fill("Observer")
    page.locator("#registerEmail").fill(f"{username}@example.com")
    page.locator("#registerUsername").fill(username)
    page.locator("#registerPassword").fill(password)
    page.locator("#confirmPassword").fill(password)
    page.get_by_role("button", name="Create secure account").click()
    page.wait_for_url("**/login")
    page.locator("#loginIdentifier").fill(username)
    page.locator("#loginPassword").fill(password)
    page.get_by_role("button", name="Sign in securely").click()
    page.wait_for_url("**/dashboard")


def create_history(page: Page, base_url: str) -> None:
    token = page.evaluate("() => localStorage.getItem('access_token')")
    payloads = [
        ("addition", [18, 24]),
        ("division", [144, 12]),
        ("multiplication", [7.5, 8]),
        ("subtraction", [10, 16]),
        ("addition", [120, 35, 45]),
        ("multiplication", [3, 7, 2]),
        ("division", [256, 4, 2]),
        ("addition", [-12, 30]),
        ("subtraction", [90, 15, 20]),
    ]
    for operation, inputs in payloads:
        response = page.request.post(
            f"{base_url}/calculations",
            headers={"Authorization": f"Bearer {token}"},
            data={"type": operation, "inputs": inputs},
        )
        assert response.status == 201


def test_unauthenticated_history_redirects_to_login(page: Page, base_url: str):
    page.goto(f"{base_url}/history")

    page.wait_for_url("**/login")
    expect(page.get_by_role("heading", name="Welcome back.")).to_be_visible()


def test_empty_history_is_intentional_and_actionable(page: Page, base_url: str):
    register_and_login(page, base_url)
    page.goto(f"{base_url}/history")

    expect(page.get_by_role("heading", name="Proof lives in the patterns.")).to_be_visible()
    expect(page.locator('[data-testid="history-total"]')).to_have_text("0")
    expect(page.get_by_role("heading", name="No calculations in view.")).to_be_visible()
    expect(page.get_by_role("link", name="Run a calculation")).to_be_visible()


def test_populated_history_filters_searches_and_paginates(
    page: Page,
    base_url: str,
):
    register_and_login(page, base_url)
    create_history(page, base_url)
    page.goto(f"{base_url}/history")

    expect(page.locator('[data-testid="history-total"]')).to_have_text("9")
    expect(page.locator('[data-testid="history-row"]')).to_have_count(8)
    expect(page.locator("[data-page-next]")).to_be_enabled()
    expect(page.locator('[data-report-operation="addition"]')).to_contain_text(
        "3 uses"
    )

    page.locator("#historyOperation").select_option("division")
    expect(page).to_have_url(re.compile(r"[?&]operation=division(?:&|$)"))
    expect(page.locator('[data-testid="history-total"]')).to_have_text("2")
    expect(page.locator('[data-testid="history-row"]')).to_have_count(2)

    page.get_by_role("button", name="Reset lens").first.click()
    expect(page.locator('[data-testid="history-total"]')).to_have_text("9")
    page.locator("#historySearch").fill("18 + 24")
    expect(page.locator('[data-testid="history-row"]')).to_have_count(1)
    expect(page.locator('[data-testid="history-row"]')).to_contain_text(
        "18 + 24"
    )

    page.locator("#historySearch").fill("number that does not exist")
    expect(page.get_by_role("heading", name="No calculations in view.")).to_be_visible()
    expect(page.locator("[data-history-table-wrap]")).to_be_hidden()


def test_report_failure_has_a_visible_retry_state(page: Page, base_url: str):
    register_and_login(page, base_url)
    page.route(
        "**/reports/history?**",
        lambda route: route.fulfill(
            status=503,
            content_type="application/json",
            body='{"detail":"Report service is warming up"}',
        ),
    )
    page.goto(f"{base_url}/history")

    expect(page.get_by_role("heading", name="The signal went quiet.")).to_be_visible()
    expect(page.locator("[data-history-error-message]")).to_have_text(
        "Report service is warming up"
    )
    expect(page.get_by_role("button", name="Try the report again")).to_be_visible()


def test_history_layout_remains_usable_on_a_phone(page: Page, base_url: str):
    page.set_viewport_size({"width": 390, "height": 844})
    register_and_login(page, base_url)
    create_history(page, base_url)
    page.goto(f"{base_url}/history")

    expect(page.get_by_role("heading", name="Proof lives in the patterns.")).to_be_visible()
    expect(page.locator("#historyPeriod")).to_be_visible()
    expect(page.locator('[data-testid="history-total"]')).to_have_text("9")
    expect(page.locator("[data-history-table-wrap]")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
