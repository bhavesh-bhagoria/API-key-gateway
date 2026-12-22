
"""add usage records organization created at index

Revision ID: 1d6d190d69eb
Revises: 3be20c08eeea
"""

from alembic import op

revision = "1d6d190d69eb"
down_revision = "3be20c08eeea"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_usage_records_org_created",
        "usage_records",
        ["organization_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_usage_records_org_created",
        table_name="usage_records",
    )

