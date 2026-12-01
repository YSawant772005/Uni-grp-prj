"""Admin-only controlled auto-approval and audited manual correction endpoints."""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.permissions import require_roles
from app.db.session import get_db
from app.models import User
from app.services.auto_approve_facts import propose_correction, run_page

router = APIRouter(prefix="/admin", tags=["admin", "fact-auto-approval"])
ADMIN = Depends(require_roles("admin"))


class PageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cursor: uuid.UUID | None = None
    limit: int = Field(default=100, ge=1, le=100)
    dry_run: bool = True


class CorrectionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version_id: uuid.UUID
    value: dict
    reason: str = Field(min_length=15, max_length=2000)


@router.post("/facts/auto-approve-page")
async def auto_approve_page(payload: PageIn, request: Request,
                            db: Session = Depends(get_db), user: User = ADMIN):
    return run_page(db, user, cursor=payload.cursor, limit=payload.limit,
                    dry_run=payload.dry_run, request_id=getattr(request.state, "request_id", None))


@router.post("/facts/{fact_id}/corrections")
async def create_fact_correction(fact_id: uuid.UUID, payload: CorrectionIn,
                                 db: Session = Depends(get_db), user: User = ADMIN):
    return propose_correction(db, user, fact_id, value=payload.value,
                              reason=payload.reason, expected_version_id=payload.expected_version_id)
