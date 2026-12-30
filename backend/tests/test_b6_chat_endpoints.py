"""Tests for Phase B6 - Chat Endpoints (SSE Streaming)."""
import json
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from httpx import AsyncClient

from app.main import app
from app.schemas import ChatAction, ChatScope, DifficultyLevel
from app.models import Document, Conversation, Message
from app.database import SessionLocal


class TestChatEndpoint:
    """Test POST /api/chat endpoint."""

    @pytest.fixture
    def test_doc(self, db_session):
        """Create a test document."""
        doc = Document(
            id="test-chat-doc",
            title="Test Document",
            filename="test.pdf",
            page_count=5,
            status="ready",
        )
        db_session.add(doc)
        db_session.commit()
        return doc

    @pytest.fixture
    def test_conversation(self, db_session, test_doc):
        """Create a test conversation."""
        conv = Conversation(
            id="test-conv-1",
            document_id=test_doc.id,
            title="Test Conversation",
        )
        db_session.add(conv)
        db_session.commit()
        return conv

    async def _create_test_doc(self, doc_id="test-chat-doc"):
        """Helper to create test document after lifespan is running. Returns the document ID."""
        from app.database import SessionLocal
        session = SessionLocal()
        try:
            doc = Document(
                id=doc_id,
                title="Test Document",
                filename="test.pdf",
                page_count=5,
                status="ready",
            )
            session.add(doc)
            session.commit()
            return doc_id
        finally:
            session.close()

    async def _create_test_conversation(self, doc_id, conv_id="test-conv-1"):
        """Helper to create test conversation after lifespan is running. Returns the conversation ID."""
        from app.database import SessionLocal
        session = SessionLocal()
        try:
            conv = Conversation(
                id=conv_id,
                document_id=doc_id,
                title="Test Conversation",
            )
            session.add(conv)
            session.commit()
            return conv_id
        finally:
            session.close()

    @pytest.mark.asyncio
    async def test_chat_stream_new_conversation(self, async_client, db_session):
        """Test chat streaming creates new conversation."""
        # Mock the tutor service to return simple events
        mock_events = [
            {"type": "sources", "grounded": True, "sources": [{"page": 1, "excerpt": "..."}]},
            {"type": "token", "text": "Hello"},
            {"type": "token", "text": " world"},
            {"type": "done", "message_id": "msg-123"},
        ]
    
        async def mock_process_chat(*args, **kwargs):
            for event in mock_events:
                yield event
    
        with patch("app.routes.chat.tutor_service.process_chat", mock_process_chat):
            async with async_client() as client:
                # Create test document after lifespan is running
                doc_id = await self._create_test_doc("test-chat-doc-new")
                response = await client.post(
                    "/api/chat",
                    json={
                        "document_id": doc_id,
                        "action": "explain",
                        "selected_text": "Test selection",
                        "page": 1,
                        "scope": "selection",
                        "difficulty": "intermediate",
                    },
                )

        assert response.status_code == 200
        assert response.headers["content-type"] == "text/event-stream; charset=utf-8"

        # Parse SSE events
        events = []
        for line in response.text.strip().split("\n"):
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))

        # Check event sequence
        event_types = [e["type"] for e in events]
        assert event_types == ["conversation", "sources", "token", "token", "done"]
        
        # Verify conversation event
        assert events[0]["type"] == "conversation"
        assert "conversation_id" in events[0]
        
        # Verify sources event
        assert events[1]["type"] == "sources"
        assert events[1]["grounded"] is True
        
        # Verify done event
        assert events[-1]["type"] == "done"
        assert "message_id" in events[-1]

    @pytest.mark.asyncio
    async def test_chat_stream_existing_conversation(self, async_client, db_session):
        """Test chat streaming with existing conversation."""
        mock_events = [
            {"type": "sources", "grounded": True, "sources": []},
            {"type": "token", "text": "Response"},
            {"type": "done", "message_id": "msg-456"},
        ]

        async def mock_process_chat(*args, **kwargs):
            for event in mock_events:
                yield event

        with patch("app.routes.chat.tutor_service.process_chat", mock_process_chat):
            async with async_client() as client:
                doc_id = await self._create_test_doc("test-chat-doc-existing")
                conv_id = await self._create_test_conversation(doc_id, "test-conv-existing")
                response = await client.post(
                    "/api/chat",
                    json={
                        "document_id": doc_id,
                        "action": "ask",
                        "selected_text": "Test",
                        "page": 1,
                        "question": "What is this?",
                        "scope": "selection",
                        "difficulty": "beginner",
                        "conversation_id": conv_id,
                    },
                )

        assert response.status_code == 200

        events = []
        for line in response.text.strip().split("\n"):
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))

        # Should use existing conversation
        assert events[0]["conversation_id"] == conv_id

    @pytest.mark.asyncio
    async def test_chat_stream_document_not_found(self, async_client, db_session):
        """Test chat with non-existent document returns 404."""
        async with async_client() as client:
            response = await client.post(
                "/api/chat",
                json={
                    "document_id": "nonexistent",
                    "action": "explain",
                    "selected_text": "Test",
                    "page": 1,
                },
            )

        assert response.status_code == 404
        assert "Document not found" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_chat_stream_document_not_ready(self, async_client, db_session):
        """Test chat with processing document returns 400."""
        async with async_client() as client:
            doc_id = await self._create_test_doc("processing-doc")
            # Update status to processing
            from app.database import SessionLocal
            session = SessionLocal()
            try:
                d = session.query(Document).filter(Document.id == doc_id).first()
                if d:
                    d.status = "processing"
                    session.commit()
            finally:
                session.close()

            response = await client.post(
                "/api/chat",
                json={
                    "document_id": doc_id,
                    "action": "explain",
                    "selected_text": "Test",
                    "page": 1,
                },
            )

        assert response.status_code == 400
        assert "not ready" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_chat_stream_conversation_not_found(self, async_client, db_session):
        """Test chat with non-existent conversation returns 404."""
        async with async_client() as client:
            doc_id = await self._create_test_doc("test-chat-doc-conv-not-found")
            response = await client.post(
                "/api/chat",
                json={
                    "document_id": doc_id,
                    "action": "explain",
                    "selected_text": "Test",
                    "page": 1,
                    "conversation_id": "nonexistent-conv",
                },
            )

        assert response.status_code == 404
        assert "Conversation not found" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_chat_stream_saves_user_message(self, async_client, db_session):
        """Test that user message is saved to conversation."""
        mock_events = [
            {"type": "sources", "grounded": True, "sources": []},
            {"type": "token", "text": "Response"},
            {"type": "done", "message_id": "msg-789"},
        ]

        async def mock_process_chat(*args, **kwargs):
            for event in mock_events:
                yield event

        with patch("app.routes.chat.tutor_service.process_chat", mock_process_chat):
            async with async_client() as client:
                doc_id = await self._create_test_doc("test-chat-doc-saves-msg")
                response = await client.post(
                    "/api/chat",
                    json={
                        "document_id": doc_id,
                        "action": "explain",
                        "selected_text": "Test passage for explanation",
                        "page": 1,
                        "scope": "selection",
                        "difficulty": "intermediate",
                    },
                )

        assert response.status_code == 200

        # Check that conversation was created and user message saved
        session = SessionLocal()
        try:
            conversations = session.query(Conversation).filter(Conversation.document_id == doc_id).all()
            assert len(conversations) == 1
            conv = conversations[0]
            assert conv.title == "Test passage for explanation"

            messages = session.query(Message).filter(Message.conversation_id == conv.id).all()
            assert len(messages) == 1  # User message (assistant saved by tutor)
            user_msg = messages[0]
            assert user_msg.role == "user"
            assert "explain" in user_msg.content
            assert user_msg.action == "explain"
            assert user_msg.difficulty == "intermediate"
            assert user_msg.scope == "selection"
        finally:
            session.close()

    @pytest.mark.asyncio
    async def test_chat_stream_ask_action_saves_question(self, async_client, db_session):
        """Test that ASK action saves the question as user message."""
        mock_events = [
            {"type": "sources", "grounded": True, "sources": []},
            {"type": "token", "text": "Answer"},
            {"type": "done", "message_id": "msg-ask"},
        ]

        async def mock_process_chat(*args, **kwargs):
            for event in mock_events:
                yield event

        with patch("app.routes.chat.tutor_service.process_chat", mock_process_chat):
            async with async_client() as client:
                doc_id = await self._create_test_doc("test-chat-doc-ask-msg")
                response = await client.post(
                    "/api/chat",
                    json={
                        "document_id": doc_id,
                        "action": "ask",
                        "selected_text": "Selected text",
                        "page": 2,
                        "question": "What does this mean?",
                        "scope": "selection",
                        "difficulty": "beginner",
                    },
                )

        assert response.status_code == 200

        session = SessionLocal()
        try:
            messages = session.query(Message).all()
            user_msg = messages[0]
            assert user_msg.role == "user"
            assert user_msg.content == "What does this mean?"
            assert user_msg.action == "ask"
            assert user_msg.difficulty == "beginner"
        finally:
            session.close()


class TestConversationsEndpoints:
    """Test conversation management endpoints."""

    async def _create_test_doc_with_convs(self):
        """Helper to create test document with conversations after lifespan is running. Returns the document ID."""
        from app.database import SessionLocal
        session = SessionLocal()
        try:
            doc_id = "test-doc-convs"
            doc = Document(
                id=doc_id,
                title="Doc with Convs",
                filename="convs.pdf",
                page_count=3,
                status="ready",
            )
            session.add(doc)

            for i in range(3):
                conv = Conversation(
                    id=f"conv-{i}",
                    document_id=doc_id,
                    title=f"Conversation {i}",
                )
                session.add(conv)

                # Add some messages
                for j in range(2):
                    msg = Message(
                        id=f"msg-{i}-{j}",
                        conversation_id=f"conv-{i}",
                        role="user" if j == 0 else "assistant",
                        content=f"Message {j} in conv {i}",
                    )
                    session.add(msg)

            session.commit()
            return doc_id
        finally:
            session.close()

    @pytest.mark.asyncio
    async def test_list_conversations(self, async_client, db_session):
        """Test GET /api/conversations?document_id=..."""
        async with async_client() as client:
            doc_id = await self._create_test_doc_with_convs()
            response = await client.get(
                "/api/conversations",
                params={"document_id": doc_id},
            )

        assert response.status_code == 200
        conversations = response.json()
        assert len(conversations) == 3
        # Should be ordered by updated_at desc
        for i, conv in enumerate(conversations):
            assert "id" in conv
            assert "title" in conv
            assert "document_id" in conv
            assert conv["document_id"] == doc_id

    @pytest.mark.asyncio
    async def test_list_conversations_document_not_found(self, async_client, db_session):
        """Test listing conversations for non-existent document."""
        async with async_client() as client:
            response = await client.get(
                "/api/conversations",
                params={"document_id": "nonexistent"},
            )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_conversation_messages(self, async_client, db_session):
        """Test GET /api/conversations/{id}/messages"""
        async with async_client() as client:
            await self._create_test_doc_with_convs()
            response = await client.get("/api/conversations/conv-0/messages")

        assert response.status_code == 200
        messages = response.json()
        assert len(messages) == 2
        for msg in messages:
            assert "id" in msg
            assert "role" in msg
            assert "content" in msg
            assert "conversation_id" in msg
            assert msg["conversation_id"] == "conv-0"

        # Should be ordered by created_at
        assert messages[0]["content"] == "Message 0 in conv 0"
        assert messages[1]["content"] == "Message 1 in conv 0"

    @pytest.mark.asyncio
    async def test_get_conversation_messages_not_found(self, async_client, db_session):
        """Test getting messages for non-existent conversation."""
        async with async_client() as client:
            response = await client.get("/api/conversations/nonexistent/messages")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_conversation(self, async_client, db_session):
        """Test DELETE /api/conversations/{id}"""
        async with async_client() as client:
            await self._create_test_doc_with_convs()
            response = await client.delete("/api/conversations/conv-1")

        assert response.status_code == 200
        assert response.json()["success"] is True

        # Verify deleted
        session = SessionLocal()
        try:
            conv = session.query(Conversation).filter(Conversation.id == "conv-1").first()
            assert conv is None
            # Messages should be cascade deleted
            msgs = session.query(Message).filter(Message.conversation_id == "conv-1").all()
            assert len(msgs) == 0
        finally:
            session.close()

    @pytest.mark.asyncio
    async def test_delete_conversation_not_found(self, async_client, db_session):
        """Test deleting non-existent conversation."""
        async with async_client() as client:
            response = await client.delete("/api/conversations/nonexistent")

        assert response.status_code == 404


class TestSSEFormat:
    """Test SSE response format compliance."""

    async def _create_test_doc(self, doc_id):
        """Helper to create test document after lifespan is running. Returns the document ID."""
        from app.database import SessionLocal
        session = SessionLocal()
        try:
            doc = Document(
                id=doc_id,
                title="Test Document",
                filename="test.pdf",
                page_count=5,
                status="ready",
            )
            session.add(doc)
            session.commit()
            return doc_id
        finally:
            session.close()

    @pytest.mark.asyncio
    async def test_sse_content_type(self, async_client, db_session):
        """Test response has correct content-type."""
        test_doc_id = await self._create_test_doc("test-sse-doc-1")
        mock_events = [
            {"type": "sources", "grounded": True, "sources": []},
            {"type": "token", "text": "Hi"},
            {"type": "done", "message_id": "msg-1"},
        ]

        async def mock_process_chat(*args, **kwargs):
            for event in mock_events:
                yield event

        with patch("app.routes.chat.tutor_service.process_chat", mock_process_chat):
            async with async_client() as client:
                response = await client.post(
                    "/api/chat",
                    json={
                        "document_id": test_doc_id,
                        "action": "explain",
                        "selected_text": "Test",
                        "page": 1,
                    },
                )

        assert response.headers["content-type"] == "text/event-stream; charset=utf-8"
        assert response.headers["cache-control"] == "no-cache"
        assert response.headers["connection"] == "keep-alive"
        assert response.headers["x-accel-buffering"] == "no"

    @pytest.mark.asyncio
    async def test_sse_event_format(self, async_client, db_session):
        """Test each SSE event has correct format."""
        test_doc_id = await self._create_test_doc("test-sse-doc-2")
        mock_events = [
            {"type": "sources", "grounded": True, "sources": [{"page": 1, "excerpt": "..."}]},
            {"type": "token", "text": "Hello"},
            {"type": "done", "message_id": "msg-123"},
        ]

        async def mock_process_chat(*args, **kwargs):
            for event in mock_events:
                yield event

        with patch("app.routes.chat.tutor_service.process_chat", mock_process_chat):
            async with async_client() as client:
                response = await client.post(
                    "/api/chat",
                    json={
                        "document_id": test_doc_id,
                        "action": "explain",
                        "selected_text": "Test",
                        "page": 1,
                    },
                )

        # Parse SSE stream
        lines = response.text.strip().split("\n")
        data_lines = [line for line in lines if line.startswith("data: ")]
        
        assert len(data_lines) == 4  # conversation + 3 events
        
        # Check conversation event
        conv_event = json.loads(data_lines[0][6:])
        assert conv_event["type"] == "conversation"
        assert "conversation_id" in conv_event

        # Check sources event
        sources_event = json.loads(data_lines[1][6:])
        assert sources_event["type"] == "sources"
        assert sources_event["grounded"] is True
        assert isinstance(sources_event["sources"], list)

        # Check token event
        token_event = json.loads(data_lines[2][6:])
        assert token_event["type"] == "token"
        assert token_event["text"] == "Hello"

        # Check done event
        done_event = json.loads(data_lines[3][6:])
        assert done_event["type"] == "done"
        assert "message_id" in done_event


class TestChatRequestValidation:
    """Test chat request validation."""

    @pytest.mark.asyncio
    async def test_chat_requires_document_id(self, async_client):
        """Test that document_id is required."""
        async with async_client() as client:
            response = await client.post(
                "/api/chat",
                json={
                    "action": "explain",
                    "selected_text": "Test",
                    "page": 1,
                },
            )

        assert response.status_code == 422  # Validation error

    @pytest.mark.asyncio
    async def test_chat_requires_action(self, async_client):
        """Test that action is required."""
        async with async_client() as client:
            response = await client.post(
                "/api/chat",
                json={
                    "document_id": "test",
                    "selected_text": "Test",
                    "page": 1,
                },
            )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_chat_action_enum_validation(self, async_client):
        """Test that action must be valid enum."""
        async with async_client() as client:
            response = await client.post(
                "/api/chat",
                json={
                    "document_id": "test",
                    "action": "invalid_action",
                    "selected_text": "Test",
                    "page": 1,
                },
            )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_chat_difficulty_enum_validation(self, async_client):
        """Test that difficulty must be valid enum."""
        async with async_client() as client:
            response = await client.post(
                "/api/chat",
                json={
                    "document_id": "test",
                    "action": "explain",
                    "selected_text": "Test",
                    "page": 1,
                    "difficulty": "expert",  # Not valid
                },
            )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_chat_scope_enum_validation(self, async_client):
        """Test that scope must be valid enum."""
        async with async_client() as client:
            response = await client.post(
                "/api/chat",
                json={
                    "document_id": "test",
                    "action": "explain",
                    "selected_text": "Test",
                    "page": 1,
                    "scope": "paragraph",  # Not valid
                },
            )

        assert response.status_code == 422


if __name__ == "__main__":
    pytest.main([__file__, "-v"])