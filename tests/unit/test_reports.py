"""Unit coverage for history summaries, filtering, sorting, and activity."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.reports import (
    activity_series,
    calculation_expression,
    filter_history,
    operation_statistics,
    sort_history,
    summarize_history,
)
from app.schemas import CalculationType, HistoryPeriod, HistorySort


def record(
    identifier: str,
    operation: str,
    inputs: list[float],
    result: float,
    created_at: datetime,
):
    return SimpleNamespace(
        id=identifier,
        type=operation,
        inputs=inputs,
        result=result,
        created_at=created_at,
        updated_at=created_at,
    )


def test_empty_history_has_predictable_report_defaults():
    assert summarize_history([]) == {
        "total_calculations": 0,
        "average_operands": None,
        "average_operand_value": None,
        "average_result": None,
        "highest_result": None,
        "lowest_result": None,
        "latest_activity": None,
        "most_used_operation": None,
    }
    assert all(item["count"] == 0 for item in operation_statistics([]))


def test_summary_computes_operand_and_result_statistics():
    now = datetime(2026, 8, 2, 12, tzinfo=timezone.utc)
    records = [
        record("a", "addition", [1, 2], 3, now - timedelta(days=2)),
        record("b", "subtraction", [10, 5, 2], 3, now),
        record("c", "addition", [4, 2], 6, now - timedelta(days=1)),
    ]

    summary = summarize_history(records)

    assert summary["total_calculations"] == 3
    assert summary["average_operands"] == 2.3333
    assert summary["average_operand_value"] == 3.7143
    assert summary["average_result"] == 4
    assert summary["highest_result"] == 6
    assert summary["lowest_result"] == 3
    assert summary["latest_activity"] == now
    assert summary["most_used_operation"] == "addition"


def test_operation_statistics_include_zeroes_and_percentages():
    now = datetime(2026, 8, 2, tzinfo=timezone.utc)
    records = [
        record("a", "addition", [1, 2], 3, now),
        record("b", "addition", [2, 2], 4, now),
        record("c", "division", [8, 2], 4, now),
    ]

    stats = {item["operation"]: item for item in operation_statistics(records)}

    assert stats["addition"] == {
        "operation": "addition",
        "count": 2,
        "percentage": 66.7,
    }
    assert stats["division"]["percentage"] == 33.3
    assert stats["multiplication"]["count"] == 0


def test_filtering_supports_period_operation_and_expression_search():
    now = datetime(2026, 8, 2, 12, tzinfo=timezone.utc)
    records = [
        record("a", "addition", [18, 24], 42, now - timedelta(days=1)),
        record("b", "division", [84, 2], 42, now - timedelta(days=2)),
        record("c", "addition", [1, 1], 2, now - timedelta(days=40)),
    ]

    filtered = filter_history(
        records,
        period=HistoryPeriod.MONTH,
        operation=CalculationType.ADDITION,
        search="18 + 24",
        now=now,
    )

    assert [item.id for item in filtered] == ["a"]
    assert calculation_expression(filtered[0]) == "18 + 24"


def test_sorting_is_stable_for_dates_and_results():
    now = datetime(2026, 8, 2, tzinfo=timezone.utc)
    records = [
        record("a", "addition", [1, 2], -4, now - timedelta(days=1)),
        record("b", "addition", [1, 2], 12, now),
        record("c", "addition", [1, 2], 3, now - timedelta(days=2)),
    ]

    assert [item.id for item in sort_history(records, HistorySort.NEWEST)] == [
        "b",
        "a",
        "c",
    ]
    assert [
        item.id for item in sort_history(records, HistorySort.RESULT_ASC)
    ] == ["a", "c", "b"]


def test_week_activity_series_includes_quiet_days():
    now = datetime(2026, 8, 2, 12, tzinfo=timezone.utc)
    records = [
        record("a", "addition", [1, 2], 3, now),
        record("b", "addition", [2, 3], 5, now),
        record("c", "division", [8, 2], 4, now - timedelta(days=3)),
    ]

    activity = activity_series(records, HistoryPeriod.WEEK, now=now)

    assert len(activity) == 7
    assert activity[-1] == {"date": now.date(), "count": 2}
    assert activity[-4] == {
        "date": (now - timedelta(days=3)).date(),
        "count": 1,
    }
