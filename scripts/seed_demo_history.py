"""Create an opt-in demo account with a visually useful calculation history."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import create_user, find_user
from app.calculations import Calculation
from app.database import Base, SessionLocal, engine
from app.schemas import UserCreate

DEMO_EMAIL = "demo@example.com"
DEMO_USERNAME = "history_demo"
DEMO_PASSWORD = "DemoHistory42!"

# Operation, operands, days ago, hour. The distribution deliberately creates
# a lively timeline, varied summary values, and every supported operation.
DEMO_CALCULATIONS = (
    ("addition", [18, 24], 0, 9),
    ("division", [144, 12], 0, 15),
    ("multiplication", [7.5, 8], 1, 11),
    ("subtraction", [10, 16], 2, 16),
    ("addition", [120, 35, 45], 3, 10),
    ("multiplication", [3, 7, 2], 3, 18),
    ("division", [256, 4, 2], 5, 14),
    ("addition", [-12, 30], 7, 8),
    ("subtraction", [90, 15, 20], 8, 17),
    ("multiplication", [-4, 6], 10, 12),
    ("addition", [2.25, 4.75, 3], 12, 9),
    ("division", [81, 3, 3], 14, 13),
    ("subtraction", [1000, 275], 16, 16),
    ("addition", [11, 22, 33, 44], 18, 10),
    ("multiplication", [1.5, 2, 10], 21, 15),
    ("division", [42, 2], 23, 11),
    ("addition", [365, 1], 26, 14),
    ("subtraction", [50, 12.5], 28, 9),
)


def seed_demo_history(
    db: Session,
    *,
    as_of: datetime | None = None,
) -> tuple[str, int]:
    """Return the demo user ID and number created; repeat calls create zero."""
    user = find_user(db, DEMO_EMAIL)
    if user is None:
        user = create_user(
            db,
            UserCreate(
                first_name="Ada",
                last_name="History",
                username=DEMO_USERNAME,
                email=DEMO_EMAIL,
                password=DEMO_PASSWORD,
                confirm_password=DEMO_PASSWORD,
            ),
        )

    existing = db.scalar(
        select(func.count(Calculation.id)).where(Calculation.user_id == user.id)
    )
    if existing:
        return user.id, 0

    anchor = (as_of or datetime.now(timezone.utc)).astimezone(timezone.utc)
    anchor = anchor.replace(minute=0, second=0, microsecond=0)
    for operation, inputs, days_ago, hour in DEMO_CALCULATIONS:
        calculation = Calculation.create(operation, user.id, inputs)
        timestamp = (anchor - timedelta(days=days_ago)).replace(hour=hour)
        calculation.created_at = timestamp
        calculation.updated_at = timestamp
        db.add(calculation)
    db.commit()
    return user.id, len(DEMO_CALCULATIONS)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed the local demo calculation history once."
    )
    parser.parse_args()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        _, created = seed_demo_history(db)

    if created:
        print(f"Created {created} demo calculations.")
    else:
        print("Demo history already exists; no records were duplicated.")
    print(f"Login: {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
