"""Vector store service using ChromaDB."""
import chromadb
from chromadb.config import Settings as ChromaSettings
from typing import List, Dict, Any, Optional

from app.config import settings


class VectorStore:
    """ChromaDB vector store for document chunks."""

    def __init__(self):
        self.client: Optional[chromadb.PersistentClient] = None
        self.collection = None

    def initialize(self):
        """Initialize ChromaDB client and collection."""
        self.client = chromadb.PersistentClient(
            path=str(settings.chroma_persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self.collection = self.client.get_or_create_collection(
            name="documents",
            metadata={"hnsw:space": "cosine"},
        )

    def add(
        self,
        ids: List[str],
        embeddings: List[List[float]],
        metadatas: List[Dict[str, Any]],
        documents: List[str],
    ):
        """Add documents to the vector store."""
        if not self.collection:
            self.initialize()
        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            metadatas=metadatas,
            documents=documents,
        )

    def query(
        self,
        query_embedding: List[float],
        document_id: str,
        n_results: int = 6,
        min_score: float = 0.3,
        page_start: Optional[int] = None,
        page_end: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Query the vector store with filters."""
        if not self.collection:
            self.initialize()

        # Build where clause
        if page_start is not None and page_end is not None:
            where = {
                "$and": [
                    {"document_id": document_id},
                    {"page_start": {"$lte": page_end}},
                    {"page_end": {"$gte": page_start}},
                ]
            }
        else:
            where = {"document_id": document_id}

        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where,
            include=["documents", "metadatas", "distances"],
        )

        # Filter by minimum score (cosine similarity = 1 - distance)
        filtered_results = {
            "ids": [],
            "documents": [],
            "metadatas": [],
            "distances": [],
        }

        if results["ids"] and results["ids"][0]:
            for i, distance in enumerate(results["distances"][0]):
                score = 1 - distance
                if score >= min_score:
                    filtered_results["ids"].append(results["ids"][0][i])
                    filtered_results["documents"].append(results["documents"][0][i])
                    filtered_results["metadatas"].append(results["metadatas"][0][i])
                    filtered_results["distances"].append(distance)

        return filtered_results

    def get_by_ids(self, ids: List[str]) -> Dict[str, Any]:
        """Get documents by IDs."""
        if not self.collection:
            self.initialize()
        return self.collection.get(ids=ids, include=["documents", "metadatas"])

    def delete_by_document(self, document_id: str):
        """Delete all chunks for a document."""
        if not self.collection:
            self.initialize()
        # Get all IDs for this document
        results = self.collection.get(where={"document_id": document_id}, include=[])
        if results["ids"]:
            self.collection.delete(ids=results["ids"])

    def count(self, document_id: str) -> int:
        """Count chunks for a document."""
        if not self.collection:
            self.initialize()
        results = self.collection.get(where={"document_id": document_id}, include=[])
        return len(results["ids"])


vector_store = VectorStore()