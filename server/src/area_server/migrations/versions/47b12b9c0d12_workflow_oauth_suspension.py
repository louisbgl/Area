"""Remember workflows disabled by OAuth failures."""

import sqlalchemy as sa
from alembic import op

revision = "47b12b9c0d12"
down_revision = "47a12b9c0d11"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "workflows",
        sa.Column("oauth_suspended", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("workflows", "oauth_suspended")
