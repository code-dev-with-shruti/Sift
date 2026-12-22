# Table definitions (FileRecord, IndexJob, FileChunk) + engine + SessionLocal + init_db()

from sqlalchemy import create_engine, Column, Integer, String, Float, Text, DateTime, ForeignKey
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from pgvector.sqlalchemy import Vector
from app.core.config import DATABASE_URL
import datetime
from sqlalchemy.dialects.postgresql import TSVECTOR

Base = declarative_base()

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
    id = Column(Integer, primary_key=True)
    file_id = Column(Integer, ForeignKey("files.id"))
    chunk_index = Column(Integer)
    content = Column(Text) # raw text of the chunk
    search_vector = Column(TSVECTOR) # for full-text search (PostgreSQL)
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

def init_db():
    Base.metadata.create_all(engine)