"""PDF text extraction and processing using PyMuPDF."""
import fitz  # pymupdf
from pathlib import Path
from typing import List, Dict, Any


class PDFProcessor:
    """Process PDF files to extract text per page with metadata."""

    MIN_TEXT_CHARS = 20  # Minimum characters to consider a page as having a text layer

    def extract_text(self, file_path: Path) -> tuple[List[Dict[str, Any]], int, int]:
        """
        Extract text from PDF file.

        Returns:
            Tuple of (pages_data, page_count, has_text_layer_count)
            pages_data: List of dicts with page_number, text, has_text_layer, char_count
        """
        doc = fitz.open(file_path)
        pages_data = []
        has_text_layer_count = 0

        try:
            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text("text")
                char_count = len(text)
                has_text_layer = char_count >= self.MIN_TEXT_CHARS

                if has_text_layer:
                    has_text_layer_count += 1

                pages_data.append({
                    "page_number": page_num + 1,  # 1-indexed
                    "text": text,
                    "has_text_layer": has_text_layer,
                    "char_count": char_count,
                })

            page_count = len(doc)
            return pages_data, page_count, has_text_layer_count

        finally:
            doc.close()

    def get_page_text_dict(self, file_path: Path, page_number: int) -> Dict[str, Any]:
        """Get detailed text information for a specific page including font info for heading detection."""
        doc = fitz.open(file_path)
        try:
            page = doc[page_number - 1]  # Convert to 0-indexed
            text_dict = page.get_text("dict")
            return text_dict
        finally:
            doc.close()

    def search_page(self, file_path: Path, page_number: int, query: str) -> List[Dict[str, Any]]:
        """Search for text on a specific page and return match locations."""
        doc = fitz.open(file_path)
        try:
            page = doc[page_number - 1]
            matches = page.search_for(query)
            return [{"x0": m.x0, "y0": m.y0, "x1": m.x1, "y1": m.y1} for m in matches]
        finally:
            doc.close()


pdf_processor = PDFProcessor()