"""Retrieval and context building for LLM."""
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from sqlalchemy.orm import Session

from app.models import Chunk, Message
from app.services.embeddings import embedding_service
from app.services.vector_store import vector_store
from app.services.selection_matcher import selection_matcher
from app.config import settings


@dataclass
class ContextItem:
    """A single context item for the LLM."""
    chunk_index: int
    page_start: int
    page_end: int
    section_heading: Optional[str]
    text: str
    token_count: int
    source_type: str  # "selection", "neighbor", "semantic", "chapter"


@dataclass
class RetrievalResult:
    """Result of retrieval with context items."""
    items: List[ContextItem]
    grounded: bool
    matched_chunk_index: Optional[int] = None
    matched_page: Optional[int] = None
    confidence: str = "none"


class Retriever:
    """Build context pack for LLM from selection and conversation history."""

    CONTEXT_TOKEN_BUDGET = 3000
    TOKENS_PER_WORD = 1.3

    def estimate_tokens(self, text: str) -> int:
        return int(len(text.split()) * self.TOKENS_PER_WORD)

    def retrieve(
        self,
        document_id: str,
        selected_text: Optional[str],
        page: Optional[int],
        question: Optional[str],
        scope: str,
        difficulty: str,
        conversation_id: Optional[str],
        db: Session,
    ) -> RetrievalResult:
        """
        Build context pack for LLM.

        Priority order:
        1. Selected passage (verbatim with page)
        2. Containing chunk + immediate neighbors
        3. Semantic top-k (filtered by score)
        4. For chapter scope: all chunks with same section_heading
        5. For document scope: semantic top-k + prior sources
        """
        items = []
        used_chunk_indices = set()
        grounded = False
        matched_chunk_index = None
        matched_page = None
        confidence = "none"

        # 1. Handle selection matching
        if selected_text and page:
            match_result = selection_matcher.match_selection(document_id, selected_text, page, db)
            matched_chunk_index = match_result["matched_chunk_index"]
            matched_page = match_result["page"]
            confidence = match_result["confidence"]

            if matched_chunk_index is not None:
                grounded = True
                # Add selected passage as first item (verbatim)
                selection_item = ContextItem(
                    chunk_index=-1,  # Special marker for selection
                    page_start=page,
                    page_end=page,
                    section_heading=None,
                    text=f"[Selected passage, p. {page}]\n{selected_text}",
                    token_count=self.estimate_tokens(selected_text) + 20,
                    source_type="selection",
                )
                items.append(selection_item)

                # 2. Add containing chunk and neighbors
                chunk = db.query(Chunk).filter(
                    Chunk.document_id == document_id,
                    Chunk.chunk_index == matched_chunk_index
                ).first()

                if chunk:
                    used_chunk_indices.add(chunk.chunk_index)
                    chunk_item = ContextItem(
                        chunk_index=chunk.chunk_index,
                        page_start=chunk.page_start,
                        page_end=chunk.page_end,
                        section_heading=chunk.section_heading,
                        text=chunk.text,
                        token_count=chunk.token_count,
                        source_type="neighbor",
                    )
                    items.append(chunk_item)

                    # Add neighbors
                    for neighbor_data in match_result["surrounding_chunks"]:
                        if neighbor_data["chunk_index"] not in used_chunk_indices:
                            neighbor = db.query(Chunk).filter(
                                Chunk.document_id == document_id,
                                Chunk.chunk_index == neighbor_data["chunk_index"]
                            ).first()
                            if neighbor:
                                used_chunk_indices.add(neighbor.chunk_index)
                                neighbor_item = ContextItem(
                                    chunk_index=neighbor.chunk_index,
                                    page_start=neighbor.page_start,
                                    page_end=neighbor.page_end,
                                    section_heading=neighbor.section_heading,
                                    text=neighbor.text,
                                    token_count=neighbor.token_count,
                                    source_type="neighbor",
                                )
                                items.append(neighbor_item)

        # 3. Semantic search for additional context
        query_text = selected_text or question or ""
        if query_text:
            query_embedding = embedding_service.embed(query_text)

            # Determine page range for proximity preference
            page_start = matched_page - 2 if matched_page else None
            page_end = matched_page + 2 if matched_page else None

            results = vector_store.query(
                query_embedding=query_embedding,
                document_id=document_id,
                n_results=settings.retrieval_top_k * 2,  # Get more to filter
                min_score=settings.retrieval_min_score,
                page_start=page_start,
                page_end=page_end,
            )

            for i, (chunk_id, text, metadata) in enumerate(zip(
                results["ids"], results["documents"], results["metadatas"]
            )):
                chunk_idx = int(chunk_id.split(":")[-1])
                if chunk_idx in used_chunk_indices:
                    continue

                chunk = db.query(Chunk).filter(
                    Chunk.document_id == document_id,
                    Chunk.chunk_index == chunk_idx
                ).first()

                if chunk:
                    used_chunk_indices.add(chunk_idx)
                    items.append(ContextItem(
                        chunk_index=chunk.chunk_index,
                        page_start=chunk.page_start,
                        page_end=chunk.page_end,
                        section_heading=chunk.section_heading,
                        text=chunk.text,
                        token_count=chunk.token_count,
                        source_type="semantic",
                    ))

        # 4. Chapter scope: add all chunks with same section_heading
        if scope == "chapter" and matched_chunk_index is not None:
            matched_chunk = db.query(Chunk).filter(
                Chunk.document_id == document_id,
                Chunk.chunk_index == matched_chunk_index
            ).first()

            if matched_chunk and matched_chunk.section_heading:
                chapter_chunks = db.query(Chunk).filter(
                    Chunk.document_id == document_id,
                    Chunk.section_heading == matched_chunk.section_heading
                ).order_by(Chunk.chunk_index).all()

                for ch in chapter_chunks:
                    if ch.chunk_index not in used_chunk_indices:
                        used_chunk_indices.add(ch.chunk_index)
                        items.append(ContextItem(
                            chunk_index=ch.chunk_index,
                            page_start=ch.page_start,
                            page_end=ch.page_end,
                            section_heading=ch.section_heading,
                            text=ch.text,
                            token_count=ch.token_count,
                            source_type="chapter",
                        ))

        # 5. Document scope: add prior conversation sources
        if scope == "document" and conversation_id:
            prior_messages = db.query(Message).filter(
                Message.conversation_id == conversation_id,
                Message.role == "assistant",
                Message.sources.isnot(None)
            ).order_by(Message.created_at.desc()).limit(5).all()

            prior_chunk_indices = set()
            for msg in prior_messages:
                if msg.sources:
                    for source in msg.sources:
                        if isinstance(source, dict) and "page" in source:
                            # Find chunks on this page
                            page_chunks = db.query(Chunk).filter(
                                Chunk.document_id == document_id,
                                Chunk.page_start <= source["page"],
                                Chunk.page_end >= source["page"]
                            ).all()
                            for ch in page_chunks:
                                prior_chunk_indices.add(ch.chunk_index)

            for idx in prior_chunk_indices:
                if idx not in used_chunk_indices:
                    chunk = db.query(Chunk).filter(
                        Chunk.document_id == document_id,
                        Chunk.chunk_index == idx
                    ).first()
                    if chunk:
                        used_chunk_indices.add(idx)
                        items.append(ContextItem(
                            chunk_index=chunk.chunk_index,
                            page_start=chunk.page_start,
                            page_end=chunk.page_end,
                            section_heading=chunk.section_heading,
                            text=chunk.text,
                            token_count=chunk.token_count,
                            source_type="semantic",
                        ))

        # Apply token budget: sort by page for readability, then truncate
        items.sort(key=lambda x: (x.page_start, x.chunk_index))

        # Truncate to token budget
        total_tokens = 0
        final_items = []
        for item in items:
            if total_tokens + item.token_count <= self.CONTEXT_TOKEN_BUDGET:
                final_items.append(item)
                total_tokens += item.token_count
            else:
                # Try to fit a truncated version
                remaining = self.CONTEXT_TOKEN_BUDGET - total_tokens
                if remaining > 100:
                    truncated_text = self._truncate_text(item.text, remaining)
                    if truncated_text:
                        final_items.append(ContextItem(
                            chunk_index=item.chunk_index,
                            page_start=item.page_start,
                            page_end=item.page_end,
                            section_heading=item.section_heading,
                            text=truncated_text,
                            token_count=remaining,
                            source_type=item.source_type,
                        ))
                break

        # Check if grounded
        has_selection = any(item.source_type == "selection" for item in final_items)
        has_high_confidence = confidence in ("high", "medium")
        has_semantic = any(item.source_type in ("semantic", "chapter") for item in final_items)

        grounded = has_selection or (has_high_confidence and has_semantic)

        return RetrievalResult(
            items=final_items,
            grounded=grounded,
            matched_chunk_index=matched_chunk_index,
            matched_page=matched_page,
            confidence=confidence,
        )

    def _truncate_text(self, text: str, max_tokens: int) -> str:
        """Truncate text to approximate token limit."""
        max_words = int(max_tokens / self.TOKENS_PER_WORD)
        words = text.split()
        if len(words) <= max_words:
            return text
        return " ".join(words[:max_words]) + "..."

    def format_context_for_llm(self, result: RetrievalResult) -> str:
        """Format retrieval result into context string for LLM."""
        if not result.items:
            return "No relevant context found in the document."

        parts = ["<document_excerpt>"]
        for item in result.items:
            page_ref = f"pp. {item.page_start}-{item.page_end}" if item.page_start != item.page_end else f"p. {item.page_start}"
            heading = f" [Section: {item.section_heading}]" if item.section_heading else ""
            parts.append(f"[Source: {page_ref}{heading}]\n{item.text}")

        parts.append("</document_excerpt>")
        return "\n\n".join(parts)

    def format_sources_for_ui(self, result: RetrievalResult) -> List[Dict[str, Any]]:
        """Format sources for UI citation chips."""
        sources = []
        seen_pages = set()

        for item in result.items:
            for page in range(item.page_start, item.page_end + 1):
                if page not in seen_pages:
                    # Get a short excerpt
                    excerpt = item.text[:200] + "..." if len(item.text) > 200 else item.text
                    sources.append({
                        "page": page,
                        "excerpt": excerpt,
                    })
                    seen_pages.add(page)

        # Sort by page
        sources.sort(key=lambda x: x["page"])
        return sources


retriever = Retriever()