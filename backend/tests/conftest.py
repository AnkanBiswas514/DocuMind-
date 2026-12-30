"""Pytest configuration and fixtures."""
import pytest
import pytest_asyncio
from httpx import AsyncClient
from app.main import app
from app.database import engine, SessionLocal, Base
from app.config import settings
from app.models import Document, Page, Chunk, Highlight, Conversation, Message


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    """Set up test database."""
    # Create tables
    Base.metadata.create_all(bind=engine)
    yield
    # Clean up
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session():
    """Provide a database session for tests."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture(autouse=True)
def cleanup_database(db_session):
    """Clean up database after each test by deleting all test data."""
    yield
    # Delete all data in reverse dependency order
    db_session.query(Message).delete()
    db_session.query(Conversation).delete()
    db_session.query(Highlight).delete()
    db_session.query(Chunk).delete()
    db_session.query(Page).delete()
    db_session.query(Document).delete()
    db_session.commit()


@pytest.fixture
def async_client():
    """Provide an async HTTP client for testing."""
    from contextlib import asynccontextmanager
    
    @asynccontextmanager
    async def _client():
        async with AsyncClient(app=app, base_url="http://test") as client:
            yield client
    
    return _client


# Fake LLM provider for testing
class FakeLLMProvider:
    """Fake LLM provider that returns predefined responses."""

    def __init__(self, responses=None):
        self.responses = responses or ["This is a test response."]
        self.call_count = 0

    async def stream(self, messages, temperature=0.3, max_tokens=2048):
        response = self.responses[self.call_count % len(self.responses)]
        self.call_count += 1
        # Yield tokens one by one
        for word in response.split():
            yield word + " "
        yield ""

    async def complete(self, messages, temperature=0.3, max_tokens=2048):
        response = self.responses[self.call_count % len(self.responses)]
        self.call_count += 1
        return response


# Fake embedding function for testing
class FakeEmbeddingFunction:
    """Fake embedding function that returns deterministic vectors."""

    def __call__(self, texts):
        import hashlib
        embeddings = []
        for text in texts:
            # Create deterministic "embedding" from hash
            hash_obj = hashlib.md5(text.encode())
            hash_bytes = hash_obj.digest()
            # Convert to 384-dim vector (all-MiniLM-L6-v2 dimension)
            vec = []
            for i in range(384):
                vec.append((hash_bytes[i % 16] / 255.0) * 2 - 1)
            # Normalize
            norm = sum(x*x for x in vec) ** 0.5
            vec = [x/norm for x in vec]
            embeddings.append(vec)
        return embeddings


@pytest.fixture
def fake_llm():
    """Provide a fake LLM provider."""
    return FakeLLMProvider()


@pytest.fixture
def fake_embedding():
    """Provide a fake embedding function."""
    return FakeEmbeddingFunction()