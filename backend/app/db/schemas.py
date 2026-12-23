# Table definitions (FileRecord, IndexJob, FileChunk) + engine + SessionLocal + init_db()

from sqlalchemy import create_engine, Column, Integer, String, Float, Text, DateTime, ForeignKey, Computed, Index, text
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from pgvector.sqlalchemy import Vector
from app.core.config import DATABASE_URL
import datetime
from sqlalchemy.dialects.postgresql import TSVECTOR

Base = declarative_base()

SEARCH_VECTOR_SQL = "to_tsvector('english', content)"

class FileRecord(Base):
    __tablename__ = "files"
    id = Column(Integer, primary_key=True)
    path = Column(String, unique=True, nullable=False)
    filename = Column(String)
    extension = Column(String)
    size_bytes = Column(Integer)
    mtime = Column(Float)
    status = Column(String, default="pending")
    indexed_at = Column(DateTime, nullable=True)
    summary = Column(Text, nullable=True)
    summary_generated = Column(DateTime, nullable=True)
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
    started_at = Column(DateTime, default=datetime.datetime.utcnow)
    finished_at = Column(DateTime, nullable=True)
    status = Column(String, default="running")
    files_processed = Column(Integer, default=0)
    error_log = Column(Text, nullable=True)

class SourceFolder(Base):
    __tablename__ = "source_folders"
    id = Column(Integer, primary_key=True)
    path = Column(String, unique=True, nullable=False)
    added_at = Column(DateTime, default=datetime.datetime.utcnow)

class ChatSession(Base):
    __tablename__ = "chat_sessions"
    id = Column(Integer, primary_key=True)
    session_id = Column(String, unique=True, index=True)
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

def _upgrade_search_vector(connection):
    """Databases made by older versions have a plain search_vector column that nothing filled.

    create_all() never changes existing tables, so replace that column here. PostgreSQL
    computes the new one for every stored chunk, so nothing needs to be indexed again.
    """
    is_generated = connection.execute(text("""
        SELECT attgenerated = 's' FROM pg_attribute
        WHERE attrelid = 'file_chunks'::regclass
          AND attname = 'search_vector' AND NOT attisdropped
    """)).scalar()
    if is_generated:
        return
    connection.execute(text(f"""
        ALTER TABLE file_chunks
            DROP COLUMN IF EXISTS search_vector,
            ADD COLUMN search_vector tsvector GENERATED ALWAYS AS ({SEARCH_VECTOR_SQL}) STORED
    """))
    connection.execute(text(
        "CREATE INDEX IF NOT EXISTS ix_file_chunks_search_vector"
        " ON file_chunks USING gin (search_vector)"
    ))


def init_db():
    with engine.begin() as connection:
        Base.metadata.create_all(connection)
        _upgrade_search_vector(connection)
