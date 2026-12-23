# Functions that talks to the DB (upsert file, query files)-uses what's in db/schemas.py

import os

from app.db.schemas import SessionLocal, FileChunk, FileRecord


def canonical_path(path: str) -> str:
    """One spelling per file: Windows ignores letter case and accepts both slashes."""
    return os.path.normcase(os.path.abspath(path))


def is_within(path: str, root: str) -> bool:
    try:
        candidate = canonical_path(path)
        parent = canonical_path(root)
        return os.path.commonpath((candidate, parent)) == parent
    except ValueError:
        return False


def _is_gone(path: str) -> bool:
    try:
        os.stat(path)
    except (FileNotFoundError, NotADirectoryError):
        return True
    except OSError:
        return False  # unreadable right now, which doesn't mean deleted
    return False


def remove_missing_files(user_id: str, roots: list[str]) -> int:
    """Forget the user's files under roots that no longer exist on disk.

    A root that can't be found, such as an unplugged drive, is skipped, so its files stay indexed.
    """
    available_roots = [root for root in roots if os.path.isdir(root)]
    session = SessionLocal()
    try:
        missing_ids = [
            file_id
            for file_id, path in session.query(FileRecord.id, FileRecord.path).filter_by(user_id=user_id)
            if any(is_within(path, root) for root in available_roots) and _is_gone(path)
        ]
        if missing_ids:
            session.query(FileChunk).filter(FileChunk.file_id.in_(missing_ids)).delete(
                synchronize_session=False
            )
            session.query(FileRecord).filter(FileRecord.id.in_(missing_ids)).delete(
                synchronize_session=False
            )
            session.commit()
        return len(missing_ids)
    finally:
        session.close()


def upsert_file(user_id, path, filename, extension, size_bytes, mtime):
    path = canonical_path(path)
    session = SessionLocal()
    existing = session.query(FileRecord).filter_by(user_id=user_id, path=path).first()
    if existing:
        if existing.mtime != mtime:
            existing.size_bytes = size_bytes
            existing.mtime = mtime
            existing.status = "pending"
            existing.summary = None
            existing.summary_generated = None
            existing.kept_private = None
    else:
        session.add(FileRecord(
            user_id=user_id, path=path, filename=filename, extension=extension,
            size_bytes=size_bytes, mtime=mtime, status="pending"
        ))
    session.commit()
    session.close()