"""Text chunking with provenance tracking."""
import re
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session

from app.models import Chunk, Document
from app.services.pdf_processor import pdf_processor
from app.config import settings


class Chunker:
    """Split documents into chunks with provenance."""

    # Token estimation: words * 1.3
    TOKENS_PER_WORD = 1.3
    TARGET_TOKENS_MIN = 400
    TARGET_TOKENS_MAX = 700
    OVERLAP_SENTENCES = 1

    def estimate_tokens(self, text: str) -> int:
        """Estimate token count from word count."""
        words = len(text.split())
        return int(words * self.TOKENS_PER_WORD)

    def split_into_sentences(self, text: str) -> List[str]:
        """Split text into sentences."""
        # Simple sentence splitting - can be improved with nltk/spacy if needed
        sentences = re.split(r'(?<=[.!?])\s+', text)
        return [s.strip() for s in sentences if s.strip()]

    def split_into_paragraphs(self, text: str) -> List[str]:
        """Split text into paragraphs."""
        paragraphs = re.split(r'\n\s*\n', text)
        return [p.strip() for p in paragraphs if p.strip()]

    def detect_headings(self, text_dict: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Detect headings from PyMuPDF text dict using font size and bold flags."""
        headings = []
        if "blocks" not in text_dict:
            return headings

        for block in text_dict["blocks"]:
            if "lines" not in block:
                continue
            for line in block["lines"]:
                if "spans" not in line:
                    continue
                for span in line["spans"]:
                    text = span.get("text", "").strip()
                    if not text:
                        continue
                    # Heuristic: larger font size and/or bold
                    font_size = span.get("size", 0)
                    flags = span.get("flags", 0)
                    is_bold = bool(flags & 2**4)  # Bold flag
                    # Consider as heading if font size > 14 or bold with size > 12
                    if (font_size > 14) or (is_bold and font_size > 12):
                        headings.append({
                            "text": text,
                            "font_size": font_size,
                            "is_bold": is_bold,
                            "bbox": span.get("bbox", [0, 0, 0, 0]),
                        })
        return headings

    def find_section_heading(self, headings: List[Dict], page_num: int, y_position: float) -> Optional[str]:
        """Find the nearest heading before the given position."""
        # Find headings on the same page or previous pages that are above the current position
        candidates = [h for h in headings if h["bbox"][1] < y_position]
        if candidates:
            # Return the closest one (largest y that's still less than position)
            closest = max(candidates, key=lambda h: h["bbox"][1])
            return closest["text"]
        return None

    def chunk_document(self, document_id: str, pages_data: List[Dict[str, Any]], db: Session) -> List[Dict[str, Any]]:
        """
        Chunk a document and save to database.
        Returns list of chunk dicts for embedding.
        """
        # Get document for heading detection
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            return []

        # Collect all headings from all pages
        all_headings = []
        for page_data in pages_data:
            if page_data["has_text_layer"]:
                try:
                    text_dict = pdf_processor.get_page_text_dict(
                        settings.upload_dir / f"{document_id}.pdf",
                        page_data["page_number"]
                    )
                    headings = self.detect_headings(text_dict)
                    for h in headings:
                        h["page"] = page_data["page_number"]
                    all_headings.extend(headings)
                except Exception:
                    pass

        chunks = []
        chunk_index = 0
        prev_chunk_id = None

        for page_data in pages_data:
            if not page_data["has_text_layer"]:
                continue

            text = page_data["text"]
            page_num = page_data["page_number"]

            # Split into paragraphs first
            paragraphs = self.split_into_paragraphs(text)

            current_chunk_text = ""
            current_chunk_pages = {page_num}
            current_section_heading = None

            for para in paragraphs:
                para_tokens = self.estimate_tokens(para)

                # If paragraph itself is too large, split by sentences
                if para_tokens > self.TARGET_TOKENS_MAX:
                    sentences = self.split_into_sentences(para)
                    for sent in sentences:
                        sent_tokens = self.estimate_tokens(sent)
                        if self.estimate_tokens(current_chunk_text) + sent_tokens > self.TARGET_TOKENS_MAX and current_chunk_text:
                            # Save current chunk
                            chunk_data = self._create_chunk(
                                document_id, chunk_index, current_chunk_text,
                                current_chunk_pages, current_section_heading, prev_chunk_id, db
                            )
                            chunks.append(chunk_data)
                            prev_chunk_id = chunk_data["id"]
                            chunk_index += 1
                            current_chunk_text = ""
                            current_chunk_pages = {page_num}

                        current_chunk_text += (" " if current_chunk_text else "") + sent
                else:
                    # Check if adding paragraph exceeds max
                    if self.estimate_tokens(current_chunk_text) + para_tokens > self.TARGET_TOKENS_MAX and current_chunk_text:
                        # Save current chunk
                        chunk_data = self._create_chunk(
                            document_id, chunk_index, current_chunk_text,
                            current_chunk_pages, current_section_heading, prev_chunk_id, db
                        )
                        chunks.append(chunk_data)
                        prev_chunk_id = chunk_data["id"]
                        chunk_index += 1
                        current_chunk_text = ""
                        current_chunk_pages = {page_num}

                    current_chunk_text += ("\n\n" if current_chunk_text else "") + para
                    current_chunk_pages.add(page_num)

                    # Update section heading if we find one in this paragraph
                    # (simplified - in practice would check position)
                    for h in all_headings:
                        if h["page"] == page_num and h["text"] in para:
                            current_section_heading = h["text"]
                            break

            # Don't forget the last chunk for this page
            if current_chunk_text:
                chunk_data = self._create_chunk(
                    document_id, chunk_index, current_chunk_text,
                    current_chunk_pages, current_section_heading, prev_chunk_id, db
                )
                chunks.append(chunk_data)
                prev_chunk_id = chunk_data["id"]
                chunk_index += 1
                current_chunk_text = ""
                current_chunk_pages = set()

        # Add overlap: append last sentence of previous chunk to next chunk
        self._add_overlap(chunks, db)

        return chunks

    def _create_chunk(
        self,
        document_id: str,
        chunk_index: int,
        text: str,
        pages: set,
        section_heading: Optional[str],
        prev_chunk_id: Optional[str],
        db: Session
    ) -> Dict[str, Any]:
        """Create a chunk record in database and return chunk data."""
        page_start = min(pages)
        page_end = max(pages)
        chunk_id = f"{document_id}:{chunk_index}"
        token_count = self.estimate_tokens(text)

        chunk = Chunk(
            id=chunk_id,
            document_id=document_id,
            chunk_index=chunk_index,
            page_start=page_start,
            page_end=page_end,
            section_heading=section_heading,
            text=text,
            token_count=token_count,
            prev_chunk_id=prev_chunk_id,
        )
        db.add(chunk)
        db.flush()

        return {
            "id": chunk_id,
            "document_id": document_id,
            "chunk_index": chunk_index,
            "page_start": page_start,
            "page_end": page_end,
            "section_heading": section_heading,
            "text": text,
            "token_count": token_count,
        }

    def _add_overlap(self, chunks: List[Dict[str, Any]], db: Session):
        """Add overlap between adjacent chunks (last sentence of prev to next)."""
        for i in range(1, len(chunks)):
            prev_text = chunks[i - 1]["text"]
            curr_text = chunks[i]["text"]

            prev_sentences = self.split_into_sentences(prev_text)
            if prev_sentences:
                overlap = prev_sentences[-self.OVERLAP_SENTENCES:]
                overlap_text = " ".join(overlap)
                new_text = overlap_text + "\n\n" + curr_text

                # Update chunk in database
                chunk_id = chunks[i]["id"]
                chunk = db.query(Chunk).filter(Chunk.id == chunk_id).first()
                if chunk:
                    chunk.text = new_text
                    chunk.token_count = self.estimate_tokens(new_text)

                chunks[i]["text"] = new_text
                chunks[i]["token_count"] = self.estimate_tokens(new_text)


chunker = Chunker()