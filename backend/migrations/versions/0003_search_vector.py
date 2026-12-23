"""Let PostgreSQL fill file_chunks.search_vector.

The old column was never filled, so keyword search found nothing. The new one is computed for
every stored chunk, so nothing needs to be indexed again.
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # An earlier version of init_db() may already have made this change.
    is_generated = op.get_bind().execute(sa.text("""
        SELECT attgenerated = 's' FROM pg_attribute
        WHERE attrelid = 'file_chunks'::regclass
          AND attname = 'search_vector' AND NOT attisdropped
    """)).scalar()
    if is_generated:
        return
    op.execute("""
        ALTER TABLE file_chunks
            DROP COLUMN IF EXISTS search_vector,
            ADD COLUMN search_vector tsvector
                GENERATED ALWAYS AS (to_tsvector('english', content)) STORED
    """)
    op.create_index(
        "ix_file_chunks_search_vector", "file_chunks", ["search_vector"],
        postgresql_using="gin", if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index("ix_file_chunks_search_vector", "file_chunks")
    op.execute("ALTER TABLE file_chunks DROP COLUMN search_vector, ADD COLUMN search_vector tsvector")
