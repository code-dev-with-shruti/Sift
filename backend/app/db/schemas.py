# Table definitions (FileRecord, IndexJob, FileChunk) + engine + SessionLocal + init_db()

from pathlib import Path
from sqlalchemy import (
    create_engine, Boolean, Column, Integer, String, Float, Text, DateTime, ForeignKey, Computed, Index, UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from pgvector.sqlalchemy import Vector
from app.core.config import DATABASE_URL
import datetime
from sqlalchemy.dialects.postgresql import TSVECTOR

Base = declarative_base()

SEARCH_VECTOR_SQL = "to_tsvector('english', content)"

# user_id is the Supabase user ID. It is NULL only on rows created before accounts existed:
# no user can see those until `python -m app.claim_data` assigns them.

class FileRecord(Base):
    __tablename__ = "files"
    __table_args__ = (UniqueConstraint("user_id", "path", name="uq_files_user_id_path"),)
    id = Column(Integer, primary_key=True)
    user_id = Column(String, nullable=True)
    path = Column(String, nullable=False)
    filename = Column(String)
    extension = Column(String)
    size_bytes = Column(Integer)
    mtime = Column(Float)
    status = Column(String, default="pending")
    indexed_at = Column(DateTime, nullable=True)
    summary = Column(Text, nullable=True)
    summary_generated = Column(DateTime, nullable=True)
    kept_private = Column(Boolean, nullable=True)  # never sent to the AI model; NULL until it is checked
    chunks = relationship("FileChunk", back_populates="file", cascade="all, delete-orphan")

class FileChunk(Base):
    __tablename__ = "file_chunks"
    __table_args__ = (
        Index("ix_file_chunks_search_vector", "search_vector", postgresql_using="gin"),
    )
    id = Column(Integer, primary_key=True)
    file_id = Column(Integer, ForeignKey("files.id"))
    chunk_index = Column(Integer)
    content = Column(Text) # raw text of the chunk
    # for full-text search; PostgreSQL fills it in whenever content is written
    search_vector = Column(TSVECTOR, Computed(SEARCH_VECTOR_SQL, persisted=True))
    embedding = Column(Vector(384))  # dimension set properly in Phase 3

    file = relationship("FileRecord", back_populates="chunks")

class IndexJob(Base):
    __tablename__ = "index_jobs"
    id = Column(Integer, primary_key=True)
    user_id = Column(String, nullable=True, index=True)
    started_at = Column(DateTime, default=datetime.datetime.utcnow)
    finished_at = Column(DateTime, nullable=True)
    status = Column(String, default="running")
    files_processed = Column(Integer, default=0)
    error_log = Column(Text, nullable=True)

class SourceFolder(Base):
    __tablename__ = "source_folders"
    __table_args__ = (UniqueConstraint("user_id", "path", name="uq_source_folders_user_id_path"),)
    id = Column(Integer, primary_key=True)
    user_id = Column(String, nullable=True)
    path = Column(String, nullable=False)
    added_at = Column(DateTime, default=datetime.datetime.utcnow)

class ChatSession(Base):
    __tablename__ = "chat_sessions"
    __table_args__ = (UniqueConstraint("user_id", "session_id", name="uq_chat_sessions_user_id_session_id"),)
    id = Column(Integer, primary_key=True)
    user_id = Column(String, nullable=True)
    session_id = Column(String)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    last_interaction_at = Column(DateTime, default=datetime.datetime.utcnow)

    messages = relationship("ConversationMessage", back_populates="session", cascade="all, delete-orphan")


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"
    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id"))
    role = Column(String)   # "user" or "assistant"
    content = Column(Text)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    session = relationship("ChatSession", back_populates="messages")
    results_json = Column(Text, nullable=True)


engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)

def init_db():
    """Bring the database up to the newest migration. Does nothing when it is already there."""
    from alembic import command
    from alembic.config import Config

    config = Config()
    config.set_main_option("script_location", (Path(__file__).resolve().parents[2] / "migrations").as_posix())
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
