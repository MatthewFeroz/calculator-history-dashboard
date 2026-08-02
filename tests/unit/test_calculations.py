"""Unit coverage for calculation business rules."""

from uuid import uuid4

import pytest

from app.calculations import (
    MAX_OPERANDS,
    OPERATION_ORDER,
    OPERATIONS,
    Calculation,
    calculate_result,
    operation_symbol,
    resolve_operation,
)
from app.schemas import CalculationType


@pytest.mark.parametrize(
    ("calculation_type", "inputs", "expected"),
    [
        ("addition", [1, 2, 3], 6),
        ("subtraction", [10, 3, 2], 5),
        ("multiplication", [2, 3, 4], 24),
        ("division", [100, 2, 5], 10),
        ("power", [2, 3, 2], 64),
        ("modulo", [17, 5], 2),
        ("integer_division", [17, 5], 3),
        ("square_root", [81], 9),
    ],
)
def test_calculate_result_supports_every_operation(
    calculation_type,
    inputs,
    expected,
):
    assert calculate_result(calculation_type, inputs) == expected


def test_calculation_factory_computes_and_stores_result():
    calculation = Calculation.create(
        "multiplication",
        str(uuid4()),
        [5, 6],
    )

    assert calculation.type == "multiplication"
    assert calculation.inputs == [5.0, 6.0]
    assert calculation.result == 30


@pytest.mark.parametrize(
    ("calculation_type", "inputs", "message"),
    [
        ("unsupported", [1, 2], "Unsupported calculation type"),
        ("addition", [1], "At least two numbers"),
        ("division", [10, 0], "Cannot divide by zero"),
        ("addition", [1, float("inf")], "finite number"),
        ("addition", [1] * (MAX_OPERANDS + 1), "No more than 20 numbers"),
        ("modulo", [17, 0], "remainder modulo zero"),
        ("integer_division", [17, 0], "Cannot divide by zero"),
        ("square_root", [-9], "square root of a negative"),
        ("square_root", [9, 4], "No more than 1 numbers"),
        # Finite operands, unstorable result. 2**5000 raises OverflowError,
        # while a fractional exponent over a negative base quietly returns a
        # complex number; both have to be turned into a validation error.
        ("power", [2, 5000], "could not be computed"),
        ("power", [-8, 0.5], "outside the finite range"),
    ],
)
def test_calculation_rules_reject_invalid_requests(
    calculation_type,
    inputs,
    message,
):
    with pytest.raises(ValueError, match=message):
        calculate_result(calculation_type, inputs)


def test_operation_lookup_is_case_insensitive_and_ordered():
    assert resolve_operation("ADDITION") is OPERATIONS["addition"]
    assert OPERATION_ORDER == tuple(OPERATIONS)


def test_unknown_operation_symbol_degrades_instead_of_raising():
    """Ledger rows written by an older release must still render."""
    assert operation_symbol("addition") == "+"
    assert operation_symbol("logarithm") == "?"


def test_catalogue_and_request_enum_stay_in_step():
    """A registry entry without a schema member would 422 every request."""
    assert {member.value for member in CalculationType} == set(OPERATIONS)


@pytest.mark.parametrize("name", OPERATION_ORDER)
def test_every_operation_declares_presentation_metadata(name):
    operation = OPERATIONS[name]

    assert operation.symbol and operation.label
    assert 1 <= operation.minimum_operands <= operation.maximum_operands
