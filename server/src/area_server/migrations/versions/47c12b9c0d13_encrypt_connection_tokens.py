"""Encrypt existing OAuth tokens. Column storage remains text."""

import sqlalchemy as sa
from alembic import op

from area_server.connections.crypto import token_cipher

revision = "47c12b9c0d13"
down_revision = "47b12b9c0d12"
branch_labels = None
depends_on = None


def upgrade() -> None:
    cipher = token_cipher()
    conn = op.get_bind()
    rows = conn.execute(sa.text("SELECT id, access_token, refresh_token FROM connections"))
    for row in rows:
        conn.execute(
            sa.text(
                "UPDATE connections SET access_token = :access, refresh_token = :refresh "
                "WHERE id = :id"
            ),
            {
                "id": row.id,
                "access": cipher.encrypt(row.access_token.encode()).decode(),
                "refresh": (
                    cipher.encrypt(row.refresh_token.encode()).decode()
                    if row.refresh_token is not None
                    else None
                ),
            },
        )


def downgrade() -> None:
    # Never silently restore plaintext secrets when rolling back a deployment.
    raise RuntimeError("Token encryption cannot be downgraded; restore a secure backup instead")
