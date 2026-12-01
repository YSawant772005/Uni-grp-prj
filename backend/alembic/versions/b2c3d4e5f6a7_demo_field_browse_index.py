"""Cover field-filtered demo catalogue browsing.

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
"""
from alembic import op

revision = "b2c3d4e5f6a7"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "ix_programs_field_public_name",
        "programs",
        ["field_id", "publication_status", "is_active", "degree_level", "canonical_name", "id"],
        if_not_exists=True,
    )


def downgrade():
    op.drop_index("ix_programs_field_public_name", table_name="programs", if_exists=True)
