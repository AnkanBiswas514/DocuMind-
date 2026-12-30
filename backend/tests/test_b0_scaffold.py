"""Tests for Phase B0 - Scaffold."""
import pytest
from httpx import AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_health_endpoint():
    """Test health check endpoint returns component status."""
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "components" in data
        assert isinstance(data["components"], list)

        # Check component names
        component_names = [c["name"] for c in data["components"]]
        assert "database" in component_names
        assert "vector_store" in component_names
        assert "embedding_model" in component_names
        assert "llm" in component_names


@pytest.mark.asyncio
async def test_app_starts():
    """Test that the FastAPI app can be created."""
    assert app is not None
    assert app.title == "DocuMind API"