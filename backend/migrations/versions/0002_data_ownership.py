"""Give files, folders, index jobs and chats an owner.

Existing rows keep user_id NULL, which hides them from everyone until
`python -m app.claim_data` assigns them. Nothing is deleted.
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for table in ("files", "source_folders", "index_jobs", "chat_sessions"):
        op.add_column(table, sa.Column("user_id", sa.String, nullable=True))
    op.create_index("ix_index_jobs_user_id", "index_jobs", ["user_id"])

    # Two users may now index the same path, or use the same chat session ID, separately.
    op.drop_constraint("files_path_key", "files", type_="unique")
    op.create_unique_constraint("uq_files_user_id_path", "files", ["user_id", "path"])
    op.drop_constraint("source_folders_path_key", "source_folders", type_="unique")
    op.create_unique_constraint("uq_source_folders_user_id_path", "source_folders", ["user_id", "path"])
    op.drop_index("ix_chat_sessions_session_id", "chat_sessions")
    op.create_unique_constraint(
        "uq_chat_sessions_user_id_session_id", "chat_sessions", ["user_id", "session_id"]
    )


def downgrade() -> None:
    # Fails, changing nothing, if two users share a path or session ID: the old tables cannot hold both.
    op.drop_constraint("uq_chat_sessions_user_id_session_id", "chat_sessions", type_="unique")
    op.create_index("ix_chat_sessions_session_id", "chat_sessions", ["session_id"], unique=True)
    op.drop_constraint("uq_source_folders_user_id_path", "source_folders", type_="unique")
    op.create_unique_constraint("source_folders_path_key", "source_folders", ["path"])
    op.drop_constraint("uq_files_user_id_path", "files", type_="unique")
    op.create_unique_constraint("files_path_key", "files", ["path"])
    op.drop_index("ix_index_jobs_user_id", "index_jobs")
    for table in ("files", "source_folders", "index_jobs", "chat_sessions"):
        op.drop_column(table, "user_id")
