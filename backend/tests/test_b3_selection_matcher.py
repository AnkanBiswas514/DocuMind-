"""Tests for Phase B3 - Selection to Location Matching."""
import pytest
from sqlalchemy.orm import Session

from app.services.selection_matcher import selection_matcher
from app.models import Document, Page, Chunk
from app.database import SessionLocal


class TestNormalization:
    """Test text normalization."""

    def test_normalize_basic(self):
        """Test basic whitespace normalization."""
        text = "  Hello   world  \n\n  test  "
        normalized = selection_matcher.normalize_text(text)
        assert normalized == "Hello world test"

    def test_normalize_ligatures(self):
        """Test ligature replacement."""
        text = "ﬁle ﬂow ﬀice ﬃnd ﬄat"
        normalized = selection_matcher.normalize_text(text)
        assert normalized == "file flow ffice ffind fflat"

    def test_normalize_soft_hyphens(self):
        """Test soft hyphen removal."""
        text = "hy\u00adphen\u00adated"
        normalized = selection_matcher.normalize_text(text)
        assert normalized == "hyphenated"

    def test_normalize_hyphenated_linebreaks(self):
        """Test hyphenated line break fixing."""
        text = "word-\nbreak"
        normalized = selection_matcher.normalize_text(text)
        assert normalized == "wordbreak"

        text2 = "multi-\n  line\n  break"
        normalized2 = selection_matcher.normalize_text(text2)
        assert normalized2 == "multiline break"

    def test_normalize_unicode(self):
        """Test Unicode NFC normalization."""
        # Composed vs decomposed characters
        text = "café"  # NFC
        normalized = selection_matcher.normalize_text(text)
        assert normalized == "café"


class TestExactMatch:
    """Test Strategy 1: Exact normalized substring match."""

    def test_exact_match_on_page(self, db_session: Session):
        """Test exact match finds correct chunk on stated page."""
        doc_id = "test-exact-1"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=3, status="ready")
        db_session.add(doc)

        # Create pages with known text
        pages_data = [
            {"page_number": 1, "text": "This is page one content. Machine learning is fascinating.", "has_text_layer": True, "char_count": 60},
            {"page_number": 2, "text": "Page two content here. Deep learning uses neural networks.", "has_text_layer": True, "char_count": 60},
            {"page_number": 3, "text": "Final page content. Transformers changed everything.", "has_text_layer": True, "char_count": 60},
        ]
        for p in pages_data:
            page = Page(document_id=doc_id, **p)
            db_session.add(page)

        # Create chunks matching pages
        chunks_data = [
            {"id": f"{doc_id}:0", "document_id": doc_id, "chunk_index": 0, "page_start": 1, "page_end": 1, "text": "This is page one content. Machine learning is fascinating.", "token_count": 20},
            {"id": f"{doc_id}:1", "document_id": doc_id, "chunk_index": 1, "page_start": 2, "page_end": 2, "text": "Page two content here. Deep learning uses neural networks.", "token_count": 20},
            {"id": f"{doc_id}:2", "document_id": doc_id, "chunk_index": 2, "page_start": 3, "page_end": 3, "text": "Final page content. Transformers changed everything.", "token_count": 20},
        ]
        for c in chunks_data:
            chunk = Chunk(**c)
            db_session.add(chunk)

        db_session.commit()

        # Exact match on page 2
        result = selection_matcher.match_selection(doc_id, "Deep learning uses neural networks", 2, db_session)

        assert result["matched_chunk_index"] == 1
        assert result["confidence"] == "high"
        assert result["page"] == 2

    def test_exact_match_with_whitespace_differences(self, db_session: Session):
        """Test exact match handles extra whitespace."""
        doc_id = "test-exact-2"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=2, status="ready")
        db_session.add(doc)

        pages_data = [
            {"page_number": 1, "text": "Machine   learning\n\nis    great.", "has_text_layer": True, "char_count": 40},
        ]
        for p in pages_data:
            page = Page(document_id=doc_id, **p)
            db_session.add(page)

        chunks_data = [
            {"id": f"{doc_id}:0", "document_id": doc_id, "chunk_index": 0, "page_start": 1, "page_end": 1, "text": "Machine   learning\n\nis    great.", "token_count": 15},
        ]
        for c in chunks_data:
            chunk = Chunk(**c)
            db_session.add(chunk)

        db_session.commit()

        # Selection has different whitespace
        result = selection_matcher.match_selection(doc_id, "Machine learning is great", 1, db_session)

        assert result["matched_chunk_index"] == 0
        assert result["confidence"] == "high"

    def test_exact_match_fails_on_wrong_page(self, db_session: Session):
        """Test exact match doesn't match on wrong page."""
        doc_id = "test-exact-3"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=2, status="ready")
        db_session.add(doc)

        pages_data = [
            {"page_number": 1, "text": "Content on page one.", "has_text_layer": True, "char_count": 20},
            {"page_number": 2, "text": "Content on page two.", "has_text_layer": True, "char_count": 20},
        ]
        for p in pages_data:
            page = Page(document_id=doc_id, **p)
            db_session.add(page)

        chunks_data = [
            {"id": f"{doc_id}:0", "document_id": doc_id, "chunk_index": 0, "page_start": 1, "page_end": 1, "text": "Content on page one.", "token_count": 10},
            {"id": f"{doc_id}:1", "document_id": doc_id, "chunk_index": 1, "page_start": 2, "page_end": 2, "text": "Content on page two.", "token_count": 10},
        ]
        for c in chunks_data:
            chunk = Chunk(**c)
            db_session.add(chunk)

        db_session.commit()

        # Select text from page 2 but claim it's from page 1
        result = selection_matcher.match_selection(doc_id, "Content on page two", 1, db_session)

        # Should not match (or fall through to fuzzy)
        assert result["matched_chunk_index"] is None or result["confidence"] != "high"

    def test_exact_match_scanned_page(self, db_session: Session):
        """Test exact match handles pages without text layer."""
        doc_id = "test-exact-4"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=2, status="ready")
        db_session.add(doc)

        pages_data = [
            {"page_number": 1, "text": "", "has_text_layer": False, "char_count": 0},
            {"page_number": 2, "text": "Page two has text.", "has_text_layer": True, "char_count": 20},
        ]
        for p in pages_data:
            page = Page(document_id=doc_id, **p)
            db_session.add(page)

        chunks_data = [
            {"id": f"{doc_id}:0", "document_id": doc_id, "chunk_index": 0, "page_start": 2, "page_end": 2, "text": "Page two has text.", "token_count": 10},
        ]
        for c in chunks_data:
            chunk = Chunk(**c)
            db_session.add(chunk)

        db_session.commit()

        # Exact match fails on scanned page 1, but fuzzy match finds it on adjacent page 2
        result = selection_matcher.match_selection(doc_id, "Page two has text", 1, db_session)

        # Fuzzy match should find it on page 2 with medium confidence
        assert result["matched_chunk_index"] == 0
        assert result["confidence"] == "medium"
        assert result["page"] == 2


class TestFuzzyMatch:
    """Test Strategy 2: Fuzzy match with rapidfuzz."""

    def test_fuzzy_match_typos(self, db_session: Session):
        """Test fuzzy match handles minor typos."""
        doc_id = "test-fuzzy-1"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=2, status="ready")
        db_session.add(doc)

        pages_data = [
            {"page_number": 1, "text": "Machine learning is a subset of artificial intelligence.", "has_text_layer": True, "char_count": 60},
            {"page_number": 2, "text": "Deep learning uses neural networks with many layers.", "has_text_layer": True, "char_count": 55},
        ]
        for p in pages_data:
            page = Page(document_id=doc_id, **p)
            db_session.add(page)

        chunks_data = [
            {"id": f"{doc_id}:0", "document_id": doc_id, "chunk_index": 0, "page_start": 1, "page_end": 1, "text": "Machine learning is a subset of artificial intelligence.", "token_count": 20},
            {"id": f"{doc_id}:1", "document_id": doc_id, "chunk_index": 1, "page_start": 2, "page_end": 2, "text": "Deep learning uses neural networks with many layers.", "token_count": 20},
        ]
        for c in chunks_data:
            chunk = Chunk(**c)
            db_session.add(chunk)

        db_session.commit()

        # Selection with typo: "artifical" instead of "artificial"
        result = selection_matcher.match_selection(doc_id, "Machine learning is a subset of artifical intelligence", 1, db_session)

        # Should match with medium confidence
        assert result["matched_chunk_index"] == 0
        assert result["confidence"] == "medium"

    def test_fuzzy_match_adjacent_page(self, db_session: Session):
        """Test fuzzy match searches adjacent pages."""
        doc_id = "test-fuzzy-2"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=3, status="ready")
        db_session.add(doc)

        pages_data = [
            {"page_number": 1, "text": "Introduction to the topic.", "has_text_layer": True, "char_count": 30},
            {"page_number": 2, "text": "The main concept is explained here in detail.", "has_text_layer": True, "char_count": 45},
            {"page_number": 3, "text": "Conclusion and summary.", "has_text_layer": True, "char_count": 25},
        ]
        for p in pages_data:
            page = Page(document_id=doc_id, **p)
            db_session.add(page)

        chunks_data = [
            {"id": f"{doc_id}:0", "document_id": doc_id, "chunk_index": 0, "page_start": 1, "page_end": 1, "text": "Introduction to the topic.", "token_count": 10},
            {"id": f"{doc_id}:1", "document_id": doc_id, "chunk_index": 1, "page_start": 2, "page_end": 2, "text": "The main concept is explained here in detail.", "token_count": 15},
            {"id": f"{doc_id}:2", "document_id": doc_id, "chunk_index": 2, "page_start": 3, "page_end": 3, "text": "Conclusion and summary.", "token_count": 10},
        ]
        for c in chunks_data:
            chunk = Chunk(**c)
            db_session.add(chunk)

        db_session.commit()

        # User selects text from page 2 but reports page 1 (off by one)
        result = selection_matcher.match_selection(doc_id, "main concept is explained here", 1, db_session)

        # Should find it on adjacent page 2
        assert result["matched_chunk_index"] == 1
        assert result["confidence"] == "medium"

    def test_fuzzy_match_below_threshold(self, db_session: Session):
        """Test fuzzy match rejects low similarity."""
        doc_id = "test-fuzzy-3"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=1, status="ready")
        db_session.add(doc)

        pages_data = [
            {"page_number": 1, "text": "Completely different content about cooking recipes.", "has_text_layer": True, "char_count": 50},
        ]
        for p in pages_data:
            page = Page(document_id=doc_id, **p)
            db_session.add(page)

        chunks_data = [
            {"id": f"{doc_id}:0", "document_id": doc_id, "chunk_index": 0, "page_start": 1, "page_end": 1, "text": "Completely different content about cooking recipes.", "token_count": 15},
        ]
        for c in chunks_data:
            chunk = Chunk(**c)
            db_session.add(chunk)

        db_session.commit()

        # Unrelated selection
        result = selection_matcher.match_selection(doc_id, "Machine learning algorithms", 1, db_session)

        assert result["matched_chunk_index"] is None
        assert result["confidence"] == "none"


class TestSemanticMatch:
    """Test Strategy 3: Semantic search with embeddings."""

    def test_semantic_match_related_concept(self, db_session: Session):
        """Test semantic match finds conceptually related content."""
        doc_id = "test-semantic-1"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=3, status="ready")
        db_session.add(doc)

        pages_data = [
            {"page_number": 1, "text": "Neural networks are computing systems inspired by biological brains.", "has_text_layer": True, "char_count": 65},
            {"page_number": 2, "text": "Backpropagation is the algorithm used to train neural networks.", "has_text_layer": True, "char_count": 60},
            {"page_number": 3, "text": "Convolutional networks excel at image recognition tasks.", "has_text_layer": True, "char_count": 55},
        ]
        for p in pages_data:
            page = Page(document_id=doc_id, **p)
            db_session.add(page)

        chunks_data = [
            {"id": f"{doc_id}:0", "document_id": doc_id, "chunk_index": 0, "page_start": 1, "page_end": 1, "text": "Neural networks are computing systems inspired by biological brains.", "token_count": 20},
            {"id": f"{doc_id}:1", "document_id": doc_id, "chunk_index": 1, "page_start": 2, "page_end": 2, "text": "Backpropagation is the algorithm used to train neural networks.", "token_count": 20},
            {"id": f"{doc_id}:2", "document_id": doc_id, "chunk_index": 2, "page_start": 3, "page_end": 3, "text": "Convolutional networks excel at image recognition tasks.", "token_count": 20},
        ]
        for c in chunks_data:
            chunk = Chunk(**c)
            db_session.add(chunk)

        db_session.commit()

        # Add to vector store
        from app.services.embeddings import embedding_service
        from app.services.vector_store import vector_store

        texts = [c["text"] for c in chunks_data]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(3)]
        metadatas = [{"document_id": doc_id, "page_start": i+1, "page_end": i+1, "section_heading": ""} for i in range(3)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        # Query with related but not exact text
        result = selection_matcher.match_selection(doc_id, "How do you train a neural network?", 1, db_session)

        # Should find the backpropagation chunk (semantically related)
        assert result["matched_chunk_index"] == 1
        assert result["confidence"] == "low"

    def test_semantic_match_page_proximity(self, db_session: Session):
        """Test semantic match prefers nearby pages."""
        doc_id = "test-semantic-2"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=5, status="ready")
        db_session.add(doc)

        # Same concept appears on multiple pages
        pages_data = [
            {"page_number": 1, "text": "Introduction to optimization methods.", "has_text_layer": True, "char_count": 40},
            {"page_number": 2, "text": "Gradient descent is an optimization algorithm.", "has_text_layer": True, "char_count": 45},
            {"page_number": 3, "text": "Stochastic gradient descent improves convergence.", "has_text_layer": True, "char_count": 50},
            {"page_number": 4, "text": "Adam optimizer combines momentum and adaptive rates.", "has_text_layer": True, "char_count": 50},
            {"page_number": 5, "text": "Optimization is crucial for machine learning.", "has_text_layer": True, "char_count": 45},
        ]
        for p in pages_data:
            page = Page(document_id=doc_id, **p)
            db_session.add(page)

        chunks_data = []
        for i, p in enumerate(pages_data):
            chunks_data.append({
                "id": f"{doc_id}:{i}", "document_id": doc_id, "chunk_index": i,
                "page_start": p["page_number"], "page_end": p["page_number"],
                "text": p["text"], "token_count": 20
            })
        for c in chunks_data:
            chunk = Chunk(**c)
            db_session.add(chunk)

        db_session.commit()

        # Add to vector store
        from app.services.embeddings import embedding_service
        from app.services.vector_store import vector_store

        texts = [c["text"] for c in chunks_data]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(5)]
        metadatas = [{"document_id": doc_id, "page_start": i+1, "page_end": i+1, "section_heading": ""} for i in range(5)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        # Select from page 3, should prefer page 3 or nearby
        result = selection_matcher.match_selection(doc_id, "gradient descent optimization", 3, db_session)

        assert result["matched_chunk_index"] is not None
        assert result["confidence"] == "low"
        # Should be near page 3 (page 2, 3, or 4)
        assert 1 <= result["page"] <= 4


class TestSurroundingChunks:
    """Test surrounding chunks retrieval."""

    def test_get_surrounding_chunks(self, db_session: Session):
        """Test surrounding chunks are retrieved correctly."""
        doc_id = "test-surround-1"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=5, status="ready")
        db_session.add(doc)

        chunks_data = []
        for i in range(5):
            chunks_data.append({
                "id": f"{doc_id}:{i}", "document_id": doc_id, "chunk_index": i,
                "page_start": i+1, "page_end": i+1,
                "text": f"Chunk {i} content. " * 10, "token_count": 20,
                "prev_chunk_id": f"{doc_id}:{i-1}" if i > 0 else None,
                "next_chunk_id": f"{doc_id}:{i+1}" if i < 4 else None,
            })
        for c in chunks_data:
            chunk = Chunk(**c)
            db_session.add(chunk)

        db_session.commit()

        # Get surrounding for middle chunk (index 2)
        chunk = db_session.query(Chunk).filter(Chunk.id == f"{doc_id}:2").first()
        surrounding = selection_matcher._get_surrounding_chunks(chunk, db_session, radius=2)

        # Should have 2 previous and 2 next (4 total)
        assert len(surrounding) == 4
        indices = [c["chunk_index"] for c in surrounding]
        assert indices == [0, 1, 3, 4]

    def test_surrounding_chunks_at_boundaries(self, db_session: Session):
        """Test surrounding chunks at document boundaries."""
        doc_id = "test-surround-2"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=3, status="ready")
        db_session.add(doc)

        chunks_data = [
            {"id": f"{doc_id}:0", "document_id": doc_id, "chunk_index": 0, "page_start": 1, "page_end": 1, "text": "First chunk.", "token_count": 10, "next_chunk_id": f"{doc_id}:1"},
            {"id": f"{doc_id}:1", "document_id": doc_id, "chunk_index": 1, "page_start": 2, "page_end": 2, "text": "Middle chunk.", "token_count": 10, "prev_chunk_id": f"{doc_id}:0", "next_chunk_id": f"{doc_id}:2"},
            {"id": f"{doc_id}:2", "document_id": doc_id, "chunk_index": 2, "page_start": 3, "page_end": 3, "text": "Last chunk.", "token_count": 10, "prev_chunk_id": f"{doc_id}:1"},
        ]
        for c in chunks_data:
            chunk = Chunk(**c)
            db_session.add(chunk)

        db_session.commit()

        # First chunk
        chunk0 = db_session.query(Chunk).filter(Chunk.id == f"{doc_id}:0").first()
        surrounding0 = selection_matcher._get_surrounding_chunks(chunk0, db_session, radius=2)
        assert len(surrounding0) == 2  # Only next chunks
        assert all(c["chunk_index"] > 0 for c in surrounding0)

        # Last chunk
        chunk2 = db_session.query(Chunk).filter(Chunk.id == f"{doc_id}:2").first()
        surrounding2 = selection_matcher._get_surrounding_chunks(chunk2, db_session, radius=2)
        assert len(surrounding2) == 2  # Only previous chunks
        assert all(c["chunk_index"] < 2 for c in surrounding2)


class TestShortSelection:
    """Test handling of very short selections."""

    def test_selection_too_short(self, db_session: Session):
        """Test selections under 3 characters return no match."""
        doc_id = "test-short-1"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=1, status="ready")
        db_session.add(doc)

        pages_data = [{"page_number": 1, "text": "Content here.", "has_text_layer": True, "char_count": 15}]
        for p in pages_data:
            page = Page(document_id=doc_id, **p)
            db_session.add(page)

        db_session.commit()

        result = selection_matcher.match_selection(doc_id, "a", 1, db_session)
        assert result["matched_chunk_index"] is None
        assert result["confidence"] == "none"

        result = selection_matcher.match_selection(doc_id, "ab", 1, db_session)
        assert result["matched_chunk_index"] is None
        assert result["confidence"] == "none"

        # 3 chars passes the length check but may not match anything
        result = selection_matcher.match_selection(doc_id, "xyz", 1, db_session)
        assert result["confidence"] == "none"


class TestConfidenceOrdering:
    """Test that confidence levels are ordered correctly."""

    def test_exact_beats_fuzzy(self, db_session: Session):
        """Test exact match takes precedence over fuzzy."""
        doc_id = "test-confidence-1"
        doc = Document(id=doc_id, title="Test", filename="test.pdf", page_count=1, status="ready")
        db_session.add(doc)

        pages_data = [{"page_number": 1, "text": "Exact match text here.", "has_text_layer": True, "char_count": 25}]
        for p in pages_data:
            page = Page(document_id=doc_id, **p)
            db_session.add(page)

        chunks_data = [{"id": f"{doc_id}:0", "document_id": doc_id, "chunk_index": 0, "page_start": 1, "page_end": 1, "text": "Exact match text here.", "token_count": 15}]
        for c in chunks_data:
            chunk = Chunk(**c)
            db_session.add(chunk)

        db_session.commit()

        # Exact match should win
        result = selection_matcher.match_selection(doc_id, "Exact match text here", 1, db_session)
        assert result["confidence"] == "high"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])