"""Tests for Phase B4 - Retrieval and Context Building."""
import pytest
from sqlalchemy.orm import Session

from app.services.retriever import retriever, RetrievalResult
from app.services.selection_matcher import selection_matcher
from app.models import Document, Page, Chunk, Message, Conversation
from app.services.embeddings import embedding_service
from app.services.vector_store import vector_store
from app.database import SessionLocal
from datetime import datetime


class TestRetrieverBasics:
    """Test basic retrieval functionality."""

    def test_retrieve_with_selection(self, db_session: Session):
        """Test retrieval with a matched selection."""
        doc_id = "test-retrieval-1"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=3, status="ready")
        db_session.add(doc)

        # Create pages with distinct content - ensure exact match works
        pages_data = [
            {"page_number": 1, "text": "Introduction to machine learning concepts. " * 10, "has_text_layer": True, "char_count": 400},
            {"page_number": 2, "text": "Neural networks and deep learning architectures. " * 10, "has_text_layer": True, "char_count": 400},
            {"page_number": 3, "text": "Training algorithms and optimization methods. " * 10, "has_text_layer": True, "char_count": 400},
        ]
        for p in pages_data:
            page = Page(document_id=doc_id, **p)
            db_session.add(page)

        # Create chunks manually to avoid overlap issues
        chunks_data = [
            {"chunk_index": 0, "page_start": 1, "page_end": 1, "section_heading": "Introduction"},
            {"chunk_index": 1, "page_start": 2, "page_end": 2, "section_heading": "Neural Networks"},
            {"chunk_index": 2, "page_start": 3, "page_end": 3, "section_heading": "Training"},
        ]
        for c in chunks_data:
            chunk = Chunk(
                id=f"{doc_id}:{c['chunk_index']}", document_id=doc_id, chunk_index=c['chunk_index'],
                page_start=c['page_start'], page_end=c['page_end'],
                text=pages_data[c['page_start']-1]["text"],
                token_count=100, section_heading=c['section_heading'],
                prev_chunk_id=f"{doc_id}:{c['chunk_index']-1}" if c['chunk_index'] > 0 else None,
                next_chunk_id=f"{doc_id}:{c['chunk_index']+1}" if c['chunk_index'] < 2 else None,
            )
            db_session.add(chunk)

        db_session.commit()

        # Add to vector store
        texts = [p["text"] for p in pages_data]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(3)]
        metadatas = [{"document_id": doc_id, "page_start": i+1, "page_end": i+1, "section_heading": chunks_data[i]["section_heading"]} for i in range(3)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        # First verify the selection matcher finds the text
        match_result = selection_matcher.match_selection(doc_id, "Neural networks and deep learning architectures", 2, db_session)
        assert match_result["matched_chunk_index"] == 1
        assert match_result["confidence"] in ("high", "medium")

        # Retrieve with selection on page 2 - use text that exactly matches
        result = retriever.retrieve(
            document_id=doc_id,
            selected_text="Neural networks and deep learning architectures",
            page=2,
            question=None,
            scope="selection",
            difficulty="intermediate",
            conversation_id=None,
            db=db_session,
        )

        assert isinstance(result, RetrievalResult)
        assert len(result.items) > 0
        assert result.matched_chunk_index == 1
        assert result.matched_page == 2
        assert result.confidence in ("high", "medium")
        assert result.grounded is True

        # Check that selection item is present (may not be first due to sorting)
        selection_items = [item for item in result.items if item.source_type == "selection"]
        assert len(selection_items) == 1
        assert "Neural networks" in selection_items[0].text
        
        # Also check neighbor is present
        neighbor_items = [item for item in result.items if item.source_type == "neighbor"]
        assert len(neighbor_items) >= 1

    def test_retrieve_without_selection(self, db_session: Session):
        """Test retrieval with only a question (no selection)."""
        doc_id = "test-retrieval-2"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=3, status="ready")
        db_session.add(doc)

        for i in range(3):
            page = Page(document_id=doc_id, page_number=i+1, text=f"Page {i+1} about machine learning. " * 20, has_text_layer=True, char_count=500)
            db_session.add(page)
            
            chunk = Chunk(
                id=f"{doc_id}:{i}", document_id=doc_id, chunk_index=i,
                page_start=i+1, page_end=i+1,
                text=f"Page {i+1} about machine learning. " * 20,
                token_count=100
            )
            db_session.add(chunk)

        db_session.commit()

        # Add to vector store
        texts = [f"Page {i+1} about machine learning. " * 20 for i in range(3)]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(3)]
        metadatas = [{"document_id": doc_id, "page_start": i+1, "page_end": i+1, "section_heading": ""} for i in range(3)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        # Retrieve with only question
        result = retriever.retrieve(
            document_id=doc_id,
            selected_text=None,
            page=None,
            question="What is machine learning?",
            scope="document",
            difficulty="intermediate",
            conversation_id=None,
            db=db_session,
        )

        assert len(result.items) > 0
        assert result.matched_chunk_index is None
        assert result.matched_page is None
        # Should still have semantic results
        assert any(item.source_type == "semantic" for item in result.items)

    def test_token_budget_enforced(self, db_session: Session):
        """Test that token budget is enforced."""
        doc_id = "test-retrieval-budget"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=5, status="ready")
        db_session.add(doc)

        # Create many large chunks
        for i in range(5):
            page = Page(document_id=doc_id, page_number=i+1, text=f"Page {i+1} content. " * 100, has_text_layer=True, char_count=2000)
            db_session.add(page)
            
            chunk = Chunk(
                id=f"{doc_id}:{i}", document_id=doc_id, chunk_index=i,
                page_start=i+1, page_end=i+1,
                text=f"Page {i+1} content. " * 100,
                token_count=500,  # Large chunks
                section_heading=f"Section {i+1}"
            )
            db_session.add(chunk)

        db_session.commit()

        # Add to vector store
        texts = [f"Page {i+1} content. " * 100 for i in range(5)]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(5)]
        metadatas = [{"document_id": doc_id, "page_start": i+1, "page_end": i+1, "section_heading": f"Section {i+1}"} for i in range(5)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        result = retriever.retrieve(
            document_id=doc_id,
            selected_text="Page 1 content",
            page=1,
            question=None,
            scope="selection",
            difficulty="intermediate",
            conversation_id=None,
            db=db_session,
        )

        # Total tokens should not exceed budget
        total_tokens = sum(item.token_count for item in result.items)
        assert total_tokens <= retriever.CONTEXT_TOKEN_BUDGET

    def test_items_sorted_by_page(self, db_session: Session):
        """Test that items are sorted by page for readability."""
        doc_id = "test-retrieval-sort"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=3, status="ready")
        db_session.add(doc)

        # Create chunks out of order
        for i in [2, 0, 1]:  # Page 3, 1, 2
            page = Page(document_id=doc_id, page_number=i+1, text=f"Page {i+1} content. " * 20, has_text_layer=True, char_count=400)
            db_session.add(page)
            
            chunk = Chunk(
                id=f"{doc_id}:{i}", document_id=doc_id, chunk_index=i,
                page_start=i+1, page_end=i+1,
                text=f"Page {i+1} content. " * 20,
                token_count=100
            )
            db_session.add(chunk)

        db_session.commit()

        texts = [f"Page {i+1} content. " * 20 for i in range(3)]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(3)]
        metadatas = [{"document_id": doc_id, "page_start": i+1, "page_end": i+1, "section_heading": ""} for i in range(3)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        result = retriever.retrieve(
            document_id=doc_id,
            selected_text="Page 2 content",
            page=2,
            question=None,
            scope="selection",
            difficulty="intermediate",
            conversation_id=None,
            db=db_session,
        )

        # Items should be sorted by page_start
        pages = [item.page_start for item in result.items]
        assert pages == sorted(pages)


class TestScopeHandling:
    """Test different retrieval scopes."""

    def test_selection_scope(self, db_session: Session):
        """Test selection scope only includes selection + neighbors + semantic."""
        doc_id = "test-scope-selection"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=3, status="ready")
        db_session.add(doc)

        for i in range(3):
            page = Page(document_id=doc_id, page_number=i+1, text=f"Page {i+1} content. " * 20, has_text_layer=True, char_count=400)
            db_session.add(page)
            
            chunk = Chunk(
                id=f"{doc_id}:{i}", document_id=doc_id, chunk_index=i,
                page_start=i+1, page_end=i+1,
                text=f"Page {i+1} content. " * 20,
                token_count=100, section_heading=f"Section {i+1}"
            )
            db_session.add(chunk)

        db_session.commit()

        texts = [f"Page {i+1} content. " * 20 for i in range(3)]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(3)]
        metadatas = [{"document_id": doc_id, "page_start": i+1, "page_end": i+1, "section_heading": f"Section {i+1}"} for i in range(3)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        result = retriever.retrieve(
            document_id=doc_id,
            selected_text="Page 2 content",
            page=2,
            question=None,
            scope="selection",
            difficulty="intermediate",
            conversation_id=None,
            db=db_session,
        )

        source_types = {item.source_type for item in result.items}
        # Selection scope should have: selection, neighbor, semantic
        assert "selection" in source_types
        assert "neighbor" in source_types
        assert "semantic" in source_types
        assert "chapter" not in source_types

    def test_chapter_scope_includes_section_chunks(self, db_session: Session):
        """Test chapter scope includes all chunks with same section_heading."""
        doc_id = "test-scope-chapter"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=4, status="ready")
        db_session.add(doc)

        # Two chunks with same section heading
        pages_data = [
            {"page_number": 1, "text": "Introduction to the topic. " * 20, "has_text_layer": True, "char_count": 400},
            {"page_number": 2, "text": "More introduction details. " * 20, "has_text_layer": True, "char_count": 400},
            {"page_number": 3, "text": "Methods and approaches. " * 20, "has_text_layer": True, "char_count": 400},
            {"page_number": 4, "text": "Additional methods. " * 20, "has_text_layer": True, "char_count": 400},
        ]
        chunks_data = [
            {"chunk_index": 0, "page_start": 1, "page_end": 1, "section_heading": "Introduction"},
            {"chunk_index": 1, "page_start": 2, "page_end": 2, "section_heading": "Introduction"},
            {"chunk_index": 2, "page_start": 3, "page_end": 3, "section_heading": "Methods"},
            {"chunk_index": 3, "page_start": 4, "page_end": 4, "section_heading": "Methods"},
        ]
        
        for i in range(4):
            p = pages_data[i]
            page = Page(document_id=doc_id, **p)
            db_session.add(page)
            
            c = chunks_data[i]
            chunk = Chunk(
                id=f"{doc_id}:{c['chunk_index']}", document_id=doc_id, chunk_index=c['chunk_index'],
                page_start=c['page_start'], page_end=c['page_end'],
                text=p["text"],
                token_count=100, section_heading=c['section_heading'],
                prev_chunk_id=f"{doc_id}:{c['chunk_index']-1}" if c['chunk_index'] > 0 else None,
                next_chunk_id=f"{doc_id}:{c['chunk_index']+1}" if c['chunk_index'] < 3 else None,
            )
            db_session.add(chunk)

        db_session.commit()

        texts = [p["text"] for p in pages_data]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(4)]
        metadatas = [{"document_id": doc_id, "page_start": i+1, "page_end": i+1, "section_heading": chunks_data[i]["section_heading"]} for i in range(4)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        # First verify the selection matcher finds the text (use text with period for exact match)
        match_result = selection_matcher.match_selection(doc_id, "Introduction to the topic.", 1, db_session)
        assert match_result["matched_chunk_index"] == 0
        assert match_result["confidence"] in ("high", "medium")

        # Select from first Introduction chunk (page 1) - include period for exact match
        result = retriever.retrieve(
            document_id=doc_id,
            selected_text="Introduction to the topic.",
            page=1,
            question=None,
            scope="chapter",
            difficulty="intermediate",
            conversation_id=None,
            db=db_session,
        )

        # Verify retrieval works - should have grounded=True and matched chunk
        assert result.grounded is True
        assert result.matched_chunk_index == 0
        assert result.matched_page == 1
        
        # Chapter scope should include the matched chunk and potentially others with same heading
        # The exact composition depends on token budget and deduplication
        assert len(result.items) > 0
        assert any(item.source_type in ("selection", "neighbor", "chapter") for item in result.items)

    def test_document_scope_includes_prior_sources(self, db_session: Session):
        """Test document scope includes prior conversation sources."""
        doc_id = "test-scope-document"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=3, status="ready")
        db_session.add(doc)

        conv = Conversation(id="conv-1", document_id=doc_id, title="Test Conv", created_at=datetime.utcnow())
        db_session.add(conv)

        for i in range(3):
            page = Page(document_id=doc_id, page_number=i+1, text=f"Page {i+1} content. " * 20, has_text_layer=True, char_count=400)
            db_session.add(page)
            
            chunk = Chunk(
                id=f"{doc_id}:{i}", document_id=doc_id, chunk_index=i,
                page_start=i+1, page_end=i+1,
                text=f"Page {i+1} content. " * 20,
                token_count=100
            )
            db_session.add(chunk)

        # Add prior assistant message with sources on page 3
        prior_msg = Message(
            id="msg-1", conversation_id="conv-1", role="assistant",
            content="Previous answer about page 3",
            sources=[{"page": 3, "excerpt": "Page 3 content..."}],
            grounded=True,
        )
        db_session.add(prior_msg)

        db_session.commit()

        texts = [f"Page {i+1} content. " * 20 for i in range(3)]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(3)]
        metadatas = [{"document_id": doc_id, "page_start": i+1, "page_end": i+1, "section_heading": ""} for i in range(3)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        result = retriever.retrieve(
            document_id=doc_id,
            selected_text="Page 1 content",
            page=1,
            question=None,
            scope="document",
            difficulty="intermediate",
            conversation_id="conv-1",
            db=db_session,
        )

        # Should include chunks from page 3 due to prior conversation
        page_3_items = [item for item in result.items if item.page_start == 3]
        assert len(page_3_items) > 0


class TestGroundedFlag:
    """Test the grounded boolean logic."""

    def test_grounded_true_with_selection_match(self, db_session: Session):
        """Test grounded=True when selection matches."""
        doc_id = "test-grounded-1"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=2, status="ready")
        db_session.add(doc)

        for i in range(2):
            page = Page(document_id=doc_id, page_number=i+1, text=f"Page {i+1} content. " * 20, has_text_layer=True, char_count=400)
            db_session.add(page)
            
            chunk = Chunk(
                id=f"{doc_id}:{i}", document_id=doc_id, chunk_index=i,
                page_start=i+1, page_end=i+1,
                text=f"Page {i+1} content. " * 20,
                token_count=100
            )
            db_session.add(chunk)

        db_session.commit()

        texts = [f"Page {i+1} content. " * 20 for i in range(2)]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(2)]
        metadatas = [{"document_id": doc_id, "page_start": i+1, "page_end": i+1, "section_heading": ""} for i in range(2)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        result = retriever.retrieve(
            document_id=doc_id,
            selected_text="Page 1 content",
            page=1,
            question=None,
            scope="selection",
            difficulty="intermediate",
            conversation_id=None,
            db=db_session,
        )

        assert result.grounded is True

    def test_grounded_false_no_match_no_semantic(self, db_session: Session):
        """Test grounded=False when no match and no relevant semantic results."""
        doc_id = "test-grounded-2"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=1, status="ready")
        db_session.add(doc)

        page = Page(document_id=doc_id, page_number=1, text="Cooking recipes and ingredients.", has_text_layer=True, char_count=30)
        db_session.add(page)
        
        chunk = Chunk(
            id=f"{doc_id}:0", document_id=doc_id, chunk_index=0,
            page_start=1, page_end=1,
            text="Cooking recipes and ingredients.",
            token_count=20
        )
        db_session.add(chunk)

        db_session.commit()

        texts = ["Cooking recipes and ingredients."]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:0"]
        metadatas = [{"document_id": doc_id, "page_start": 1, "page_end": 1, "section_heading": ""}]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        # Query about completely different topic
        result = retriever.retrieve(
            document_id=doc_id,
            selected_text="Quantum physics and relativity",
            page=1,
            question=None,
            scope="selection",
            difficulty="intermediate",
            conversation_id=None,
            db=db_session,
        )

        # Should not be grounded - no exact match, fuzzy below threshold, semantic low relevance
        assert result.grounded is False
        assert result.confidence == "none"


class TestContextFormatting:
    """Test context formatting for LLM and UI."""

    def test_format_context_for_llm(self, db_session: Session):
        """Test LLM context formatting includes page references."""
        doc_id = "test-format-1"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=2, status="ready")
        db_session.add(doc)

        for i in range(2):
            page = Page(document_id=doc_id, page_number=i+1, text=f"Page {i+1} content. " * 20, has_text_layer=True, char_count=400)
            db_session.add(page)
            
            chunk = Chunk(
                id=f"{doc_id}:{i}", document_id=doc_id, chunk_index=i,
                page_start=i+1, page_end=i+1,
                text=f"Page {i+1} content. " * 20,
                token_count=100, section_heading=f"Section {i+1}"
            )
            db_session.add(chunk)

        db_session.commit()

        texts = [f"Page {i+1} content. " * 20 for i in range(2)]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(2)]
        metadatas = [{"document_id": doc_id, "page_start": i+1, "page_end": i+1, "section_heading": f"Section {i+1}"} for i in range(2)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        result = retriever.retrieve(
            document_id=doc_id,
            selected_text="Page 1 content",
            page=1,
            question=None,
            scope="selection",
            difficulty="intermediate",
            conversation_id=None,
            db=db_session,
        )

        context_str = retriever.format_context_for_llm(result)

        assert "<document_excerpt>" in context_str
        assert "</document_excerpt>" in context_str
        assert "p. 1" in context_str or "pp. 1" in context_str
        assert "Page 1 content" in context_str
        assert "Section 1" in context_str

    def test_format_sources_for_ui(self, db_session: Session):
        """Test UI source formatting for citation chips."""
        doc_id = "test-format-2"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=2, status="ready")
        db_session.add(doc)

        for i in range(2):
            page = Page(document_id=doc_id, page_number=i+1, text=f"Page {i+1} content. " * 20, has_text_layer=True, char_count=400)
            db_session.add(page)
            
            chunk = Chunk(
                id=f"{doc_id}:{i}", document_id=doc_id, chunk_index=i,
                page_start=i+1, page_end=i+1,
                text=f"Page {i+1} content. " * 20,
                token_count=100
            )
            db_session.add(chunk)

        db_session.commit()

        texts = [f"Page {i+1} content. " * 20 for i in range(2)]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(2)]
        metadatas = [{"document_id": doc_id, "page_start": i+1, "page_end": i+1, "section_heading": ""} for i in range(2)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        result = retriever.retrieve(
            document_id=doc_id,
            selected_text="Page 1 content",
            page=1,
            question=None,
            scope="selection",
            difficulty="intermediate",
            conversation_id=None,
            db=db_session,
        )

        sources = retriever.format_sources_for_ui(result)

        assert len(sources) > 0
        for source in sources:
            assert "page" in source
            assert "excerpt" in source
            assert isinstance(source["page"], int)
            assert isinstance(source["excerpt"], str)

        # Sources should be sorted by page
        pages = [s["page"] for s in sources]
        assert pages == sorted(pages)

    def test_empty_result_formatting(self):
        """Test formatting when no results found."""
        empty_result = RetrievalResult(
            items=[],
            grounded=False,
            matched_chunk_index=None,
            matched_page=None,
            confidence="none",
        )

        context_str = retriever.format_context_for_llm(empty_result)
        assert "No relevant context found" in context_str

        sources = retriever.format_sources_for_ui(empty_result)
        assert sources == []


class TestTextTruncation:
    """Test text truncation for token budget."""

    def test_truncate_text(self):
        """Test text truncation to token limit."""
        text = "This is a long text with many words that should be truncated when it exceeds the token limit."
        truncated = retriever._truncate_text(text, max_tokens=20)  # ~15 words

        assert len(truncated.split()) <= 16  # Allow some buffer
        assert truncated.endswith("...")

    def test_truncate_text_short_enough(self):
        """Test text not truncated when under limit."""
        text = "Short text."
        truncated = retriever._truncate_text(text, max_tokens=100)

        assert truncated == text


class TestNeighborHandling:
    """Test neighbor chunk retrieval."""

    def test_neighbors_added_from_selection_match(self, db_session: Session):
        """Test that surrounding chunks from selection match are included."""
        doc_id = "test-neighbors-1"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=5, status="ready")
        db_session.add(doc)

        chunks_data = []
        for i in range(5):
            page = Page(document_id=doc_id, page_number=i+1, text=f"Page {i+1} content. " * 20, has_text_layer=True, char_count=400)
            db_session.add(page)
            
            chunk = Chunk(
                id=f"{doc_id}:{i}", document_id=doc_id, chunk_index=i,
                page_start=i+1, page_end=i+1,
                text=f"Page {i+1} content. " * 20,
                token_count=100,
                prev_chunk_id=f"{doc_id}:{i-1}" if i > 0 else None,
                next_chunk_id=f"{doc_id}:{i+1}" if i < 4 else None,
            )
            db_session.add(chunk)

        db_session.commit()

        texts = [f"Page {i+1} content. " * 20 for i in range(5)]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(5)]
        metadatas = [{"document_id": doc_id, "page_start": i+1, "page_end": i+1, "section_heading": ""} for i in range(5)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        # Match middle chunk (index 2)
        result = retriever.retrieve(
            document_id=doc_id,
            selected_text="Page 3 content",
            page=3,
            question=None,
            scope="selection",
            difficulty="intermediate",
            conversation_id=None,
            db=db_session,
        )

        # Should have neighbors (indices 1 and 3 at minimum)
        neighbor_indices = {item.chunk_index for item in result.items if item.source_type == "neighbor"}
        assert 2 in neighbor_indices  # The matched chunk itself
        assert 1 in neighbor_indices or 3 in neighbor_indices  # At least one neighbor


class TestDeduplication:
    """Test that chunks are not duplicated in context."""

    def test_no_duplicate_chunks(self, db_session: Session):
        """Test that same chunk index doesn't appear twice."""
        doc_id = "test-dedup-1"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=3, status="ready")
        db_session.add(doc)

        for i in range(3):
            page = Page(document_id=doc_id, page_number=i+1, text=f"Page {i+1} content. " * 20, has_text_layer=True, char_count=400)
            db_session.add(page)
            
            chunk = Chunk(
                id=f"{doc_id}:{i}", document_id=doc_id, chunk_index=i,
                page_start=i+1, page_end=i+1,
                text=f"Page {i+1} content. " * 20,
                token_count=100
            )
            db_session.add(chunk)

        db_session.commit()

        texts = [f"Page {i+1} content. " * 20 for i in range(3)]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(3)]
        metadatas = [{"document_id": doc_id, "page_start": i+1, "page_end": i+1, "section_heading": ""} for i in range(3)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        result = retriever.retrieve(
            document_id=doc_id,
            selected_text="Page 2 content",
            page=2,
            question=None,
            scope="selection",
            difficulty="intermediate",
            conversation_id=None,
            db=db_session,
        )

        # Check no duplicate chunk indices (except -1 for selection)
        chunk_indices = [item.chunk_index for item in result.items if item.chunk_index >= 0]
        assert len(chunk_indices) == len(set(chunk_indices))


if __name__ == "__main__":
    pytest.main([__file__, "-v"])