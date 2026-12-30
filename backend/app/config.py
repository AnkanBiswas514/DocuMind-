"""Application configuration using pydantic-settings."""
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM Configuration
    llm_base_url: str = Field(default="http://localhost:11434/v1", alias="LLM_BASE_URL")
    llm_api_key: str = Field(default="ollama", alias="LLM_API_KEY")
    llm_model: str = Field(default="llama3.1:8b", alias="LLM_MODEL")

    # Embedding Configuration
    embedding_model: str = Field(default="all-MiniLM-L6-v2", alias="EMBEDDING_MODEL")

    # Storage Configuration
    storage_dir: Path = Field(default=Path("./storage"), alias="STORAGE_DIR")
    max_upload_mb: int = Field(default=200, alias="MAX_UPLOAD_MB")

    # Retrieval Configuration
    retrieval_top_k: int = Field(default=6, alias="RETRIEVAL_TOP_K")
    retrieval_min_score: float = Field(default=0.3, alias="RETRIEVAL_MIN_SCORE")

    # Database
    database_url: str = Field(default="sqlite:///./storage/sqlite/documind.db", alias="DATABASE_URL")

    # ChromaDB
    chroma_persist_dir: Path = Field(default=Path("./storage/chroma"), alias="CHROMA_PERSIST_DIR")

    @property
    def upload_dir(self) -> Path:
        """Directory for uploaded PDF files."""
        return self.storage_dir / "uploads"

    @property
    def max_upload_bytes(self) -> int:
        """Maximum upload size in bytes."""
        return self.max_upload_mb * 1024 * 1024


settings = Settings()