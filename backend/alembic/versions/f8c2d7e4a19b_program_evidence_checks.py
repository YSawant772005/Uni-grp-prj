"""Append-only automated programme evidence inspection results.

Revision ID: f8c2d7e4a19b
Revises: c8e30fdb7412
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "f8c2d7e4a19b"
down_revision = "c8e30fdb7412"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "program_evidence_checks",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("program_id", sa.Uuid(), sa.ForeignKey("programs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("status", sa.String(40), nullable=False),
        sa.Column("checks", postgresql.JSONB(), nullable=False),
        sa.Column("blockers", postgresql.JSONB(), nullable=False),
        sa.Column("manual_review_required", sa.Boolean(), server_default=sa.text('true'), nullable=False),
    )
    op.create_index(
        "ix_program_evidence_checks_program_checked",
        "program_evidence_checks", ["program_id", "checked_at"],
    )


def downgrade():
    # Never discard existing quality-control history without an explicit migration plan.
    raise RuntimeError("Refusing to drop programme evidence-check history automatically.")
