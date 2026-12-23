"""Store each file once, however its path was written.

Windows treats C:\\Users\\Me/Pictures and c:\\users\\me\\pictures as the same folder, but they were
saved as two files, so search listed them twice. This keeps the best copy of each file and saves
its path in the form registry.canonical_path() now uses. Nothing on disk is touched.
"""

import os
from collections import defaultdict

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def merge_duplicate_files(connection, path_module=os.path) -> None:
    copies = defaultdict(list)
    for row in connection.execute(sa.text("SELECT id, user_id, path, status, mtime FROM files")):
        # A path from another operating system can't be rewritten here, so leave it as it is.
        if path_module.isabs(row.path):
            path = path_module.normcase(path_module.abspath(row.path))
        else:
            path = row.path
        copies[(row.user_id, path)].append(row)

    duplicate_ids = []
    new_paths = []
    for (_, path), rows in copies.items():
        # Searchable copies first, then the most recently read one.
        rows.sort(key=lambda row: (row.status != "embedded", -(row.mtime or 0), row.id))
        duplicate_ids += [row.id for row in rows[1:]]
        if rows[0].path != path:
            new_paths.append({"id": rows[0].id, "path": path})

    # Delete first: a kept file may take over the path of a deleted one.
    if duplicate_ids:
        for statement in ("DELETE FROM file_chunks WHERE file_id = ANY(:ids)",
                          "DELETE FROM files WHERE id = ANY(:ids)"):
            connection.execute(sa.text(statement), {"ids": duplicate_ids})
    if new_paths:
        connection.execute(sa.text("UPDATE files SET path = :path WHERE id = :id"), new_paths)


def upgrade() -> None:
    merge_duplicate_files(op.get_bind())


def downgrade() -> None:
    """Nothing to undo: the table is unchanged, and the removed rows were extra copies."""
