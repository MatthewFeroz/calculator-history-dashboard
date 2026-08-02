"""Integration coverage for the authenticated history report API."""

from uuid import uuid4


def register_and_login(client, label: str) -> dict[str, str]:
    unique = uuid4().hex[:10]
    username = f"report_{label}_{unique}"
    password = "SecurePass123!"
    assert client.post(
        "/register",
        json={
            "first_name": "Report",
            "last_name": "Tester",
            "username": username,
            "email": f"{username}@example.com",
            "password": password,
            "confirm_password": password,
        },
    ).status_code == 201
    login = client.post(
        "/login",
        json={"identifier": username, "password": password},
    )
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def create_calculation(client, headers, operation, inputs):
    response = client.post(
        "/calculations",
        headers=headers,
        json={"type": operation, "inputs": inputs},
    )
    assert response.status_code == 201
    return response.json()


def test_history_report_requires_authentication_and_valid_filters(client):
    assert client.get("/reports/history").status_code == 401
    headers = register_and_login(client, "validation")

    assert client.get(
        "/reports/history?period=forever", headers=headers
    ).status_code == 422
    assert client.get(
        "/reports/history?page=0", headers=headers
    ).status_code == 422
    assert client.get(
        "/reports/history?page_size=200", headers=headers
    ).status_code == 422


def test_empty_history_returns_complete_zero_state(client):
    headers = register_and_login(client, "empty")

    response = client.get("/reports/history?period=7d", headers=headers)

    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["total_calculations"] == 0
    assert body["summary"]["average_operands"] is None
    assert body["items"] == []
    assert len(body["activity"]) == 7
    assert body["total_pages"] == 1
    assert body["operations"] == [
        {"operation": "addition", "count": 0, "percentage": 0.0},
        {"operation": "subtraction", "count": 0, "percentage": 0.0},
        {"operation": "multiplication", "count": 0, "percentage": 0.0},
        {"operation": "division", "count": 0, "percentage": 0.0},
    ]


def test_report_filters_sorts_searches_and_paginates(client):
    headers = register_and_login(client, "filters")
    for index in range(6):
        create_calculation(client, headers, "addition", [index, index + 1])
    create_calculation(client, headers, "division", [84, 2])

    additions = client.get(
        "/reports/history?operation=addition&sort=result_desc&page_size=4",
        headers=headers,
    ).json()
    assert additions["total_items"] == 6
    assert additions["total_pages"] == 2
    assert len(additions["items"]) == 4
    assert additions["items"][0]["result"] == 11
    assert additions["summary"]["average_operands"] == 2
    assert additions["summary"]["most_used_operation"] == "addition"

    searched = client.get(
        "/reports/history?search=84+%C3%B7+2",
        headers=headers,
    ).json()
    assert searched["total_items"] == 1
    assert searched["items"][0]["expression"] == "84 ÷ 2"


def test_every_report_value_is_isolated_to_the_authenticated_user(client):
    owner = register_and_login(client, "owner")
    other = register_and_login(client, "other")
    create_calculation(client, owner, "addition", [10, 5])
    create_calculation(client, owner, "subtraction", [20, 8])
    create_calculation(client, other, "multiplication", [100, 100])

    report = client.get("/reports/history?period=all", headers=owner).json()

    assert report["summary"]["total_calculations"] == 2
    assert report["summary"]["highest_result"] == 15
    assert report["total_items"] == 2
    assert {item["type"] for item in report["items"]} == {
        "addition",
        "subtraction",
    }
    assert all(item["result"] != 10000 for item in report["items"])
