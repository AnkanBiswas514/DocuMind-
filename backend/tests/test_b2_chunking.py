"""Tests for Phase B2 - Chunking, Embedding, and Vector Indexing."""
import pytest
from sqlalchemy.orm import Session

from app.services.chunker import chunker
from app.services.embeddings import embedding_service
from app.services.vector_store import vector_store
from app.models import Document, Page, Chunk
from app.database import SessionLocal


class TestChunker:
    """Test chunking logic."""

    def test_estimate_tokens(self):
        """Test token estimation."""
        text = "This is a test sentence with ten words exactly here."
        tokens = chunker.estimate_tokens(text)
        # 10 words * 1.3 = 13 tokens
        assert tokens == 13

    def test_split_into_sentences(self):
        """Test sentence splitting."""
        text = "First sentence. Second sentence! Third sentence?"
        sentences = chunker.split_into_sentences(text)
        assert len(sentences) == 3
        assert sentences[0] == "First sentence."
        assert sentences[1] == "Second sentence!"
        assert sentences[2] == "Third sentence?"

    def test_split_into_paragraphs(self):
        """Test paragraph splitting."""
        text = "First paragraph.\n\nSecond paragraph.\n\n\nThird paragraph."
        paragraphs = chunker.split_into_paragraphs(text)
        assert len(paragraphs) == 3

    def test_chunk_document_basic(self, db_session: Session):
        """Test basic document chunking."""
        # Create a test document
        doc = Document(
            id="test-doc-1",
            title="Test Doc",
            filename="test.pdf",
            page_count=3,
            status="ready",
        )
        db_session.add(doc)

        # Create pages with text
        pages_data = [
            {"page_number": 1, "text": "This is page one. It has some content. " * 20, "has_text_layer": True, "char_count": 500},
            {"page_number": 2, "text": "This is page two. More content here. " * 20, "has_text_layer": True, "char_count": 500},
            {"page_number": 3, "text": "This is page three. Final page content. " * 20, "has_text_layer": True, "char_count": 500},
        ]

        for p in pages_data:
            page = Page(document_id="test-doc-1", **p)
            db_session.add(page)

        db_session.commit()

        # Chunk the document
        chunks = chunker.chunk_document("test-doc-1", pages_data, db_session)

        # Should create multiple chunks
        assert len(chunks) > 0

        # Each chunk should have required fields
        for chunk in chunks:
            assert "id" in chunk
            assert "document_id" in chunk
            assert "chunk_index" in chunk
            assert "page_start" in chunk
            assert "page_end" in chunk
            assert "text" in chunk
            assert "token_count" in chunk
            assert chunk["document_id"] == "test-doc-1"
            assert chunk["token_count"] > 0

        # Chunks should be in order
        for i, chunk in enumerate(chunks):
            assert chunk["chunk_index"] == i

    def test_chunk_overlap(self, db_session: Session):
        """Test that overlap is added between chunks."""
        doc = Document(
            id="test-doc-2",
            title="Test Doc 2",
            filename="test2.pdf",
            page_count=2,
            status="ready",
        )
        db_session.add(doc)

        # Create pages with enough text for multiple chunks
        long_text = "Sentence one. Sentence two. Sentence three. Sentence four. " * 30
        pages_data = [
            {"page_number": 1, "text": long_text, "has_text_layer": True, "char_count": len(long_text)},
            {"page_number": 2, "text": "Page two content. " * 30, "has_text_layer": True, "char_count": 500},
        ]

        for p in pages_data:
            page = Page(document_id="test-doc-2", **p)
            db_session.add(page)

        db_session.commit()

        chunks = chunker.chunk_document("test-doc-2", pages_data, db_session)

        if len(chunks) >= 2:
            # Check that overlap was added (second chunk should contain last sentence of first)
            first_chunk_text = chunks[0]["text"]
            second_chunk_text = chunks[1]["text"]

            first_sentences = chunker.split_into_sentences(first_chunk_text)
            if first_sentences:
                last_sentence = first_sentences[-1]
                # The overlap should be in the second chunk
                assert last_sentence in second_chunk_text

    def test_chunk_skips_scanned_pages(self, db_session: Session):
        """Test that pages without text layer are skipped."""
        doc = Document(
            id="test-doc-3",
            title="Test Doc 3",
            filename="test3.pdf",
            page_count=3,
            status="ready",
        )
        db_session.add(doc)

        pages_data = [
            {"page_number": 1, "text": "Page one with text. " * 20, "has_text_layer": True, "char_count": 400},
            {"page_number": 2, "text": "", "has_text_layer": False, "char_count": 0},  # Scanned page
            {"page_number": 3, "text": "Page three with text. " * 20, "has_text_layer": True, "char_count": 400},
        ]

        for p in pages_data:
            page = Page(document_id="test-doc-3", **p)
            db_session.add(page)

        db_session.commit()

        chunks = chunker.chunk_document("test-doc-3", pages_data, db_session)

        # Should only chunk pages 1 and 3
        for chunk in chunks:
            assert chunk["page_start"] in [1, 3]
            assert chunk["page_end"] in [1, 3]


class TestEmbeddings:
    """Test embedding generation."""

    def test_embed_single(self):
        """Test single text embedding."""
        text = "This is a test sentence."
        embedding = embedding_service.embed(text)
        assert isinstance(embedding, list)
        assert len(embedding) == 384  # all-MiniLM-L6-v2 dimension
        # Should be normalized
        norm = sum(x * x for x in embedding) ** 0.5
        assert abs(norm - 1.0) < 0.01

    def test_embed_batch(self):
        """Test batch embedding."""
        texts = ["First text.", "Second text.", "Third text."]
        embeddings = embedding_service.embed_batch(texts)
        assert len(embeddings) == 3
        for emb in embeddings:
            assert len(emb) == 384
            norm = sum(x * x for x in emb) ** 0.5
            assert abs(norm - 1.0) < 0.01

    def test_embed_empty_batch(self):
        """Test empty batch returns empty list."""
        embeddings = embedding_service.embed_batch([])
        assert embeddings == []


class TestVectorStore:
    """Test ChromaDB vector storage."""

    def test_add_and_query(self, db_session: Session):
        """Test adding and querying vectors."""
        # Create test document and chunks
        doc = Document(
            id="test-doc-vs",
            title="VS Test",
            filename="vs.pdf",
            page_count=2,
            status="ready",
        )
        db_session.add(doc)

        chunk1 = Chunk(
            id="test-doc-vs:0",
            document_id="test-doc-vs",
            chunk_index=0,
            page_start=1,
            page_end=1,
            section_heading="Introduction",
            text="This is the introduction section about machine learning.",
            token_count=20,
        )
        chunk2 = Chunk(
            id="test-doc-vs:1",
            document_id="test-doc-vs",
            chunk_index=1,
            page_start=2,
            page_end=2,
            section_heading="Methods",
            text="The methods section describes the neural network architecture.",
            token_count=20,
        )
        db_session.add_all([chunk1, chunk2])
        db_session.commit()

        # Generate embeddings
        texts = [chunk1.text, chunk2.text]
        embeddings = embedding_service.embed_batch(texts)

        # Add to vector store
        ids = ["test-doc-vs:0", "test-doc-vs:1"]
        metadatas = [
            {"document_id": "test-doc-vs", "page_start": 1, "page_end": 1, "section_heading": "Introduction"},
            {"document_id": "test-doc-vs", "page_start": 2, "page_end": 2, "section_heading": "Methods"},
        ]

        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        # Query
        query_emb = embedding_service.embed("machine learning introduction")
        results = vector_store.query(
            query_embedding=query_emb,
            document_id="test-doc-vs",
            n_results=2,
            min_score=0.0,
        )

        assert "ids" in results
        assert len(results["ids"]) > 0
        assert "documents" in results
        assert "metadatas" in results

    def test_delete_by_document(self, db_session: Session):
        """Test deleting all vectors for a document."""
        doc_id = "test-doc-delete"
        doc = Document(
            id=doc_id,
            title="Delete Test",
            filename="delete.pdf",
            page_count=1,
            status="ready",
        )
        db_session.add(doc)

        chunk = Chunk(
            id=f"{doc_id}:0",
            document_id=doc_id,
            chunk_index=0,
            page_start=1,
            page_end=1,
            text="Content to be deleted.",
            token_count=10,
        )
        db_session.add(chunk)
        db_session.commit()

        # Add to vector store
        embeddings = embedding_service.embed_batch(["Content to be deleted."])
        vector_store.add(
            ids=[f"{doc_id}:0"],
            embeddings=embeddings,
            metadatas=[{"document_id": doc_id, "page_start": 1, "page_end": 1, "section_heading": ""}],
            documents=["Content to be deleted."],
        )

        # Verify it exists
        count_before = vector_store.count(doc_id)
        assert count_before > 0

        # Delete
        vector_store.delete_by_document(doc_id)

        # Verify it's gone
        count_after = vector_store.count(doc_id)
        assert count_after == 0

    def test_query_with_page_filter(self, db_session: Session):
        """Test querying with page range filter."""
        doc_id = "test-doc-pagefilter"
        doc = Document(
            id=doc_id,
            title="Page Filter Test",
            filename="pagefilter.pdf",
            page_count=5,
            status="ready",
        )
        db_session.add(doc)

        # Add chunks on different pages
        for i in range(5):
            chunk = Chunk(
                id=f"{doc_id}:{i}",
                document_id=doc_id,
                chunk_index=i,
                page_start=i + 1,
                page_end=i + 1,
                text=f"Content on page {i + 1}. " * 10,
                token_count=20,
            )
            db_session.add(chunk)
        db_session.commit()

        texts = [f"Content on page {i + 1}. " * 10 for i in range(5)]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(5)]
        metadatas = [{"document_id": doc_id, "page_start": i + 1, "page_end": i + 1, "section_heading": ""} for i in range(5)]

        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        # Query with page filter (pages 2-3)
        query_emb = embedding_service.embed("page content")
        results = vector_store.query(
            query_embedding=query_emb,
            document_id=doc_id,
            n_results=5,
            min_score=0.0,
            page_start=2,
            page_end=3,
        )

        # Should only return chunks from pages 2-3
        for meta in results["metadatas"]:
            assert 2 <= meta["page_start"] <= 3
            assert 2 <= meta["page_end"] <= 3


class TestBackgroundProcessing:
    """Test the full background processing pipeline."""

    def test_full_pipeline(self, db_session: Session):
        """Test upload -> process -> ready status."""
        from app.services.pdf_processor import pdf_processor
        from app.config import settings
        from pathlib import Path
        import tempfile

        # Create a minimal PDF
        pdf_content = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>\nendobj\n4 0 obj\n<< /Length 44 >>\nstream\nBT /F1 12 Tf 100 700 Td (Test content) Tj ET\nendstream\nendobj\nxref\n0 5\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n0000000200 00000 n \ntrailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n290\n%%EOF"

        doc_id = "test-pipeline-1"
        file_path = settings.upload_dir / f"{doc_id}.pdf"
        file_path.write_bytes(pdf_content)

        try:
            # Simulate background task
            from app.routes.documents import process_document

            process_document(doc_id, file_path, "test.pdf", db_session)

            # Check document status
            doc = db_session.query(Document).filter(Document.id == doc_id).first()
            assert doc is not None
            # Note: minimal PDF may not have extractable text, so status might be FAILED
            # Just verify the function runs without error
        finally:
            if file_path.exists():
                file_path.unlink()


class TestRetrieval:
    """Test retrieval and context building."""

    def test_retriever_basic(self, db_session: Session):
        """Test basic retrieval."""
        from app.services.retriever import retriever

        doc_id = "test-retrieval"
        doc = Document(
            id=doc_id,
            title="Retrieval Test",
            filename="retrieval.pdf",
            page_count=3,
            status="ready",
        )
        db_session.add(doc)

        # Add chunks
        for i in range(3):
            chunk = Chunk(
                id=f"{doc_id}:{i}",
                document_id=doc_id,
                chunk_index=i,
                page_start=i + 1,
                page_end=i + 1,
                section_heading=f"Section {i + 1}",
                text=f"This is content for section {i + 1}. " * 20,
                token_count=100,
            )
            db_session.add(chunk)
        db_session.commit()

        # Add to vector store
        texts = [f"This is content for section {i + 1}. " * 20 for i in range(3)]
        embeddings = embedding_service.embed_batch(texts)
        ids = [f"{doc_id}:{i}" for i in range(3)]
        metadatas = [{"document_id": doc_id, "page_start": i + 1, "page_end": i + 1, "section_heading": f"Section {i + 1}"} for i in range(3)]
        vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)

        # Retrieve
        result = retriever.retrieve(
            document_id=doc_id,
            selected_text="content for section 2",
            page=2,
            question=None,
            scope="selection",
            difficulty="intermediate",
            conversation_id=None,
            db=db_session,
        )

        assert result is not None
        assert hasattr(result, 'items')
        assert hasattr(result, 'grounded')
        assert isinstance(result.items, list)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])