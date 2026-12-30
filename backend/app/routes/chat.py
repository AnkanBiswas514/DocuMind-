"""Chat routes for AI tutor with SSE streaming."""
import json
from uuid import uuid4
from datetime import datetime
from typing import List, Optional, AsyncGenerator

from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.database import get_db, SessionLocal, engine
from app.models import Document, Conversation, Message
from app.schemas import (
    ChatRequest,
    ChatScope,
    ChatAction,
    DifficultyLevel,
    ConversationResponse,
    MessageResponse,
)
from app.services.tutor import tutor_service
from app.services.selection_matcher import selection_matcher
from app.services.retriever import retriever

router = APIRouter()


def get_db_session() -> Session:
    """Create a new database session for manual management."""
    return SessionLocal()


@router.post("/chat")
async def chat_stream(request: ChatRequest, http_request: Request):
    """Stream chat response with SSE."""
    # Create database session manually for streaming support
    db = get_db_session()
    try:
        # Validate document exists
        doc = db.query(Document).filter(Document.id == request.document_id).first()
        if not doc:
            raise HTTPException(status_code=404, detail="Document not found")

        if doc.status != "ready":
            raise HTTPException(status_code=400, detail="Document is not ready yet")

        # Get or create conversation
        conversation = None
        if request.conversation_id:
            conversation = db.query(Conversation).filter(
                Conversation.id == request.conversation_id,
                Conversation.document_id == request.document_id
            ).first()
            if not conversation:
                raise HTTPException(status_code=404, detail="Conversation not found")
        else:
            # Create new conversation
            conversation = Conversation(
                id=str(uuid4()),
                document_id=request.document_id,
                title=None,  # Will be set after first message
            )
            db.add(conversation)
            db.commit()

        # Save user message
        user_message_content = ""
        if request.action == ChatAction.ASK and request.question:
            user_message_content = request.question
        elif request.selected_text:
            user_message_content = f"[{request.action.value}] {request.selected_text[:200]}"
        else:
            user_message_content = f"[{request.action.value}]"

        user_message = Message(
            id=str(uuid4()),
            conversation_id=conversation.id,
            role="user",
            content=user_message_content,
            action=request.action.value,
            difficulty=request.difficulty.value,
            scope=request.scope.value,
        )
        db.add(user_message)

        # Update conversation title if not set
        if not conversation.title:
            conversation.title = request.selected_text[:100] if request.selected_text else (request.question[:100] if request.question else "New conversation")

        db.commit()

        async def event_generator() -> AsyncGenerator[str, None]:
            """Generate SSE events."""
            try:
                # Send conversation ID event
                yield f"data: {json.dumps({'type': 'conversation', 'conversation_id': conversation.id})}\n\n"

                # Process the request through tutor service
                async for event in tutor_service.process_chat(
                    document_id=request.document_id,
                    action=request.action,
                    selected_text=request.selected_text,
                    page=request.page,
                    question=request.question,
                    scope=request.scope,
                    difficulty=request.difficulty,
                    conversation_id=conversation.id,
                    db=db,
                ):
                    # Check if client disconnected
                    if await http_request.is_disconnected():
                        break
                    yield f"data: {json.dumps(event)}\n\n"

            except Exception as e:
                error_event = {"type": "error", "message": str(e)}
                yield f"data: {json.dumps(error_event)}\n\n"
            finally:
                db.close()

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )
    except Exception:
        db.close()
        raise


@router.get("/conversations", response_model=List[ConversationResponse])
async def list_conversations(document_id: str, db: Session = Depends(get_db)):
    """List conversations for a document."""
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    conversations = db.query(Conversation).filter(
        Conversation.document_id == document_id
    ).order_by(Conversation.updated_at.desc()).all()

    return conversations


@router.get("/conversations/{conversation_id}/messages", response_model=List[MessageResponse])
async def get_conversation_messages(conversation_id: str, db: Session = Depends(get_db)):
    """Get messages for a conversation."""
    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    messages = db.query(Message).filter(
        Message.conversation_id == conversation_id
    ).order_by(Message.created_at).all()

    return messages


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str, db: Session = Depends(get_db)):
    """Delete a conversation."""
    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    db.delete(conversation)
    db.commit()

    return {"success": True}