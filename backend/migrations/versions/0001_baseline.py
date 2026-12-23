"""Tables as they were before accounts.

Databases made by the old create_all() already have these tables, so every step is
"if not exists": on those databases this only records the version.
"""

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import TSVECTOR

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "files",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("path", sa.String, nullable=False),
        sa.Column("filename", sa.String),
        sa.Column("extension", sa.String),
        sa.Column("size_bytes", sa.Integer),
        sa.Column("mtime", sa.Float),
        sa.Column("status", sa.String),
        sa.Column("indexed_at", sa.DateTime),
        sa.Column("summary", sa.Text),
        sa.Column("summary_generated", sa.DateTime),
        sa.UniqueConstraint("path", name="files_path_key"),
        if_not_exists=True,
    )
    op.create_table(
        "file_chunks",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("file_id", sa.Integer, sa.ForeignKey("files.id")),
        sa.Column("chunk_index", sa.Integer),
        sa.Column("content", sa.Text),
        sa.Column("search_vector", TSVECTOR),
        sa.Column("embedding", Vector(384)),
        if_not_exists=True,
    )
    op.create_table(
        "index_jobs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("started_at", sa.DateTime),
        sa.Column("finished_at", sa.DateTime),
        sa.Column("status", sa.String),
        sa.Column("files_processed", sa.Integer),
        sa.Column("error_log", sa.Text),
        if_not_exists=True,
    )
    op.create_table(
        "source_folders",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("path", sa.String, nullable=False),
        sa.Column("added_at", sa.DateTime),
        sa.UniqueConstraint("path", name="source_folders_path_key"),
        if_not_exists=True,
    )
    op.create_table(
        "chat_sessions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("session_id", sa.String),
        sa.Column("created_at", sa.DateTime),
        sa.Column("last_interaction_at", sa.DateTime),
        if_not_exists=True,
    )
    op.create_index(
        "ix_chat_sessions_session_id", "chat_sessions", ["session_id"], unique=True, if_not_exists=True
    )
    op.create_table(
        "conversation_messages",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("session_id", sa.Integer, sa.ForeignKey("chat_sessions.id")),
        sa.Column("role", sa.String),
        sa.Column("content", sa.Text),
        sa.Column("created_at", sa.DateTime),
        sa.Column("results_json", sa.Text),
        if_not_exists=True,
    )


def downgrade() -> None:
    raise NotImplementedError("The baseline cannot be undone: it would drop every table.")
