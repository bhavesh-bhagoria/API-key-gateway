"""add monthly usage counter

Revision ID: c4a1b2d3e4f5
Revises: 1d6d190d69eb
"""

import sqlalchemy as sa
from alembic import op

revision = "c4a1b2d3e4f5"
down_revision = "1d6d190d69eb"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column(
            "monthly_used_requests",
            sa.Integer(),
            nullable=False,
            server_default="0"
        )
    )

    op.execute("""
        WITH current_periods AS (
            SELECT
                id,
                billing_period_start
                + (
                    GREATEST(
                        0,
                        FLOOR(
                            EXTRACT(
                                EPOCH FROM (
                                    CURRENT_TIMESTAMP - billing_period_start
                                )
                            ) / 2592000
                        )
                    )::double precision
                    * INTERVAL '30 days'
                ) AS period_start
            FROM organizations
        )
        UPDATE organizations AS o
        SET
            billing_period_start = p.period_start,
            monthly_used_requests = (
                SELECT COUNT(*)
                FROM usage_records AS u
                WHERE u.organization_id = o.id
                  AND u.created_at >= p.period_start
                  AND u.created_at < p.period_start + INTERVAL '30 days'
            )
        FROM current_periods AS p
        WHERE p.id = o.id
    """)


def downgrade() -> None:
    op.drop_column("organizations", "monthly_used_requests")
