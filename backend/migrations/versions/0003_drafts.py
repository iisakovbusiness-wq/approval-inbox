"""Room for the draft: category, team and reply.

Nothing can be approved without a complete draft, whatever the application does.

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("requests", sa.Column("category", sa.String(20)))
    op.add_column("requests", sa.Column("team", sa.String(20)))
    op.add_column("requests", sa.Column("reply", sa.Text()))
    op.create_check_constraint(
        "requests_approved_is_complete",
        "requests",
        "status <> 'approved' OR (num_nulls(category, team, reply) = 0 AND reply <> '')",
    )
    op.execute("GRANT UPDATE (category, team, reply) ON requests TO inbox_app")


def downgrade() -> None:
    op.drop_constraint("requests_approved_is_complete", "requests")
    op.drop_column("requests", "reply")
    op.drop_column("requests", "team")
    op.drop_column("requests", "category")
