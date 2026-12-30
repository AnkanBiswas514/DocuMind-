"""Tutor service orchestrating selection matching, retrieval, and LLM."""
import json
from typing import List, Dict, Any, Optional, AsyncGenerator
from uuid import uuid4
from datetime import datetime
from sqlalchemy.orm import Session

from app.models import Document, Message, Conversation
from app.services.retriever import retriever
from app.services.prompts import (
    SYSTEM_PROMPT,
    get_explain_prompt,
    get_elaborate_prompt,
    get_ask_prompt,
    build_messages,
)
from app.services.llm.openai_compatible import get_llm_provider
from app.schemas import ChatAction, DifficultyLevel, ChatScope


class TutorService:
    """Orchestrate the tutoring pipeline."""

    MAX_HISTORY_MESSAGES = 8

    async def process_chat(
        self,
        document_id: str,
        action: ChatAction,
        selected_text: Optional[str],
        page: Optional[int],
        question: Optional[str],
        scope: ChatScope,
        difficulty: DifficultyLevel,
        conversation_id: str,
        db: Session,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """Process a chat request and stream response."""
        # Get document
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            yield {"type": "error", "message": "Document not found"}
            return

        # Build retrieval context
        retrieval_result = retriever.retrieve(
            document_id=document_id,
            selected_text=selected_text,
            page=page,
            question=question,
            scope=scope.value,
            difficulty=difficulty.value,
            conversation_id=conversation_id,
            db=db,
        )

        # Send sources event first
        sources = retriever.format_sources_for_ui(retrieval_result)
        yield {
            "type": "sources",
            "grounded": retrieval_result.grounded,
            "sources": sources,
        }

        # Build conversation history
        conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
        history = []
        if conversation:
            messages = db.query(Message).filter(
                Message.conversation_id == conversation_id
            ).order_by(Message.created_at).all()

            for msg in messages[-(self.MAX_HISTORY_MESSAGES * 2):]:  # Last N exchanges
                history.append({"role": msg.role, "content": msg.content})

        # Select action prompt
        if action == ChatAction.EXPLAIN:
            action_prompt = get_explain_prompt(difficulty)
        elif action == ChatAction.ELABORATE:
            action_prompt = get_elaborate_prompt(difficulty)
        else:  # ASK
            action_prompt = get_ask_prompt(difficulty)

        # Format context for LLM
        context = retriever.format_context_for_llm(retrieval_result)

        # Build messages
        messages = build_messages(
            system_prompt=SYSTEM_PROMPT,
            action_prompt=action_prompt,
            context=context,
            conversation_history=history,
            current_selection=selected_text,
            current_question=question,
        )

        # Stream from LLM
        llm = get_llm_provider()
        full_response = ""

        try:
            async for token in llm.stream(messages):
                full_response += token
                yield {"type": "token", "text": token}

            # Save assistant message
            assistant_message = Message(
                id=str(uuid4()),
                conversation_id=conversation_id,
                role="assistant",
                content=full_response,
                sources=sources,
                grounded=retrieval_result.grounded,
                action=action.value,
                difficulty=difficulty.value,
                scope=scope.value,
            )
            db.add(assistant_message)

            # Update conversation timestamp
            if conversation:
                conversation.updated_at = datetime.utcnow()

            db.commit()

            yield {"type": "done", "message_id": assistant_message.id}

        except Exception as e:
            db.rollback()
            yield {"type": "error", "message": str(e)}


tutor_service = TutorService()