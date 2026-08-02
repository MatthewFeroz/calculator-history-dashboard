"""Calculation persistence and arithmetic rules.

The application stores authenticated, user-owned calculation records. Keeping
these rules separate from the HTTP routes makes
the arithmetic easy to unit test and keeps ownership checks in the API layer.

Every supported operation is declared exactly once, in :data:`OPERATIONS`. Each
entry carries its arithmetic next to the presentation details the API and the
browser need, so adding an operation is a single registry entry instead of an
edit to a chain of ``if`` statements spread across several modules.
"""

from __future__ import annotations

import math
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import reduce
from operator import mul

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


#: Upper bound on operands, mirrored by the request schemas.
MAX_OPERANDS = 20

#: Human phrasing for the too-few-operands error, keyed by the required count.
MINIMUM_OPERAND_MESSAGES = {
    1: "At least one number is required.",
    2: "At least two numbers are required.",
}


@dataclass(frozen=True)
class Operation:
    """One supported operation and everything callers need to describe it."""

    name: str
    symbol: str
    label: str
    minimum_operands: int
    maximum_operands: int
    apply: Callable[[Sequence[float]], float]
    reject: Callable[[Sequence[float]], str | None] | None = None
    #: "infix" writes ``a + b``; "prefix" writes ``√9`` for unary operations.
    notation: str = "infix"
    #: Typeable key that selects this operation on the number pad. Display
    #: symbols such as "×" and "√" are not on a keyboard, so they differ.
    shortcut: str = ""


def _sum(values: Sequence[float]) -> float:
    return float(sum(values))


def _difference(values: Sequence[float]) -> float:
    return float(values[0] - sum(values[1:]))


def _product(values: Sequence[float]) -> float:
    return float(reduce(mul, values, 1.0))


def _quotient(values: Sequence[float]) -> float:
    result = values[0]
    for divisor in values[1:]:
        result /= divisor
    return float(result)


def _power(values: Sequence[float]) -> float:
    result = values[0]
    for exponent in values[1:]:
        result **= exponent
    return result


def _remainder(values: Sequence[float]) -> float:
    result = values[0]
    for divisor in values[1:]:
        result %= divisor
    return float(result)


def _floor_quotient(values: Sequence[float]) -> float:
    result = values[0]
    for divisor in values[1:]:
        result //= divisor
    return float(result)


def _square_root(values: Sequence[float]) -> float:
    return math.sqrt(values[0])


def _reject_zero_divisor(values: Sequence[float]) -> str | None:
    if any(divisor == 0 for divisor in values[1:]):
        return "Cannot divide by zero."
    return None


def _reject_zero_modulus(values: Sequence[float]) -> str | None:
    if any(modulus == 0 for modulus in values[1:]):
        return "Cannot take a remainder modulo zero."
    return None


def _reject_negative_radicand(values: Sequence[float]) -> str | None:
    if values[0] < 0:
        return "Cannot take the square root of a negative number."
    return None


OPERATIONS: dict[str, Operation] = {
    operation.name: operation
    for operation in (
        Operation(
            "addition", "+", "Addition", 2, MAX_OPERANDS, _sum,
            shortcut="+",
        ),
        Operation(
            "subtraction", "−", "Subtraction", 2, MAX_OPERANDS, _difference,
            shortcut="-",
        ),
        Operation(
            "multiplication", "×", "Multiplication", 2, MAX_OPERANDS, _product,
            shortcut="*",
        ),
        Operation(
            "division",
            "÷",
            "Division",
            2,
            MAX_OPERANDS,
            _quotient,
            _reject_zero_divisor,
            shortcut="/",
        ),
        Operation(
            "power", "^", "Power", 2, MAX_OPERANDS, _power,
            shortcut="^",
        ),
        Operation(
            "modulo",
            "%",
            "Modulo",
            2,
            MAX_OPERANDS,
            _remainder,
            _reject_zero_modulus,
            shortcut="%",
        ),
        Operation(
            "integer_division",
            "//",
            "Integer division",
            2,
            MAX_OPERANDS,
            _floor_quotient,
            _reject_zero_divisor,
            shortcut="\\",
        ),
        Operation(
            "square_root",
            "√",
            "Square root",
            1,
            1,
            _square_root,
            _reject_negative_radicand,
            notation="prefix",
            shortcut="r",
        ),
    )
}

#: Registry order drives every operation list the API and the browser render.
OPERATION_ORDER: tuple[str, ...] = tuple(OPERATIONS)
CALCULATION_TYPES = frozenset(OPERATIONS)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def resolve_operation(calculation_type: str) -> Operation:
    """Look up one operation, rejecting anything outside the registry."""
    operation = OPERATIONS.get(str(calculation_type).lower())
    if operation is None:
        raise ValueError(f"Unsupported calculation type: {calculation_type}")
    return operation


def operation_symbol(calculation_type: str) -> str:
    """Return a display symbol, tolerating rows written by older releases."""
    operation = OPERATIONS.get(str(calculation_type).lower())
    return operation.symbol if operation is not None else "?"


def validate_inputs(calculation_type: str, inputs: list[float]) -> list[float]:
    """Return normalized finite inputs or raise a useful validation error."""
    operation = resolve_operation(calculation_type)
    if len(inputs) < operation.minimum_operands:
        raise ValueError(MINIMUM_OPERAND_MESSAGES[operation.minimum_operands])
    if len(inputs) > operation.maximum_operands:
        raise ValueError(
            f"No more than {operation.maximum_operands} numbers are allowed."
        )

    normalized = [float(value) for value in inputs]
    if not all(math.isfinite(value) for value in normalized):
        raise ValueError("Every input must be a finite number.")

    rejection = operation.reject(normalized) if operation.reject else None
    if rejection is not None:
        raise ValueError(rejection)
    return normalized


def calculate_result(calculation_type: str, inputs: list[float]) -> float:
    """Apply one registered operation to validated operands.

    Validating the operands is not enough on its own: finite inputs can still
    produce an unstorable result. ``2 ** 5000`` overflows, and a fractional
    exponent over a negative base returns a complex number rather than
    raising. Both are caught here so the column always receives a real float.
    """
    operation = resolve_operation(calculation_type)
    values = validate_inputs(calculation_type, inputs)

    try:
        result = operation.apply(values)
    except ArithmeticError as exc:
        raise ValueError(
            f"{operation.label} could not be computed with those numbers."
        ) from exc

    if isinstance(result, complex) or not math.isfinite(result):
        raise ValueError(
            f"{operation.label} produced a result outside the finite range."
        )
    return float(result)


class Calculation(Base):
    """A calculation owned by one authenticated user identity."""

    __tablename__ = "calculations"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    inputs: Mapped[list[float]] = mapped_column(JSON, nullable=False)
    result: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )

    @classmethod
    def create(
        cls,
        calculation_type: str,
        user_id: str,
        inputs: list[float],
    ) -> "Calculation":
        normalized_type = calculation_type.lower()
        normalized_inputs = validate_inputs(normalized_type, inputs)
        return cls(
            user_id=str(user_id),
            type=normalized_type,
            inputs=normalized_inputs,
            result=calculate_result(normalized_type, normalized_inputs),
        )

    def replace_inputs(self, inputs: list[float]) -> None:
        normalized_inputs = validate_inputs(self.type, inputs)
        self.inputs = normalized_inputs
        self.result = calculate_result(self.type, normalized_inputs)
        self.updated_at = utc_now()
