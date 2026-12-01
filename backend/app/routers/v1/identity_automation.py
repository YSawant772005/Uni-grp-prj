"""Read-only automated evidence prechecks; decisions remain in admin reviewer routes."""
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.permissions import require_roles
from app.db.session import get_db
from app.models import User
from app.services.identity_automation import assess_reviews

router = APIRouter(tags=["admin"])
REVIEWER = Depends(require_roles("reviewer", "admin"))


class IdentityPrecheckIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    review_ids: list[uuid.UUID] = Field(min_length=1, max_length=25)


@router.post("/admin/identity-reviews/automatic-check")
async def automatic_identity_check(payload: IdentityPrecheckIn,
                                   db: Session = Depends(get_db), user: User = REVIEWER):
    return assess_reviews(db, payload.review_ids)
