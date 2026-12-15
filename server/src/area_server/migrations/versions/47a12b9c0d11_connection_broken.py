"""Track broken OAuth connections."""

import sqlalchemy as sa
from alembic import op

revision = "47a12b9c0d11"
down_revision = "2abca076c361"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "connections", sa.Column("broken", sa.Boolean(), server_default=sa.false(), nullable=False)
    )


def downgrade() -> None:
    op.drop_column("connections", "broken")
