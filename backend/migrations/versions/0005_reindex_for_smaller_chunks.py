"""Index every file again, because chunks are now cut to fit the embedding model.

Old chunks were longer than the model reads, so most of their text was missing from vector search.
They stay searchable until "Index folders" replaces them.
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE files SET status = 'pending' WHERE status IN ('embedded', 'extracted', 'ocr_low_confidence')"
    )


def downgrade() -> None:
    """Nothing to undo: the older code can use chunks of any size."""
