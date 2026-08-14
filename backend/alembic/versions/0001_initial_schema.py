"""Create the initial SemiScope evidence schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-08-14
"""

from alembic import op

from semiscope.domain import Base


revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind(), checkfirst=True)


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind(), checkfirst=True)
