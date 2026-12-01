"""Admin-only, read-only student account and shortlist activity views.

Keep student-owned recommendation snapshots and private profile details out of these
responses. The active session must have the admin role for *every* endpoint.
"""
from __future__ import annotations

import uuid
from math import ceil

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.permissions import require_roles
from app.db.session import get_db
from app.models import (
    Program, RecommendationItem, RecommendationRun, Role, SavedProgram,
    StudentProfile, University, User, UserRole,
)
from app.models.enums import RoleKey

router = APIRouter(prefix="/admin", tags=["admin-students"])
ADMIN = Depends(require_roles("admin"))


def _format_dt(value):
    return value.isoformat() if value else None


def _page(query, db: Session, page: int, page_size: int):
    """Return a true count and a deterministic page of user rows."""
    count = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    users = db.scalars(query.order_by(User.created_at.desc(), User.id)
        .offset((page - 1) * page_size).limit(page_size)).all()
    return int(count), users


def _user_filter(search: str | None):
    query = select(User)
    if search:
        term = f"%{search.strip()}%"
        query = query.where(or_(User.email.ilike(term), User.display_name.ilike(term)))
    return query


def _counts_for_users(db: Session, user_ids: list[uuid.UUID]):
    if not user_ids:
        return {}, {}, {}
    saved = dict(db.execute(select(SavedProgram.user_id, func.count())
        .where(SavedProgram.user_id.in_(user_ids))
        .group_by(SavedProgram.user_id)).all())
    runs = dict(db.execute(select(RecommendationRun.user_id, func.count())
        .where(RecommendationRun.user_id.in_(user_ids))
        .group_by(RecommendationRun.user_id)).all())
    profiles = dict(db.execute(select(StudentProfile.user_id, StudentProfile.profile_completed_at)
        .where(StudentProfile.user_id.in_(user_ids))).all())
    return saved, runs, profiles


@router.get("/student-accounts")
async def student_accounts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None, max_length=120),
    db: Session = Depends(get_db),
    user: User = ADMIN,
):
    """Account metadata only; never passwords, tokens or full profile contents."""
    total, users = _page(_user_filter(search), db, page, page_size)
    ids = [u.id for u in users]
    saved, runs, profiles = _counts_for_users(db, ids)
    return {
        "items": [{
            "id": str(u.id),
            "email": u.email,
            "display_name": u.display_name,
            "status": str(u.status),
            "roles": [str(role.key) for role in u.roles],
            "created_at": _format_dt(u.created_at),
            "last_login_at": _format_dt(u.last_login_at),
            "profile_exists": u.id in profiles,
            "profile_complete": profiles.get(u.id) is not None,
            "saved_count": int(saved.get(u.id, 0)),
            "run_count": int(runs.get(u.id, 0)),
        } for u in users],
        "page": page,
        "page_size": page_size,
        "total_items": total,
        "total_pages": ceil(total / page_size),
    }


@router.get("/student-shortlists")
async def student_shortlists(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    search: str | None = Query(None, max_length=120),
    user_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
    user: User = ADMIN,
):
    """Show saved shortlists and recommendation runs by student, separately.

    Historical runs may have zero results after a catalogue reset; no programme
    titles are fabricated and no snapshots or personal notes are returned.
    """
    student_ids = select(UserRole.user_id).join(Role, UserRole.role_id == Role.id).where(
        Role.key == RoleKey.student,
    )
    query = _user_filter(search).where(User.id.in_(student_ids))
    if user_id is not None:
        query = query.where(User.id == user_id)
    total, users = _page(query, db, page, page_size)
    ids = [u.id for u in users]
    saved_counts, run_counts, _ = _counts_for_users(db, ids)
    items = []
    for u in users:
        saved_rows = db.execute(
            select(SavedProgram.created_at, Program.id, Program.canonical_name,
                   University.canonical_name, University.country_code)
            .join(Program, SavedProgram.program_id == Program.id)
            .join(University, Program.university_id == University.id)
            .where(SavedProgram.user_id == u.id)
            .order_by(SavedProgram.created_at.desc())
            .limit(6)
        ).all()
        recent_runs = db.scalars(select(RecommendationRun)
            .where(RecommendationRun.user_id == u.id)
            .order_by(RecommendationRun.created_at.desc()).limit(4)).all()
        run_ids = [run.id for run in recent_runs]
        item_counts = dict(db.execute(
            select(RecommendationItem.run_id, func.count())
            .where(RecommendationItem.run_id.in_(run_ids))
            .group_by(RecommendationItem.run_id)
        ).all()) if run_ids else {}
        items.append({
            "user_id": str(u.id),
            "display_name": u.display_name,
            "email": u.email,
            "saved_count": int(saved_counts.get(u.id, 0)),
            "run_count": int(run_counts.get(u.id, 0)),
            "saved_programs": [{
                "program_id": str(pid), "program_name": name,
                "university_name": uni, "country_code": country,
                "saved_at": _format_dt(created),
            } for created, pid, name, uni, country in saved_rows],
            "recent_runs": [{
                "id": str(run.id), "status": str(run.status),
                "created_at": _format_dt(run.created_at),
                "completed_at": _format_dt(run.completed_at),
                "result_count": int(item_counts.get(run.id, 0)),
            } for run in recent_runs],
        })
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total_items": total,
        "total_pages": ceil(total / page_size),
    }
