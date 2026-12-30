"""SQLAlchemy database models."""
import enum
from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    Column,
    String,
    Integer,
    DateTime,
    Float,
    Text,
    ForeignKey,
    Enum as SQLEnum,
    Index,
    UniqueConstraint,
)
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import relationship, declarative_mixin

from app.database import Base


class DocumentStatus(str, enum.Enum):
    """Document processing status."""
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class HighlightColor(str, enum.Enum):
    """Highlight color categories."""
    YELLOW = "yellow"   # important
    BLUE = "blue"       # doubt
    GREEN = "green"     # understood
    RED = "red"         # revise


class Document(Base):
    """Document metadata."""
    __tablename__ = "documents"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    title = Column(String(500), nullable=False)
    filename = Column(String(500), nullable=False)
    page_count = Column(Integer, nullable=False, default=0)
    status = Column(SQLEnum(DocumentStatus), nullable=False, default=DocumentStatus.PROCESSING)
    has_text_layer_ratio = Column(Float, nullable=False, default=0.0)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    last_opened_at = Column(DateTime, nullable=True)
    last_read_page = Column(Integer, nullable=True)

    # Relationships
    pages = relationship("Page", back_populates="document", cascade="all, delete-orphan", order_by="Page.page_number")
    chunks = relationship("Chunk", back_populates="document", cascade="all, delete-orphan", order_by="Chunk.chunk_index")
    highlights = relationship("Highlight", back_populates="document", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="document", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_documents_created_at", "created_at"),
        Index("ix_documents_status", "status"),
    )


class Page(Base):
    """Page text and metadata."""
    __tablename__ = "pages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    page_number = Column(Integer, nullable=False)
    text = Column(Text, nullable=False, default="")
    has_text_layer = Column(Integer, nullable=False, default=0)  # SQLite boolean
    char_count = Column(Integer, nullable=False, default=0)

    document = relationship("Document", back_populates="pages")

    __table_args__ = (
        UniqueConstraint("document_id", "page_number", name="uq_document_page"),
        Index("ix_pages_document_id", "document_id"),
    )


class Chunk(Base):
    """Text chunk with provenance for vector storage."""
    __tablename__ = "chunks"

    id = Column(String(100), primary_key=True)  # {document_id}:{chunk_index}
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    chunk_index = Column(Integer, nullable=False)
    page_start = Column(Integer, nullable=False)
    page_end = Column(Integer, nullable=False)
    section_heading = Column(String(500), nullable=True)
    text = Column(Text, nullable=False)
    token_count = Column(Integer, nullable=False, default=0)
    prev_chunk_id = Column(String(100), ForeignKey("chunks.id"), nullable=True)
    next_chunk_id = Column(String(100), ForeignKey("chunks.id"), nullable=True)

    document = relationship("Document", back_populates="chunks")
    prev_chunk = relationship("Chunk", remote_side=[id], foreign_keys=[prev_chunk_id], backref="next_chunk_rel")
    next_chunk = relationship("Chunk", remote_side=[id], foreign_keys=[next_chunk_id], backref="prev_chunk_rel")

    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_document_chunk"),
        Index("ix_chunks_document_id", "document_id"),
    )


class Highlight(Base):
    """User highlights and notes."""
    __tablename__ = "highlights"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    page = Column(Integer, nullable=False)
    text = Column(Text, nullable=False)  # Normalized text for matching
    color = Column(SQLEnum(HighlightColor), nullable=False)
    note = Column(Text, nullable=True)
    anchor = Column(JSON, nullable=True)  # Approximate rects for re-rendering
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    document = relationship("Document", back_populates="highlights")

    __table_args__ = (
        Index("ix_highlights_document_id", "document_id"),
        Index("ix_highlights_page", "page"),
    )


class Conversation(Base):
    """Chat conversation per document."""
    __tablename__ = "conversations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    title = Column(String(500), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    document = relationship("Document", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan", order_by="Message.created_at")

    __table_args__ = (
        Index("ix_conversations_document_id", "document_id"),
    )


class Message(Base):
    """Chat message with sources."""
    __tablename__ = "messages"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    conversation_id = Column(String(36), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    role = Column(String(20), nullable=False)  # "user" or "assistant"
    content = Column(Text, nullable=False)
    sources = Column(JSON, nullable=True)  # List of source dicts with page, excerpt
    grounded = Column(Integer, nullable=True)  # SQLite boolean
    action = Column(String(50), nullable=True)  # explain, elaborate, ask
    difficulty = Column(String(20), nullable=True)
    scope = Column(String(20), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    conversation = relationship("Conversation", back_populates="messages")

    __table_args__ = (
        Index("ix_messages_conversation_id", "conversation_id"),
    )