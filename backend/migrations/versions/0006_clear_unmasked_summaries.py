"""Clear saved summaries, because they were made from text without masking.

Sift makes each one again, with private details masked, the next time the file shows up in a search.
"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE files SET summary = NULL, summary_generated = NULL WHERE summary IS NOT NULL")


def downgrade() -> None:
    """Nothing to undo: summaries are made again when they are needed."""
