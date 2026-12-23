# Functions that talks to the DB (upsert file, query files)-uses what's in db/schemas.py

from app.db.schemas import SessionLocal, FileRecord

def upsert_file(user_id, path, filename, extension, size_bytes, mtime):
    session = SessionLocal()
    existing = session.query(FileRecord).filter_by(user_id=user_id, path=path).first()
    if existing:
        if existing.mtime != mtime:
            existing.size_bytes = size_bytes
            existing.mtime = mtime
            existing.status = "pending"
            existing.summary = None
            existing.summary_generated = None
    else:
        session.add(FileRecord(
            user_id=user_id, path=path, filename=filename, extension=extension,
            size_bytes=size_bytes, mtime=mtime, status="pending"
        ))
    session.commit()
    session.close()