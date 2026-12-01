"""Merge Main named-Master's preferences with source-backed catalogue pipeline.

Revision ID: c8e30fdb7412
Revises: 9c24a7e6d180, c41de67a920f

The two parent migrations are both applied before this no-op graph merge.
Do not run against a live database without a tested backup/recovery plan.
"""
from alembic import op  # noqa: F401

revision = "c8e30fdb7412"
down_revision = ("9c24a7e6d180", "c41de67a920f")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
