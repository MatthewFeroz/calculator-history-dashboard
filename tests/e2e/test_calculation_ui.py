"""Playwright journeys for the JWT-secured calculation interface."""

from uuid import uuid4

import pytest
from playwright.sync_api import Page, expect


pytestmark = pytest.mark.e2e


@pytest.fixture
def base_url(live_server: str) -> str:
    return live_server.rstrip("/")


def press_keys(page: Page, keys: str) -> None:
    """Tap number pad keys. "." is the decimal key and "-" the sign toggle."""
    for key in keys:
        if key == ".":
            page.locator('[data-keypad-action="decimal"]').click()
        elif key == "-":
            page.locator('[data-keypad-action="negate"]').click()
        else:
            page.locator(f'[data-keypad-digit="{key}"]').click()


def choose_operation(page: Page, name: str) -> None:
    page.locator(f'[data-keypad-operation="{name}"]').click()


def register_and_login_through_ui(page: Page, base_url: str) -> str:
    unique = uuid4().hex[:10]
    username = f"browser_{unique}"
    password = "SecurePass123!"

    page.goto(f"{base_url}/register")
    page.locator("#firstName").fill("Browser")
    page.locator("#lastName").fill("Tester")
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
    expect(page.locator("[data-workspace-user]")).to_have_text(username)
    return username


def test_unauthenticated_dashboard_redirects_to_login(
    page: Page,
    base_url: str,
):
    page.goto(f"{base_url}/dashboard")

    page.wait_for_url("**/login")
    expect(page.get_by_role("heading", name="Welcome back.")).to_be_visible()


def test_invalid_token_is_rejected_by_secured_api(
    page: Page,
    base_url: str,
):
    page.goto(base_url)
    page.evaluate(
        "() => localStorage.setItem('access_token', 'invalid.jwt.token')"
    )

    page.goto(f"{base_url}/dashboard")

    page.wait_for_url("**/login")
    expect(page.locator("#loginForm")).to_be_visible()


def test_complete_bread_journey_and_insights_feature(
    page: Page,
    base_url: str,
):
    register_and_login_through_ui(page, base_url)

    expect(page.locator('[data-testid="insight-total"]')).to_have_text("0")

    # The keypad cannot produce a malformed number, so the guards that matter
    # are refusing an incomplete expression and one the server would reject.
    submit = page.get_by_role("button", name="Calculate + save")
    expect(submit).to_be_disabled()

    press_keys(page, "10")
    expect(submit).to_be_disabled()

    choose_operation(page, "division")
    press_keys(page, "0")
    expect(page.locator("[data-keypad-preview]")).to_have_text(
        "Division by zero is not allowed."
    )
    expect(submit).to_be_disabled()
    expect(page.locator('[data-testid="insight-total"]')).to_have_text("0")

    # Add and browse.
    page.locator('[data-keypad-action="clear-all"]').click()
    press_keys(page, "3")
    choose_operation(page, "multiplication")
    press_keys(page, "4")
    expect(page.locator("[data-keypad-expression]")).to_have_text("3 × 4")
    expect(page.locator("[data-keypad-preview]")).to_have_text("= 12")
    submit.click()
    expect(page.locator("#formAlert")).to_contain_text(
        "Calculation saved. Result: 12."
    )
    row = page.locator('[data-testid="calculation-row"]')
    expect(row).to_have_count(1)
    expect(row).to_contain_text("3 × 4")
    expect(page.locator('[data-testid="insight-total"]')).to_have_text("1")
    expect(page.locator('[data-testid="insight-average"]')).to_have_text("12")
    expect(page.locator('[data-testid="insight-highest"]')).to_have_text("12")
    expect(
        page.locator('[data-operation-count="multiplication"]')
    ).to_have_text("1")

    # Read.
    row.get_by_role("link", name="Read").click()
    page.wait_for_url("**/dashboard/view/*")
    expect(page.locator('[data-testid="detail-result"]')).to_have_text("12")
    expect(page.locator("[data-detail-expression]")).to_have_text("3 × 4")

    # Edit.
    page.get_by_role("link", name="Edit inputs").click()
    page.wait_for_url("**/dashboard/edit/*")
    expect(page.locator("#editInputs")).to_have_value("3, 4")
    page.locator("#editInputs").fill("5, 6")
    expect(page.locator("[data-edit-preview]")).to_contain_text("= 30")
    page.get_by_role("button", name="Save revised record").click()
    page.wait_for_url("**/dashboard/view/*")
    expect(page.locator('[data-testid="detail-result"]')).to_have_text("30")

    # Delete and confirm the aggregate feature updates with the ledger.
    page.get_by_role("link", name="Back to ledger").click()
    page.wait_for_url("**/dashboard")
    expect(page.locator('[data-testid="insight-average"]')).to_have_text("30")
    page.once("dialog", lambda dialog: dialog.accept())
    page.locator('[data-testid="calculation-row"]').get_by_role(
        "button", name="Delete"
    ).click()
    expect(page.locator("#formAlert")).to_have_text("Calculation deleted.")
    expect(page.locator('[data-testid="calculation-row"]')).to_have_count(0)
    expect(page.locator('[data-testid="insight-total"]')).to_have_text("0")


def test_number_pad_accepts_physical_keyboard_input(page: Page, base_url: str):
    """Typing must reach the same state the pad buttons produce."""
    register_and_login_through_ui(page, base_url)

    page.keyboard.type("12.5*4")
    expect(page.locator("[data-keypad-expression]")).to_have_text("12.5 × 4")
    expect(page.locator("[data-keypad-preview]")).to_have_text("= 50")

    # Deleting the pending digit leaves the committed operand on its own.
    page.keyboard.press("Backspace")
    expect(page.locator("[data-keypad-expression]")).to_have_text("12.5")

    page.keyboard.press("Escape")
    expect(page.locator("[data-keypad-expression]")).to_have_text("0")

    page.keyboard.type("81r")
    expect(page.locator("[data-keypad-expression]")).to_have_text("√81")
    page.keyboard.press("Enter")
    expect(page.locator("#formAlert")).to_contain_text("Result: 9.")


def test_number_pad_handles_the_unary_square_root(page: Page, base_url: str):
    """One operand, prefix notation, and a result all the way to the ledger."""
    register_and_login_through_ui(page, base_url)

    choose_operation(page, "square_root")
    press_keys(page, "81")

    expect(page.locator("[data-keypad-expression]")).to_have_text("√81")
    expect(page.locator("[data-keypad-preview]")).to_have_text("= 9")
    page.get_by_role("button", name="Calculate + save").click()

    expect(page.locator("#formAlert")).to_contain_text("Result: 9.")
    expect(page.locator('[data-testid="calculation-row"]')).to_contain_text(
        "√81"
    )
