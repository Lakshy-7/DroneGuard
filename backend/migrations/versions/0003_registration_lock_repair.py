"""Repair registration lock schemas created before migration 0002 was tracked."""
from migrations.registration_lock import ensure_registration_lock

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    ensure_registration_lock()


def downgrade() -> None:
    pass
