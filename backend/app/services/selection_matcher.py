"""Selection to location matching with multiple fallback strategies."""
import re
import unicodedata
from typing import List, Dict, Any, Optional, Tuple
from rapidfuzz import fuzz
from sqlalchemy.orm import Session

from app.models import Chunk, Page
from app.services.embeddings import embedding_service
from app.services.vector_store import vector_store
from app.config import settings


class SelectionMatcher:
    """Match user selection to document chunks using multiple strategies."""

    # Unicode ligatures to normalize
    LIGATURES = {
        'ﬁ': 'fi', 'ﬂ': 'fl', 'ﬀ': 'ff', 'ﬃ': 'ffi', 'ﬄ': 'ffl',
        'ﬅ': 'ft', 'ﬆ': 'st', 'Ꜳ': 'AA', 'ꜳ': 'aa', 'Ꜵ': 'AO', 'ꜵ': 'ao',
        'Ꜷ': 'AU', 'ꜷ': 'au', 'Ꜹ': 'AV', 'ꜹ': 'av', 'Ꜻ': 'AV', 'ꜻ': 'av',
        'Ꜽ': 'AY', 'ꜽ': 'ay', 'ᵫ': 'ue', 'ᵬ': 'vp', 'ᵭ': 'db', 'ᵮ': 'qp',
        'ᵯ': 'hv', 'ᵰ': 'lb', 'ᵱ': 'lm', 'ᵲ': 'ls', 'ᵳ': 'lt', 'ᵴ': 'lz',
    }

    def normalize_text(self, text: str) -> str:
        """Normalize text for comparison."""
        # Normalize Unicode
        text = unicodedata.normalize('NFC', text)

        # Replace ligatures
        for lig, replacement in self.LIGATURES.items():
            text = text.replace(lig, replacement)

        # Remove soft hyphens
        text = text.replace('\u00ad', '')

        # Fix hyphenated line breaks: "word-\nbreak" -> "wordbreak"
        text = re.sub(r'(\w)-\s*\n\s*(\w)', r'\1\2', text)

        # Collapse whitespace
        text = re.sub(r'\s+', ' ', text)

        return text.strip()

    def match_selection(
        self,
        document_id: str,
        selected_text: str,
        page_number: int,
        db: Session,
    ) -> Dict[str, Any]:
        """
        Match selected text to chunks.

        Returns:
            Dict with matched_chunk_index, page, confidence, surrounding_chunks
        """
        normalized_selection = self.normalize_text(selected_text)

        if len(normalized_selection) < 3:
            return {"matched_chunk_index": None, "page": page_number, "confidence": "none", "surrounding_chunks": []}

        # Strategy 1: Exact match on stated page
        result = self._exact_match(document_id, normalized_selection, page_number, db)
        if result["matched_chunk_index"] is not None:
            result["confidence"] = "high"
            return result

        # Strategy 2: Fuzzy match on page and adjacent pages
        result = self._fuzzy_match(document_id, normalized_selection, page_number, db)
        if result["matched_chunk_index"] is not None:
            result["confidence"] = "medium"
            return result

        # Strategy 3: Semantic search with page proximity
        result = self._semantic_match(document_id, normalized_selection, page_number, db)
        if result["matched_chunk_index"] is not None:
            result["confidence"] = "low"
            return result

        # No match found
        return {"matched_chunk_index": None, "page": page_number, "confidence": "none", "surrounding_chunks": []}

    def _exact_match(
        self,
        document_id: str,
        normalized_selection: str,
        page_number: int,
        db: Session,
    ) -> Dict[str, Any]:
        """Try exact substring match on the stated page."""
        page = db.query(Page).filter(
            Page.document_id == document_id,
            Page.page_number == page_number
        ).first()

        if not page or not page.has_text_layer:
            return {"matched_chunk_index": None, "page": page_number, "surrounding_chunks": []}

        normalized_page_text = self.normalize_text(page.text)

        if normalized_selection in normalized_page_text:
            # Find which chunk contains this text
            chunks = db.query(Chunk).filter(
                Chunk.document_id == document_id,
                Chunk.page_start <= page_number,
                Chunk.page_end >= page_number
            ).order_by(Chunk.chunk_index).all()

            for chunk in chunks:
                normalized_chunk_text = self.normalize_text(chunk.text)
                if normalized_selection in normalized_chunk_text:
                    surrounding = self._get_surrounding_chunks(chunk, db)
                    return {
                        "matched_chunk_index": chunk.chunk_index,
                        "page": page_number,
                        "surrounding_chunks": surrounding,
                    }

        return {"matched_chunk_index": None, "page": page_number, "surrounding_chunks": []}

    def _fuzzy_match(
        self,
        document_id: str,
        normalized_selection: str,
        page_number: int,
        db: Session,
    ) -> Dict[str, Any]:
        """Fuzzy match against chunks on the page and adjacent pages."""
        # Search chunks on page_number - 1, page_number, page_number + 1
        target_pages = [page_number - 1, page_number, page_number + 1]
        target_pages = [p for p in target_pages if p >= 1]

        chunks = db.query(Chunk).filter(
            Chunk.document_id == document_id,
            Chunk.page_start.in_(target_pages) | Chunk.page_end.in_(target_pages)
        ).order_by(Chunk.chunk_index).all()

        best_match = None
        best_score = 0

        for chunk in chunks:
            normalized_chunk_text = self.normalize_text(chunk.text)
            # Use partial_ratio for substring matching
            score = fuzz.partial_ratio(normalized_selection, normalized_chunk_text)
            if score > best_score and score >= 85:
                best_score = score
                best_match = chunk

        if best_match:
            surrounding = self._get_surrounding_chunks(best_match, db)
            return {
                "matched_chunk_index": best_match.chunk_index,
                "page": best_match.page_start,  # Approximate
                "surrounding_chunks": surrounding,
            }

        return {"matched_chunk_index": None, "page": page_number, "surrounding_chunks": []}

    def _semantic_match(
        self,
        document_id: str,
        normalized_selection: str,
        page_number: int,
        db: Session,
    ) -> Dict[str, Any]:
        """Semantic search with page proximity preference."""
        # Embed the selection
        query_embedding = embedding_service.embed(normalized_selection)

        # Search with page proximity: prefer chunks near the stated page
        page_start = max(1, page_number - 2)
        page_end = page_number + 2

        results = vector_store.query(
            query_embedding=query_embedding,
            document_id=document_id,
            n_results=settings.retrieval_top_k,
            min_score=settings.retrieval_min_score,
            page_start=page_start,
            page_end=page_end,
        )

        if results["ids"]:
            # Get the first result's chunk index
            chunk_id = results["ids"][0]
            # Parse chunk index from ID: {document_id}:{chunk_index}
            chunk_index = int(chunk_id.split(":")[-1])

            chunk = db.query(Chunk).filter(
                Chunk.document_id == document_id,
                Chunk.chunk_index == chunk_index
            ).first()

            if chunk:
                surrounding = self._get_surrounding_chunks(chunk, db)
                return {
                    "matched_chunk_index": chunk_index,
                    "page": chunk.page_start,
                    "surrounding_chunks": surrounding,
                }

        return {"matched_chunk_index": None, "page": page_number, "surrounding_chunks": []}

    def _get_surrounding_chunks(self, chunk: Chunk, db: Session, radius: int = 2) -> List[Dict[str, Any]]:
        """Get surrounding chunks for context."""
        surrounding = []

        # Previous chunks
        current = chunk
        for _ in range(radius):
            if current.prev_chunk_id:
                prev = db.query(Chunk).filter(Chunk.id == current.prev_chunk_id).first()
                if prev:
                    surrounding.insert(0, {
                        "chunk_index": prev.chunk_index,
                        "page_start": prev.page_start,
                        "page_end": prev.page_end,
                        "section_heading": prev.section_heading,
                        "text": prev.text[:500],  # Truncate for context
                    })
                    current = prev
                else:
                    break

        # Next chunks
        current = chunk
        for _ in range(radius):
            if current.next_chunk_id:
                next_chunk = db.query(Chunk).filter(Chunk.id == current.next_chunk_id).first()
                if next_chunk:
                    surrounding.append({
                        "chunk_index": next_chunk.chunk_index,
                        "page_start": next_chunk.page_start,
                        "page_end": next_chunk.page_end,
                        "section_heading": next_chunk.section_heading,
                        "text": next_chunk.text[:500],
                    })
                    current = next_chunk
                else:
                    break

        return surrounding


selection_matcher = SelectionMatcher()