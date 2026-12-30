"""FastAPI application entry point."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import init_db, engine
from app.routes import documents, highlights, chat
from app.services.vector_store import vector_store
from app.services.embeddings import embedding_service
from app.services.llm.openai_compatible import llm_provider

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting DocuMind backend...")
    init_db()
    logger.info("Database initialized")

    # Initialize embedding model (lazy load on first use is handled by service)
    logger.info("Embedding service ready")

    # Initialize vector store
    try:
        vector_store.initialize()
        logger.info("Vector store initialized")
    except Exception as e:
        logger.error(f"Vector store initialization failed: {e}")

    # Check LLM configuration
    if settings.llm_base_url and settings.llm_api_key:
        logger.info(f"LLM configured: {settings.llm_model} at {settings.llm_base_url}")
    else:
        logger.warning("LLM not configured - chat functionality will not work")

    yield

    # Shutdown
    logger.info("Shutting down DocuMind backend...")
    engine.dispose()


app = FastAPI(
    title="DocuMind API",
    description="AI-powered study companion with PDF grounding",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware for frontend development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled exception occurred")
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


# Health check endpoint
@app.get("/api/health", response_model=None)
async def health_check():
    """Health check endpoint showing component status."""
    from app.schemas import HealthComponent, HealthResponse
    from sqlalchemy import text

    components = []

    # Database
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        components.append(HealthComponent(name="database", status="ok"))
    except Exception as e:
        components.append(HealthComponent(name="database", status="error", detail=str(e)))

    # Vector store
    try:
        vector_store.client.heartbeat()
        components.append(HealthComponent(name="vector_store", status="ok"))
    except Exception as e:
        components.append(HealthComponent(name="vector_store", status="error", detail=str(e)))

    # Embedding model
    try:
        _ = embedding_service.model
        components.append(HealthComponent(name="embedding_model", status="ok"))
    except Exception as e:
        components.append(HealthComponent(name="embedding_model", status="error", detail=str(e)))

    # LLM
    if settings.llm_base_url and settings.llm_api_key:
        components.append(HealthComponent(name="llm", status="ok", detail=f"{settings.llm_model} at {settings.llm_base_url}"))
    else:
        components.append(HealthComponent(name="llm", status="not_configured", detail="LLM_BASE_URL and LLM_API_KEY not set"))

    overall_status = "ok" if all(c.status == "ok" for c in components) else "degraded"

    return HealthResponse(status=overall_status, components=components)


# Include routers
app.include_router(documents.router, prefix="/api")
app.include_router(highlights.router, prefix="/api")
app.include_router(chat.router, prefix="/api")

# Serve uploaded files for PDF.js
app.mount("/api/files", StaticFiles(directory=settings.upload_dir), name="files")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)