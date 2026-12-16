"""Add persistent workflow archival."""

import sqlalchemy as sa
from alembic import op

revision = "47d12b9c0d14"
down_revision = "47c12b9c0d13"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "workflows", sa.Column("archived", sa.Boolean(), server_default=sa.false(), nullable=False)
    )


def downgrade() -> None:
    op.drop_column("workflows", "archived")
