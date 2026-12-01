"""Run full audited automatic approval independent of the browser.

Preview: python -m app.ingestion.fact_auto_approve_cli --admin-email admin@example.com
Execute: python -m app.ingestion.fact_auto_approve_cli --admin-email admin@example.com --execute
"""
from __future__ import annotations

import argparse
import json

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Role, User, UserRole
from app.services.auto_approve_facts import run_page


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--admin-email", required=True)
    parser.add_argument("--execute", action="store_true", help="Approve eligible facts (default preview only)")
    parser.add_argument("--batch-size", type=int, default=100)
    args = parser.parse_args()
    if not 1 <= args.batch_size <= 100:
        parser.error("--batch-size must be 1..100")
    cursor = None
    totals = {"checked": 0, "eligible": 0, "approved": 0, "skipped": 0}
    while True:
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == args.admin_email))
            if user is None or str(user.status) != "active":
                parser.error("An existing active administrator account is required")
            roles = db.scalars(select(Role.key).join(UserRole, Role.id == UserRole.role_id)
                               .where(UserRole.user_id == user.id)).all()
            if "admin" not in {str(role) for role in roles}:
                parser.error("The actor must have the admin role")
            result = run_page(db, user, cursor=cursor, limit=args.batch_size,
                              dry_run=not args.execute)
            if args.execute:
                db.commit()
            for key in totals:
                totals[key] += result[key]
            cursor = result["next_cursor"]
            has_more = result["has_more"]
        print(json.dumps({"batch": result, "total": totals}, ensure_ascii=False, default=str), flush=True)
        if not has_more:
            break
    print(json.dumps({"finished": True, "totals": totals, "executed": args.execute}), flush=True)


if __name__ == "__main__":
    main()
