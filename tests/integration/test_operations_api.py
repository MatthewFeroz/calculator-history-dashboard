"""Integration coverage for the public operation catalogue endpoint."""

from app.calculations import OPERATION_ORDER, OPERATIONS


def test_catalogue_is_public_so_the_keypad_renders_before_sign_in(client):
    response = client.get("/operations")

    assert response.status_code == 200
    assert [item["name"] for item in response.json()] == list(OPERATION_ORDER)


def test_catalogue_publishes_every_field_the_browser_renders(client):
    catalogue = {item["name"]: item for item in client.get("/operations").json()}

    assert catalogue["addition"] == {
        "name": "addition",
        "symbol": "+",
        "label": "Addition",
        "minimum_operands": 2,
        "maximum_operands": 20,
        "notation": "infix",
        "shortcut": "+",
    }
    assert catalogue["square_root"] == {
        "name": "square_root",
        "symbol": "√",
        "label": "Square root",
        "minimum_operands": 1,
        "maximum_operands": 1,
        "notation": "prefix",
        "shortcut": "r",
    }
    # A duplicate shortcut would make one operation unreachable by keyboard.
    shortcuts = [entry["shortcut"] for entry in catalogue.values()]
    assert len(shortcuts) == len(set(shortcuts))
    for name, entry in catalogue.items():
        operation = OPERATIONS[name]
        assert entry["symbol"] == operation.symbol
        assert entry["label"] == operation.label
        assert entry["minimum_operands"] == operation.minimum_operands
        assert entry["maximum_operands"] == operation.maximum_operands
