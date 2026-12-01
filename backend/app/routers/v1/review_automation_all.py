"""Authenticated admin-only batch review automation (four categories)."""
from __future__ import annotations

import uuid
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.permissions import require_roles
from app.db.session import get_db
from app.models import User
from app.services.review_automation_all import CATEGORIES, run_page

router = APIRouter(prefix='/admin/review-automation', tags=['admin-review-automation'])
ADMIN = Depends(require_roles('admin'))


class ReviewAutomationIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    cursor: uuid.UUID | None = None
    limit: int = Field(default=25, ge=1, le=25)
    dry_run: bool = True


@router.post('/{category}/page')
async def review_automation_page(category: str, payload: ReviewAutomationIn, request: Request,
                                 db: Session = Depends(get_db), user: User = ADMIN):
    return run_page(db, user, category=category, cursor=payload.cursor, limit=payload.limit,
                    dry_run=payload.dry_run, request_id=getattr(request.state, 'request_id', None))
