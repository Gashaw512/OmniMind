"""Trusted operator commands for linking and disabling organization users."""

from __future__ import annotations

import argparse
import sys
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from packages.core.config import get_settings
from packages.identity.models import AuditEvent, ExternalUserIdentity, Membership, User
from packages.identity.user_tokens import UserTokenVerifier


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    link = commands.add_parser("link", help="link an existing tenant user to an IdP subject")
    link.add_argument("--organization-id", type=uuid.UUID, required=True)
    link.add_argument("--user-id", type=uuid.UUID, required=True)
    link.add_argument("--issuer", required=True)
    link.add_argument("--subject", required=True)

    disable = commands.add_parser("disable", help="disable an organization user")
    disable.add_argument("--organization-id", type=uuid.UUID, required=True)
    disable.add_argument("--user-id", type=uuid.UUID, required=True)

    unlink = commands.add_parser("unlink", help="remove an IdP subject mapping")
    unlink.add_argument("--organization-id", type=uuid.UUID, required=True)
    unlink.add_argument("--issuer", required=True)
    unlink.add_argument("--subject", required=True)
    return parser


def _event(
    *, organization_id: uuid.UUID, user_id: uuid.UUID, action: str, details: dict[str, str]
) -> AuditEvent:
    return AuditEvent(
        organization_id=organization_id,
        actor_user_id=None,
        action=action,
        resource_type="user_identity",
        resource_id=user_id,
        details={"source": "trusted_admin_command", **details},
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    settings = get_settings()
    if not settings.migration_database_url:
        print("OMNIMIND_MIGRATION_DATABASE_URL is required", file=sys.stderr)
        return 2

    engine = create_engine(settings.migration_database_url, pool_pre_ping=True)
    try:
        with Session(engine) as session, session.begin():
            if args.command == "link":
                if not args.subject or len(args.subject) > 500:
                    print("Subject must contain 1 to 500 characters", file=sys.stderr)
                    return 2
                if not UserTokenVerifier.from_settings(settings).issuer_configured(
                    organization_id=args.organization_id, issuer=args.issuer
                ):
                    print("Issuer is not configured for this organization", file=sys.stderr)
                    return 2
                user = session.scalar(
                    select(User).where(
                        User.id == args.user_id,
                        User.organization_id == args.organization_id,
                        User.is_active.is_(True),
                    )
                )
                member = session.scalar(
                    select(Membership.id).where(
                        Membership.organization_id == args.organization_id,
                        Membership.user_id == args.user_id,
                    )
                )
                if user is None or member is None:
                    print("Active organization user and membership were not found", file=sys.stderr)
                    return 1
                session.add(
                    ExternalUserIdentity(
                        id=uuid.uuid4(),
                        organization_id=args.organization_id,
                        user_id=args.user_id,
                        issuer=args.issuer,
                        subject=args.subject,
                    )
                )
                session.add(
                    _event(
                        organization_id=args.organization_id,
                        user_id=args.user_id,
                        action="user_identity.linked",
                        details={"reason_code": "operator_link"},
                    )
                )
            elif args.command == "disable":
                user = session.scalar(
                    select(User).where(
                        User.id == args.user_id, User.organization_id == args.organization_id
                    )
                )
                if user is None:
                    print("Organization user was not found", file=sys.stderr)
                    return 1
                if user.is_active:
                    user.is_active = False
                    user.updated_at = datetime.now(UTC)
                    session.add(
                        _event(
                            organization_id=args.organization_id,
                            user_id=args.user_id,
                            action="user.disabled",
                            details={"reason_code": "operator_disabled"},
                        )
                    )
            else:
                identity = session.scalar(
                    select(ExternalUserIdentity).where(
                        ExternalUserIdentity.organization_id == args.organization_id,
                        ExternalUserIdentity.issuer == args.issuer,
                        ExternalUserIdentity.subject == args.subject,
                    )
                )
                if identity is None:
                    print("External user identity was not found", file=sys.stderr)
                    return 1
                session.add(
                    _event(
                        organization_id=args.organization_id,
                        user_id=identity.user_id,
                        action="user_identity.unlinked",
                        details={"reason_code": "operator_unlink"},
                    )
                )
                session.delete(identity)
        print(f"User identity {args.command} completed")
        return 0
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
