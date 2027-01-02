"""Fake-user seeding and safe audit summaries for the local identity demo."""

from __future__ import annotations

import argparse
import json
import uuid
from collections.abc import Sequence

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from packages.core.config import get_settings
from packages.identity.models import AuditEvent, Membership, User

TELLER_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")
LOAN_OFFICER_ID = uuid.UUID("22222222-2222-4222-8222-222222222222")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    seed = commands.add_parser("seed-users")
    seed.add_argument("--organization-id", type=uuid.UUID, required=True)
    audit = commands.add_parser("audit")
    audit.add_argument("--organization-id", type=uuid.UUID, required=True)
    args = parser.parse_args(argv)

    url = get_settings().migration_database_url
    if not url:
        parser.error("OMNIMIND_MIGRATION_DATABASE_URL is required")
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with Session(engine) as session, session.begin():
            if args.command == "seed-users":
                users = (
                    (TELLER_ID, "teller@example.test", "Demo Teller"),
                    (LOAN_OFFICER_ID, "loan-officer@example.test", "Demo Loan Officer"),
                )
                for user_id, email, display_name in users:
                    session.add(
                        User(
                            id=user_id,
                            organization_id=args.organization_id,
                            email=email,
                            display_name=display_name,
                        )
                    )
                # SQLAlchemy has no ORM relationship edge between these rows, so
                # explicitly persist the FK targets before adding memberships.
                session.flush()
                for user_id, _, _ in users:
                    session.add(
                        Membership(
                            id=uuid.uuid4(),
                            organization_id=args.organization_id,
                            user_id=user_id,
                            role="member",
                        )
                    )
                output: object = {
                    "teller_user_id": str(TELLER_ID),
                    "loan_officer_user_id": str(LOAN_OFFICER_ID),
                }
            else:
                rows = session.scalars(
                    select(AuditEvent)
                    .where(
                        AuditEvent.organization_id == args.organization_id,
                        AuditEvent.action.in_(["user_identity.accepted", "user_identity.rejected"]),
                    )
                    .order_by(AuditEvent.created_at)
                ).all()
                output = [
                    {
                        "action": row.action,
                        "user_id": str(row.actor_user_id) if row.actor_user_id else None,
                        "reason_code": row.details.get("reason_code"),
                    }
                    for row in rows
                ]
        print(json.dumps(output, sort_keys=True))
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
