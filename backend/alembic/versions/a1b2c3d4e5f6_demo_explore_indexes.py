"""Indexes for exploring the large fictional demo catalogue.

Revision ID: a1b2c3d4e5f6
Revises: f8c2d7e4a19b
"""
from alembic import op

revision = "a1b2c3d4e5f6"
down_revision = "f8c2d7e4a19b"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.create_index(
        "ix_programs_canonical_name_trgm", "programs", ["canonical_name"],
        postgresql_using="gin", postgresql_ops={"canonical_name": "gin_trgm_ops"},
        if_not_exists=True,
    )
    op.create_index(
        "ix_universities_canonical_name_trgm", "universities", ["canonical_name"],
        postgresql_using="gin", postgresql_ops={"canonical_name": "gin_trgm_ops"},
        if_not_exists=True,
    )
    op.create_index(
        "ix_programs_name_id", "programs", ["canonical_name", "id"], if_not_exists=True,
    )
    op.create_index(
        "ix_universities_name_id", "universities", ["canonical_name", "id"], if_not_exists=True,
    )


def downgrade():
    op.drop_index("ix_universities_name_id", table_name="universities", if_exists=True)
    op.drop_index("ix_programs_name_id", table_name="programs", if_exists=True)
    op.drop_index("ix_universities_canonical_name_trgm", table_name="universities", if_exists=True)
    op.drop_index("ix_programs_canonical_name_trgm", table_name="programs", if_exists=True)
