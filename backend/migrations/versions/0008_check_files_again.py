"""Check again the files that were not kept private, because the rules now catch more ID documents."""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE files SET kept_private = NULL WHERE kept_private IS FALSE")


def downgrade() -> None:
    """Nothing to undo: files are checked again when they are next found."""
