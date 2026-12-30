"""Pydantic schemas for request/response validation."""
from datetime import datetime
from enum import Enum
from typing import Optional, List, Literal, Any
from uuid import UUID
from pydantic import BaseModel, Field, ConfigDict


class DocumentStatus(str, Enum):
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class HighlightColor(str, Enum):
    YELLOW = "yellow"
    BLUE = "blue"
    GREEN = "green"
    RED = "red"


class DifficultyLevel(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class ChatScope(str, Enum):
    SELECTION = "selection"
    CHAPTER = "chapter"
    DOCUMENT = "document"


class ChatAction(str, Enum):
    EXPLAIN = "explain"
    ELABORATE = "elaborate"
    ASK = "ask"


# Document schemas
class DocumentBase(BaseModel):
    title: str
    filename: str
    page_count: int
    has_text_layer_ratio: float


class DocumentCreate(DocumentBase):
    pass


class DocumentResponse(DocumentBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    status: DocumentStatus
    created_at: datetime
    last_opened_at: Optional[datetime] = None
    last_read_page: Optional[int] = None


class DocumentListResponse(BaseModel):
    documents: List[DocumentResponse]


class DocumentUploadResult(BaseModel):
    id: Optional[str] = None
    filename: str
    success: bool
    error: Optional[str] = None
    page_count: Optional[int] = None


class DocumentUploadResponse(BaseModel):
    results: List[DocumentUploadResult]


# Page schemas
class PageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    page_number: int
    text: str
    has_text_layer: bool
    char_count: int


# Chat schemas
class ChatRequest(BaseModel):
    document_id: str
    action: ChatAction
    selected_text: Optional[str] = None
    page: Optional[int] = None
    question: Optional[str] = None
    scope: ChatScope = ChatScope.SELECTION
    difficulty: DifficultyLevel = DifficultyLevel.INTERMEDIATE
    conversation_id: Optional[str] = None


class ChatSource(BaseModel):
    page: int
    excerpt: str


class ChatSSEEvent(BaseModel):
    type: Literal["conversation", "sources", "token", "done", "error"]
    conversation_id: Optional[str] = None
    grounded: Optional[bool] = None
    sources: Optional[List[ChatSource]] = None
    text: Optional[str] = None
    message_id: Optional[str] = None
    message: Optional[str] = None


class ConversationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    title: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class MessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    conversation_id: str
    role: str
    content: str
    sources: Optional[List[ChatSource]] = None
    grounded: Optional[bool] = None
    action: Optional[str] = None
    difficulty: Optional[str] = None
    scope: Optional[str] = None
    created_at: datetime


# Highlight schemas
class HighlightCreate(BaseModel):
    page: int
    text: str
    color: HighlightColor
    note: Optional[str] = None
    anchor: Optional[dict] = None


class HighlightUpdate(BaseModel):
    color: Optional[HighlightColor] = None
    note: Optional[str] = None


class HighlightResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    page: int
    text: str
    color: HighlightColor
    note: Optional[str] = None
    anchor: Optional[dict] = None
    created_at: datetime
    updated_at: datetime


# Progress schemas
class ProgressUpdate(BaseModel):
    page: int = Field(ge=1)


class ProgressResponse(BaseModel):
    last_read_page: Optional[int] = None
    last_opened_at: Optional[datetime] = None


# Search schemas
class SearchHit(BaseModel):
    page: int
    snippet: str


class SearchResponse(BaseModel):
    hits: List[SearchHit]


# Health check
class HealthComponent(BaseModel):
    name: str
    status: Literal["ok", "error", "not_configured"]
    detail: Optional[str] = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    components: List[HealthComponent]