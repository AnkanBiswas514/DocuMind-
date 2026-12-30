"""Tests for Phase B1 - PDF Upload and Ingestion."""
import pytest
import io
from httpx import AsyncClient, ASGITransport
from app.main import app


@pytest.mark.asyncio
async def test_upload_valid_pdf():
    """Test uploading a valid PDF file."""
    # Create a minimal valid PDF
    pdf_content = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \ntrailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n193\n%%EOF"

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        files = {"files": ("test.pdf", io.BytesIO(pdf_content), "application/pdf")}
        response = await client.post("/api/documents", files=files)

    assert response.status_code == 200
    data = response.json()
    assert "results" in data
    assert len(data["results"]) == 1
    assert data["results"][0]["success"] is True
    assert data["results"][0]["filename"] == "test.pdf"
    assert "id" in data["results"][0]


@pytest.mark.asyncio
async def test_upload_invalid_extension():
    """Test uploading a file with invalid extension."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        files = {"files": ("test.txt", io.BytesIO(b"not a pdf"), "text/plain")}
        response = await client.post("/api/documents", files=files)

    assert response.status_code == 200
    data = response.json()
    assert data["results"][0]["success"] is False
    assert "extension" in data["results"][0]["error"].lower()


@pytest.mark.asyncio
async def test_upload_invalid_magic_bytes():
    """Test uploading a file with invalid magic bytes."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        files = {"files": ("test.pdf", io.BytesIO(b"not a pdf"), "application/pdf")}
        response = await client.post("/api/documents", files=files)

    assert response.status_code == 200
    data = response.json()
    assert data["results"][0]["success"] is False
    assert "magic bytes" in data["results"][0]["error"].lower()


@pytest.mark.asyncio
async def test_upload_multiple_files():
    """Test uploading multiple files at once."""
    pdf_content = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \ntrailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n193\n%%EOF"

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        files = [
            ("files", ("test1.pdf", io.BytesIO(pdf_content), "application/pdf")),
            ("files", ("test2.txt", io.BytesIO(b"not a pdf"), "text/plain")),
        ]
        response = await client.post("/api/documents", files=files)

    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) == 2
    # First should succeed, second should fail
    results = {r["filename"]: r for r in data["results"]}
    assert results["test1.pdf"]["success"] is True
    assert results["test2.txt"]["success"] is False


@pytest.mark.asyncio
async def test_list_documents():
    """Test listing documents."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/documents")

    assert response.status_code == 200
    data = response.json()
    assert "documents" in data
    assert isinstance(data["documents"], list)


@pytest.mark.asyncio
async def test_get_nonexistent_document():
    """Test getting a document that doesn't exist."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/documents/nonexistent-id")

    assert response.status_code == 404