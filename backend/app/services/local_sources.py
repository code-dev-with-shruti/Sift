import logging
import os
import threading
from datetime import datetime
from pathlib import Path

from app.db.schemas import FileRecord, IndexJob, SessionLocal, SourceFolder
from app.services.crawler import crawl_paths
from app.services.embed_runner import embed_pending_chunks
from app.services.indexer import process_pending_files

logger = logging.getLogger(__name__)
_index_lock = threading.Lock()
_index_threads: dict[str, threading.Thread] = {}  # user ID -> that user's indexing worker
_ACTIVE_STATES = {"scanning", "extracting", "embedding"}


def _is_indexing(user_id: str) -> bool:
    thread = _index_threads.get(user_id)
    return thread is not None and thread.is_alive()


class LocalSourceError(ValueError):
    pass


class FolderPickerError(RuntimeError):
    pass


def _serialize_source(source: SourceFolder) -> dict:
    return {
        "id": source.id,
        "path": source.path,
        "added_at": source.added_at.isoformat() if source.added_at else None,
    }


def _serialize_job(job: IndexJob | None) -> dict:
    if job is None:
        return {
            "id": None,
            "status": "idle",
            "files_processed": 0,
            "started_at": None,
            "finished_at": None,
            "error": None,
        }
    return {
        "id": job.id,
        "status": job.status,
        "files_processed": job.files_processed or 0,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "finished_at": job.finished_at.isoformat() if job.finished_at else None,
        "error": "Indexing failed. Check the local app logs, then try again."
        if job.status == "failed"
        else None,
    }


def add_source_folder(user_id: str, path: str) -> dict:
    if not path or not path.strip():
        raise LocalSourceError("Choose a folder on this computer.")
    try:
        folder = Path(path).expanduser().resolve(strict=True)
    except (OSError, RuntimeError) as error:
        raise LocalSourceError("That folder could not be opened.") from error

    if not folder.is_dir():
        raise LocalSourceError("Choose a folder on this computer.")

    normalized_path = os.path.normcase(str(folder))
    session = SessionLocal()
    try:
        source = session.query(SourceFolder).filter_by(user_id=user_id, path=normalized_path).first()
        if source is None:
            source = SourceFolder(user_id=user_id, path=normalized_path)
            session.add(source)
            session.commit()
            session.refresh(source)
        return _serialize_source(source)
    finally:
        session.close()


def select_source_folder(user_id: str) -> dict | None:
    try:
        import tkinter as tk
        from tkinter import filedialog
    except ImportError as error:
        logger.exception("Tkinter is unavailable for the local folder picker")
        raise FolderPickerError(
            "The folder picker is unavailable. Run Sift on the Windows desktop."
        ) from error

    root = None
    try:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        selected = filedialog.askdirectory(
            parent=root,
            title="Choose a folder for Sift",
            mustexist=True,
        )
    except (OSError, tk.TclError) as error:
        logger.exception("Could not open the local folder picker")
        raise FolderPickerError(
            "The folder picker is unavailable. Run Sift on the Windows desktop."
        ) from error
    finally:
        if root is not None:
            try:
                root.destroy()
            except tk.TclError:
                logger.warning("Could not close the local folder picker window")

    if not selected:
        return None
    return add_source_folder(user_id, selected)


def _is_within(path: str, root: str) -> bool:
    try:
        candidate = os.path.normcase(os.path.abspath(path))
        parent = os.path.normcase(os.path.abspath(root))
        return os.path.commonpath((candidate, parent)) == parent
    except ValueError:
        return False


def remove_source_folder(user_id: str, source_id: int) -> None:
    with _index_lock:
        if _is_indexing(user_id):
            raise RuntimeError("Wait for indexing to finish before removing a folder.")

        session = SessionLocal()
        try:
            source = session.query(SourceFolder).filter_by(id=source_id, user_id=user_id).first()
            if source is None:
                raise LocalSourceError("That folder is no longer in Sift.")

            other_roots = [
                row.path
                for row in session.query(SourceFolder)
                .filter(SourceFolder.user_id == user_id, SourceFolder.id != source_id)
                .all()
            ]
            for record in session.query(FileRecord).filter_by(user_id=user_id).all():
                if _is_within(record.path, source.path) and not any(
                    _is_within(record.path, root) for root in other_roots
                ):
                    session.delete(record)

            session.delete(source)
            session.commit()
        finally:
            session.close()


def _update_job(
    job_id: int,
    status: str,
    files_processed: int | None = None,
    error: Exception | None = None,
) -> None:
    session = SessionLocal()
    try:
        job = session.get(IndexJob, job_id)
        if job is None:
            raise RuntimeError("The indexing job no longer exists.")
        job.status = status
        if files_processed is not None:
            job.files_processed = files_processed
        if error is not None:
            job.error_log = f"{type(error).__name__}: {error}"[:4000]
        if status in {"completed", "failed", "interrupted"}:
            job.finished_at = datetime.utcnow()
        session.commit()
    finally:
        session.close()


def _run_index_job(user_id: str, job_id: int, roots: list[str]) -> None:
    try:
        files_found = crawl_paths(user_id, roots)
        _update_job(job_id, "extracting", files_processed=files_found)
        process_pending_files(user_id)
        _update_job(job_id, "embedding")
        embed_pending_chunks(user_id)
        _update_job(job_id, "completed")
    except Exception as error:
        logger.exception("Local file indexing failed")
        try:
            _update_job(job_id, "failed", error=error)
        except Exception:
            logger.exception("Could not record the local indexing failure")


def _latest_job(session, user_id: str) -> IndexJob | None:
    return session.query(IndexJob).filter_by(user_id=user_id).order_by(IndexJob.id.desc()).first()


def get_local_status(user_id: str) -> dict:
    with _index_lock:
        session = SessionLocal()
        try:
            job = _latest_job(session, user_id)
            if job and job.status in _ACTIVE_STATES and not _is_indexing(user_id):
                job.status = "interrupted"
                job.finished_at = datetime.utcnow()
                session.commit()

            sources = session.query(SourceFolder).filter_by(user_id=user_id).order_by(SourceFolder.added_at).all()
            roots = [source.path for source in sources]
            selected_files = [
                record
                for record in session.query(FileRecord).filter_by(user_id=user_id).all()
                if any(_is_within(record.path, root) for root in roots)
            ]
            return {
                "sources": [_serialize_source(source) for source in sources],
                "total_files": len(selected_files),
                "indexed_files": sum(record.status == "embedded" for record in selected_files),
                "job": _serialize_job(job),
            }
        finally:
            session.close()


def start_indexing(user_id: str) -> dict:
    with _index_lock:
        session = SessionLocal()
        try:
            latest = _latest_job(session, user_id)
            if _is_indexing(user_id):
                return _serialize_job(latest)
            if latest and latest.status in _ACTIVE_STATES:
                latest.status = "interrupted"
                latest.finished_at = datetime.utcnow()

            roots = [
                source.path
                for source in session.query(SourceFolder).filter_by(user_id=user_id).order_by(SourceFolder.added_at).all()
            ]
            if not roots:
                raise LocalSourceError("Add at least one folder before indexing.")

            job = IndexJob(user_id=user_id, status="scanning", files_processed=0)
            session.add(job)
            session.commit()
            session.refresh(job)

            thread = threading.Thread(
                target=_run_index_job,
                args=(user_id, job.id, roots),
                name="sift-local-indexer",
                daemon=True,
            )
            try:
                thread.start()
            except Exception:
                job.status = "failed"
                job.finished_at = datetime.utcnow()
                job.error_log = "Could not start the indexing worker."
                session.commit()
                logger.exception("Could not start the local indexing worker")
                raise RuntimeError("Sift could not start indexing. Please try again.")
            _index_threads[user_id] = thread

            return _serialize_job(job)
        finally:
            session.close()
