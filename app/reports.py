"""Owner-scoped reporting logic for the calculation history dashboard."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from datetime import datetime, time, timedelta, timezone
from math import ceil
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.calculations import (
    Calculation,
    OPERATION_ORDER,
    OPERATIONS,
    operation_symbol,
)
from app.schemas import CalculationType, HistoryPeriod, HistorySort

PERIOD_DAYS = {
    HistoryPeriod.WEEK: 7,
    HistoryPeriod.MONTH: 30,
    HistoryPeriod.QUARTER: 90,
}


def _utc(value: datetime) -> datetime:
    """Normalize database timestamps, including SQLite's naive values."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _rounded(value: float | None) -> float | None:
    return round(value, 4) if value is not None else None


def format_number(value: float) -> str:
    """Create a compact, stable numeric representation for expressions."""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.4f}".rstrip("0").rstrip(".")


def calculation_expression(calculation: Any) -> str:
    operator = operation_symbol(calculation.type)
    operands = [format_number(float(value)) for value in calculation.inputs]

    operation = OPERATIONS.get(str(calculation.type).lower())
    if operation is not None and operation.notation == "prefix":
        return f"{operator}{operands[0]}"
    return f" {operator} ".join(operands)


def summarize_history(calculations: Iterable[Any]) -> dict[str, Any]:
    records = list(calculations)
    if not records:
        return {
            "total_calculations": 0,
            "average_operands": None,
            "average_operand_value": None,
            "average_result": None,
            "highest_result": None,
            "lowest_result": None,
            "latest_activity": None,
            "most_used_operation": None,
        }

    results = [float(record.result) for record in records]
    operands = [
        float(value)
        for record in records
        for value in record.inputs
    ]
    counts = Counter(record.type for record in records)
    most_used = min(
        OPERATION_ORDER,
        key=lambda operation: (
            -counts[operation],
            OPERATION_ORDER.index(operation),
        ),
    )
    return {
        "total_calculations": len(records),
        "average_operands": _rounded(
            sum(len(record.inputs) for record in records) / len(records)
        ),
        "average_operand_value": _rounded(sum(operands) / len(operands)),
        "average_result": _rounded(sum(results) / len(results)),
        "highest_result": max(results),
        "lowest_result": min(results),
        "latest_activity": max(_utc(record.updated_at) for record in records),
        "most_used_operation": most_used,
    }


def operation_statistics(calculations: Iterable[Any]) -> list[dict[str, Any]]:
    records = list(calculations)
    counts = Counter(record.type for record in records)
    total = len(records)
    return [
        {
            "operation": operation,
            "count": counts[operation],
            "percentage": round(counts[operation] / total * 100, 1) if total else 0,
        }
        for operation in OPERATION_ORDER
    ]


def activity_series(
    calculations: Iterable[Any],
    period: HistoryPeriod,
    *,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    records = list(calculations)
    current = _utc(now or datetime.now(timezone.utc))
    counts = Counter(_utc(record.created_at).date() for record in records)

    if period in PERIOD_DAYS:
        number_of_days = PERIOD_DAYS[period]
        dates = [
            current.date() - timedelta(days=offset)
            for offset in range(number_of_days - 1, -1, -1)
        ]
    elif records:
        first = min(counts)
        span = (current.date() - first).days + 1
        # Keep the all-time chart legible while the ledger remains complete.
        number_of_days = min(max(span, 1), 90)
        dates = [
            current.date() - timedelta(days=offset)
            for offset in range(number_of_days - 1, -1, -1)
        ]
    else:
        dates = []

    return [{"date": day, "count": counts[day]} for day in dates]


def _period_start(period: HistoryPeriod, now: datetime) -> datetime | None:
    days = PERIOD_DAYS.get(period)
    if days is None:
        return None
    start_day = now.date() - timedelta(days=days - 1)
    return datetime.combine(start_day, time.min, tzinfo=timezone.utc)


def filter_history(
    calculations: Iterable[Any],
    *,
    period: HistoryPeriod,
    operation: CalculationType | None = None,
    search: str = "",
    now: datetime | None = None,
) -> list[Any]:
    current = _utc(now or datetime.now(timezone.utc))
    start = _period_start(period, current)
    needle = search.strip().casefold()
    filtered = []

    for record in calculations:
        if start and _utc(record.created_at) < start:
            continue
        if operation and record.type != operation.value:
            continue
        searchable = " ".join(
            (
                record.type,
                calculation_expression(record),
                format_number(float(record.result)),
            )
        ).casefold()
        if needle and needle not in searchable:
            continue
        filtered.append(record)
    return filtered


def sort_history(calculations: Iterable[Any], sort: HistorySort) -> list[Any]:
    records = list(calculations)
    if sort == HistorySort.OLDEST:
        return sorted(records, key=lambda record: (_utc(record.created_at), record.id))
    if sort == HistorySort.RESULT_ASC:
        return sorted(records, key=lambda record: (record.result, record.id))
    if sort == HistorySort.RESULT_DESC:
        return sorted(records, key=lambda record: (-record.result, record.id))
    return sorted(
        records,
        key=lambda record: (_utc(record.created_at), record.id),
        reverse=True,
    )


def build_history_report(
    db: Session,
    user_id: str,
    *,
    period: HistoryPeriod = HistoryPeriod.MONTH,
    operation: CalculationType | None = None,
    search: str = "",
    sort: HistorySort = HistorySort.NEWEST,
    page: int = 1,
    page_size: int = 8,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Build one validated report from records owned by exactly one user."""
    records = db.scalars(
        select(Calculation).where(Calculation.user_id == str(user_id))
    ).all()
    filtered = filter_history(
        records,
        period=period,
        operation=operation,
        search=search,
        now=now,
    )
    ordered = sort_history(filtered, sort)
    total_items = len(ordered)
    total_pages = max(1, ceil(total_items / page_size))
    safe_page = min(page, total_pages)
    start = (safe_page - 1) * page_size
    page_records = ordered[start : start + page_size]

    return {
        "period": period,
        "summary": summarize_history(filtered),
        "operations": operation_statistics(filtered),
        "activity": activity_series(filtered, period, now=now),
        "items": [
            {
                "id": record.id,
                "user_id": record.user_id,
                "type": record.type,
                "inputs": record.inputs,
                "result": record.result,
                "created_at": record.created_at,
                "updated_at": record.updated_at,
                "expression": calculation_expression(record),
            }
            for record in page_records
        ],
        "page": safe_page,
        "page_size": page_size,
        "total_pages": total_pages,
        "total_items": total_items,
    }
