"""Tests for Phase B7 - Reading Progress, Highlights, and Search."""
import pytest
from unittest.mock import patch
from httpx import AsyncClient

from app.main import app
from app.schemas import HighlightColor
from app.models import Document, Page, Highlight
from app.database import SessionLocal


class TestReadingProgress:
    """Test reading progress endpoints."""

    @pytest.fixture
    def test_doc(self, db_session):
        """Create a test document with pages."""
        doc = Document(
            id="test-progress-doc",
            title="Progress Test",
            filename="progress.pdf",
            page_count=10,
            status="ready",
        )
        db_session.add(doc)

        # Add some pages
        for i in range(1, 11):
            page = Page(
                document_id=doc.id,
                page_number=i,
                text=f"Page {i} content. " * 20,
                has_text_layer=True,
                char_count=300,
            )
            db_session.add(page)

        db_session.commit()
        return doc

    @pytest.mark.asyncio
    async def test_update_progress(self, async_client, test_doc):
        """Test updating reading progress."""
        async with async_client() as client:
            response = await client.put(
                f"/api/documents/{test_doc.id}/progress",
                json={"page": 5},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["last_read_page"] == 5
        assert "last_opened_at" in data

        # Verify in database
        session = SessionLocal()
        try:
            doc = session.query(Document).filter(Document.id == test_doc.id).first()
            assert doc.last_read_page == 5
            assert doc.last_opened_at is not None
        finally:
            session.close()

    @pytest.mark.asyncio
    async def test_update_progress_invalid_page(self, async_client, test_doc):
        """Test updating progress with invalid page number."""
        async with async_client() as client:
            response = await client.put(
                f"/api/documents/{test_doc.id}/progress",
                json={"page": 15},  # Beyond page count
            )

        assert response.status_code == 200  # No validation in endpoint, just saves
        data = response.json()
        assert data["last_read_page"] == 15

    @pytest.mark.asyncio
    async def test_update_progress_nonexistent_doc(self, async_client):
        """Test updating progress for non-existent document."""
        async with async_client() as client:
            response = await client.put(
                "/api/documents/nonexistent/progress",
                json={"page": 1},
            )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_progress_included_in_list(self, async_client, test_doc):
        """Test that progress is included in document list."""
        # First update progress
        async with async_client() as client:
            await client.put(
                f"/api/documents/{test_doc.id}/progress",
                json={"page": 3},
            )

        # Then list documents
        async with async_client() as client:
            response = await client.get("/api/documents")

        assert response.status_code == 200
        docs = response.json()["documents"]
        doc = next(d for d in docs if d["id"] == test_doc.id)
        assert doc["last_read_page"] == 3
        assert doc["last_opened_at"] is not None


class TestSearch:
    """Test document search endpoints."""

    @pytest.fixture
    def search_doc(self, db_session):
        """Create a document with searchable content."""
        doc = Document(
            id="test-search-doc",
            title="Search Test",
            filename="search.pdf",
            page_count=5,
            status="ready",
        )
        db_session.add(doc)

        # Add pages with specific searchable content
        pages_data = [
            {"page_number": 1, "text": "Introduction to machine learning concepts and algorithms.", "has_text_layer": True, "char_count": 60},
            {"page_number": 2, "text": "Neural networks are a type of machine learning model inspired by brains.", "has_text_layer": True, "char_count": 75},
            {"page_number": 3, "text": "Deep learning uses multiple layers of neural networks for complex tasks.", "has_text_layer": True, "char_count": 75},
            {"page_number": 4, "text": "Supervised learning requires labeled training data for classification.", "has_text_layer": True, "char_count": 65},
            {"page_number": 5, "text": "Unsupervised learning finds patterns in unlabeled data.", "has_text_layer": True, "char_count": 55},
        ]
        for p in pages_data:
            page = Page(document_id=doc.id, **p)
            db_session.add(page)

        db_session.commit()
        return doc

    @pytest.mark.asyncio
    async def test_search_basic(self, async_client, search_doc):
        """Test basic search functionality."""
        async with async_client() as client:
            response = await client.get(
                f"/api/documents/{search_doc.id}/search",
                params={"q": "neural networks"},
            )

        assert response.status_code == 200
        data = response.json()
        assert "hits" in data
        assert len(data["hits"]) >= 1

        # Check hit structure
        hit = data["hits"][0]
        assert "page" in hit
        assert "snippet" in hit
        assert isinstance(hit["page"], int)
        assert isinstance(hit["snippet"], str)

    @pytest.mark.asyncio
    async def test_search_case_insensitive(self, async_client, search_doc):
        """Test that search is case insensitive."""
        async with async_client() as client:
            response1 = await client.get(
                f"/api/documents/{search_doc.id}/search",
                params={"q": "MACHINE LEARNING"},
            )
            response2 = await client.get(
                f"/api/documents/{search_doc.id}/search",
                params={"q": "machine learning"},
            )

        assert response1.status_code == 200
        assert response2.status_code == 200
        # Both should find the same hits
        hits1 = response1.json()["hits"]
        hits2 = response2.json()["hits"]
        assert len(hits1) == len(hits2)

    @pytest.mark.asyncio
    async def test_search_empty_query(self, async_client, search_doc):
        """Test search with empty query returns empty results."""
        async with async_client() as client:
            response = await client.get(
                f"/api/documents/{search_doc.id}/search",
                params={"q": ""},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["hits"] == []

    @pytest.mark.asyncio
    async def test_search_nonexistent_term(self, async_client, search_doc):
        """Test search with term not in document."""
        async with async_client() as client:
            response = await client.get(
                f"/api/documents/{search_doc.id}/search",
                params={"q": "quantum physics"},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["hits"] == []

    @pytest.mark.asyncio
    async def test_search_results_sorted_by_page(self, async_client, search_doc):
        """Test that search results are ordered by page number."""
        async with async_client() as client:
            response = await client.get(
                f"/api/documents/{search_doc.id}/search",
                params={"q": "learning"},
            )

        assert response.status_code == 200
        data = response.json()
        hits = data["hits"]
        pages = [hit["page"] for hit in hits]
        assert pages == sorted(pages)

    @pytest.mark.asyncio
    async def test_search_snippet_contains_query(self, async_client, search_doc):
        """Test that snippets contain the search term."""
        async with async_client() as client:
            response = await client.get(
                f"/api/documents/{search_doc.id}/search",
                params={"q": "supervised"},
            )

        assert response.status_code == 200
        data = response.json()
        for hit in data["hits"]:
            assert "supervised" in hit["snippet"].lower()

    @pytest.mark.asyncio
    async def test_search_nonexistent_doc(self, async_client):
        """Test search on non-existent document."""
        async with async_client() as client:
            response = await client.get(
                "/api/documents/nonexistent/search",
                params={"q": "test"},
            )

        assert response.status_code == 404


class TestHighlights:
    """Test highlights CRUD endpoints."""

    @pytest.fixture
    def highlight_doc(self, db_session):
        """Create a document for highlight testing."""
        doc = Document(
            id="test-highlight-doc",
            title="Highlight Test",
            filename="highlight.pdf",
            page_count=10,
            status="ready",
        )
        db_session.add(doc)

        # Add pages
        for i in range(1, 11):
            page = Page(
                document_id=doc.id,
                page_number=i,
                text=f"Page {i} content. " * 20,
                has_text_layer=True,
                char_count=300,
            )
            db_session.add(page)

        db_session.commit()
        return doc

    @pytest.mark.asyncio
    async def test_create_highlight(self, async_client, highlight_doc):
        """Test creating a highlight."""
        async with async_client() as client:
            response = await client.post(
                f"/api/documents/{highlight_doc.id}/highlights",
                json={
                    "page": 3,
                    "text": "Important concept here",
                    "color": "yellow",
                    "note": "This is important for exam",
                    "anchor": {"x": 100, "y": 200},
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert data["page"] == 3
        assert data["text"] == "Important concept here"
        assert data["color"] == "yellow"
        assert data["note"] == "This is important for exam"
        assert data["anchor"] == {"x": 100, "y": 200}
        assert "id" in data
        assert "created_at" in data

    @pytest.mark.asyncio
    async def test_create_highlight_invalid_color(self, async_client, highlight_doc):
        """Test creating highlight with invalid color."""
        async with async_client() as client:
            response = await client.post(
                f"/api/documents/{highlight_doc.id}/highlights",
                json={
                    "page": 3,
                    "text": "Test",
                    "color": "purple",  # Not a valid color
                },
            )

        assert response.status_code == 422  # Validation error

    @pytest.mark.asyncio
    async def test_create_highlight_invalid_page(self, async_client, highlight_doc):
        """Test creating highlight with invalid page number."""
        async with async_client() as client:
            response = await client.post(
                f"/api/documents/{highlight_doc.id}/highlights",
                json={
                    "page": 15,  # Beyond page count
                    "text": "Test",
                    "color": "yellow",
                },
            )

        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_create_highlight_nonexistent_doc(self, async_client):
        """Test creating highlight on non-existent document."""
        async with async_client() as client:
            response = await client.post(
                "/api/documents/nonexistent/highlights",
                json={
                    "page": 1,
                    "text": "Test",
                    "color": "yellow",
                },
            )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_list_highlights(self, async_client, highlight_doc, db_session):
        """Test listing highlights for a document."""
        # Create some highlights
        highlight1 = Highlight(
            id="hl-1",
            document_id=highlight_doc.id,
            page=2,
            text="First highlight",
            color=HighlightColor.YELLOW,
            note="Note 1",
        )
        highlight2 = Highlight(
            id="hl-2",
            document_id=highlight_doc.id,
            page=5,
            text="Second highlight",
            color=HighlightColor.BLUE,
            note="Note 2",
        )
        db_session.add_all([highlight1, highlight2])
        db_session.commit()

        async with async_client() as client:
            response = await client.get(
                f"/api/documents/{highlight_doc.id}/highlights",
            )

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 2
        # Should be ordered by page then created_at
        assert data[0]["page"] == 2
        assert data[1]["page"] == 5

    @pytest.mark.asyncio
    async def test_get_highlight(self, async_client, highlight_doc, db_session):
        """Test getting a specific highlight."""
        highlight = Highlight(
            id="hl-get-1",
            document_id=highlight_doc.id,
            page=3,
            text="Get this highlight",
            color=HighlightColor.GREEN,
        )
        db_session.add(highlight)
        db_session.commit()

        async with async_client() as client:
            response = await client.get(f"/api/highlights/{highlight.id}")

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == highlight.id
        assert data["page"] == 3
        assert data["text"] == "Get this highlight"
        assert data["color"] == "green"

    @pytest.mark.asyncio
    async def test_get_nonexistent_highlight(self, async_client):
        """Test getting non-existent highlight."""
        async with async_client() as client:
            response = await client.get("/api/highlights/nonexistent")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_update_highlight_color(self, async_client, highlight_doc, db_session):
        """Test updating highlight color."""
        highlight = Highlight(
            id="hl-update-1",
            document_id=highlight_doc.id,
            page=4,
            text="Update this",
            color=HighlightColor.YELLOW,
            note="Original note",
        )
        db_session.add(highlight)
        db_session.commit()

        async with async_client() as client:
            response = await client.patch(
                f"/api/highlights/{highlight.id}",
                json={"color": "red"},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["color"] == "red"
        assert data["note"] == "Original note"  # Unchanged

    @pytest.mark.asyncio
    async def test_update_highlight_note(self, async_client, highlight_doc, db_session):
        """Test updating highlight note."""
        highlight = Highlight(
            id="hl-update-2",
            document_id=highlight_doc.id,
            page=4,
            text="Update this",
            color=HighlightColor.BLUE,
            note="Old note",
        )
        db_session.add(highlight)
        db_session.commit()

        async with async_client() as client:
            response = await client.patch(
                f"/api/highlights/{highlight.id}",
                json={"note": "New note"},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["note"] == "New note"
        assert data["color"] == "blue"  # Unchanged

    @pytest.mark.asyncio
    async def test_update_nonexistent_highlight(self, async_client):
        """Test updating non-existent highlight."""
        async with async_client() as client:
            response = await client.patch(
                "/api/highlights/nonexistent",
                json={"color": "red"},
            )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_highlight(self, async_client, highlight_doc, db_session):
        """Test deleting a highlight."""
        highlight = Highlight(
            id="hl-delete-1",
            document_id=highlight_doc.id,
            page=6,
            text="Delete this",
            color=HighlightColor.RED,
        )
        db_session.add(highlight)
        db_session.commit()

        async with async_client() as client:
            response = await client.delete(f"/api/highlights/{highlight.id}")

        assert response.status_code == 200
        assert response.json()["success"] is True

        # Verify deleted
        session = SessionLocal()
        try:
            deleted = session.query(Highlight).filter(Highlight.id == highlight.id).first()
            assert deleted is None
        finally:
            session.close()

    @pytest.mark.asyncio
    async def test_delete_nonexistent_highlight(self, async_client):
        """Test deleting non-existent highlight."""
        async with async_client() as client:
            response = await client.delete("/api/highlights/nonexistent")

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_highlight_colors_enum(self, async_client, highlight_doc):
        """Test all valid highlight colors."""
        valid_colors = ["yellow", "blue", "green", "red"]

        for color in valid_colors:
            async with async_client() as client:
                response = await client.post(
                    f"/api/documents/{highlight_doc.id}/highlights",
                    json={
                        "page": 1,
                        "text": f"Test {color}",
                        "color": color,
                    },
                )
            assert response.status_code == 200
            assert response.json()["color"] == color


class TestGetPage:
    """Test getting individual page text."""

    @pytest.fixture
    def page_doc(self, db_session):
        """Create a document with pages."""
        doc = Document(
            id="test-page-doc",
            title="Page Test",
            filename="pages.pdf",
            page_count=3,
            status="ready",
        )
        db_session.add(doc)

        for i in range(1, 4):
            page = Page(
                document_id=doc.id,
                page_number=i,
                text=f"Content of page {i}. " * 30,
                has_text_layer=True,
                char_count=400,
            )
            db_session.add(page)

        db_session.commit()
        return doc

    @pytest.mark.asyncio
    async def test_get_page(self, async_client, page_doc):
        """Test getting a specific page."""
        async with async_client() as client:
            response = await client.get(
                f"/api/documents/{page_doc.id}/pages/2",
            )

        assert response.status_code == 200
        data = response.json()
        assert data["page_number"] == 2
        assert "Content of page 2" in data["text"]
        assert data["has_text_layer"] is True
        assert data["char_count"] > 0

    @pytest.mark.asyncio
    async def test_get_nonexistent_page(self, async_client, page_doc):
        """Test getting non-existent page."""
        async with async_client() as client:
            response = await client.get(
                f"/api/documents/{page_doc.id}/pages/99",
            )

        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_page_nonexistent_doc(self, async_client):
        """Test getting page from non-existent document."""
        async with async_client() as client:
            response = await client.get(
                "/api/documents/nonexistent/pages/1",
            )

        assert response.status_code == 404


if __name__ == "__main__":
    pytest.main([__file__, "-v"])