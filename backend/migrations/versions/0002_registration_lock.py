"""Serialize first-admin registration across application instances."""
from alembic import op

from migrations.registration_lock import ensure_registration_lock

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    ensure_registration_lock()


def downgrade() -> None:
    pass
