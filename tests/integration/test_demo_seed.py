"""The local sample history is useful, valid, and safely idempotent."""

from app.calculations import OPERATION_ORDER
from app.database import SessionLocal
from app.schemas import HistoryPeriod
from app.reports import build_history_report
from scripts.seed_demo_history import DEMO_CALCULATIONS, seed_demo_history


def test_demo_history_seed_is_idempotent_and_reportable():
    with SessionLocal() as db:
        user_id, created = seed_demo_history(db)
        same_user_id, created_again = seed_demo_history(db)
        report = build_history_report(
            db,
            user_id,
            period=HistoryPeriod.ALL,
        )

    assert same_user_id == user_id
    assert created == len(DEMO_CALCULATIONS)
    assert created_again == 0
    assert report["summary"]["total_calculations"] == len(DEMO_CALCULATIONS)
    assert [item["operation"] for item in report["operations"]] == list(
        OPERATION_ORDER
    )
    assert all(item["count"] >= 1 for item in report["operations"])
