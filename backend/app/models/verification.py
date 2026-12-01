"""Recorded automated *pre-review* checks for programme evidence.

These checks are diagnostic, NOT fact verification and NOT publication approval.
A check never changes programmes, evidence facts, or review statuses.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPk


class ProgramEvidenceCheck(Base, UUIDPk):
    __tablename__ = "program_evidence_checks"
    __table_args__ = (
        Index("ix_program_evidence_checks_program_checked", "program_id", "checked_at"),
    )

    program_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("programs.id", ondelete="CASCADE"), nullable=False
    )
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    checks: Mapped[dict] = mapped_column(JSONB, nullable=False)
    blockers: Mapped[list] = mapped_column(JSONB, nullable=False)
    manual_review_required: Mapped[bool] = mapped_column(
        Boolean, server_default="true", nullable=False
    )
