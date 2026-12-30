# Architecture Decisions

This document records key architectural decisions made during development.

## 1. Why ChromaDB for Vector Storage?

**Decision**: Use ChromaDB as the vector database.

**Rationale**:
- Pure Python, no external service dependencies
- Persistent local storage with simple file-based persistence
- Built-in filtering by metadata (critical for document_id and page range filtering)
- HNSW index for fast approximate nearest neighbor search
- Lightweight enough for local development
- Compatible with sentence-transformers embeddings out of the box

**Alternatives Considered**:
- FAISS: Requires separate index management, no metadata filtering
- Pinecone/Weaviate: External services, overkill for local-first app
- pgvector: Requires PostgreSQL, adds operational complexity

## 2. Why Three-Tier Selection Matching?

**Decision**: Implement selection matching with three fallback strategies:
1. Exact normalized substring match on stated page
2. Fuzzy match (rapidfuzz) on page and adjacent pages
3. Semantic search with page proximity preference

**Rationale**:
- PDF text extraction is imperfect: hyphenation, ligatures, multi-column layouts, whitespace variations
- Browser selection text often differs from extracted text
- Tier 1 handles clean selections (high confidence)
- Tier 2 handles OCR artifacts, minor OCR errors, line breaks (medium confidence)
- Tier 3 handles completely garbled selections or cross-page selections (low confidence)
- Each tier provides confidence signal for honest "not in your material" handling

**Confidence Thresholds**:
- Exact match: 100% (substring after normalization)
- Fuzzy: rapidfuzz partial_ratio ≥ 85
- Semantic: cosine similarity ≥ RETRIEVAL_MIN_SCORE (default 0.3)

## 3. Why Scoped Retrieval?

**Decision**: Support three retrieval scopes (selection, chapter, document) with different context building strategies.

**Rationale**:
- **Selection**: Student wants explanation of specific passage → prioritize that passage + immediate context
- **Chapter**: Student wants broader concept understanding → include all chunks with same section heading
- **Document**: Student asks general question → semantic search across entire doc + conversation history
- Different scopes need different context packing strategies for optimal token usage

## 4. Why Manual SSE Parsing on Frontend?

**Decision**: Use `fetch` + `ReadableStream` + manual SSE parsing instead of `EventSource`.

**Rationale**:
- `EventSource` only supports GET requests
- Chat requests need POST with JSON body (selection text, question, scope, etc.)
- Manual parsing gives full control over reconnection, abort, and error handling
- Works with streaming responses from FastAPI

## 5. Why SQLite + SQLAlchemy 2.x?

**Decision**: Use SQLite with SQLAlchemy 2.x for relational data.

**Rationale**:
- Zero-configuration, file-based, perfect for local-first app
- SQLAlchemy 2.x has modern async support and improved typing
- WAL mode enables concurrent reads during writes
- Sufficient for single-user local workloads
- Easy to migrate to PostgreSQL if needed later

## 6. Why PyMuPDF (fitz) for PDF Processing?

**Decision**: Use PyMuPDF for text extraction, page rendering metadata, and search.

**Rationale**:
- Fast, mature, well-maintained
- Extracts text with position information (for highlight anchoring)
- Supports `get_text("dict")` for font metadata (heading detection)
- Built-in `search_for()` for text search with bounding boxes
- Handles most PDF formats reliably
- Pure Python wheel available on all platforms

## 7. Why sentence-transformers (all-MiniLM-L6-v2)?

**Decision**: Use `all-MiniLM-L6-v2` as default embedding model.

**Rationale**:
- 384 dimensions, fast inference (~5ms on CPU)
- Good quality for semantic search on academic text
- Small model size (~90MB)
- No GPU required
- Configurable via environment variable for larger models

## 8. Why OpenAI-Compatible LLM Interface?

**Decision**: Implement LLM provider using OpenAI-compatible chat completions API.

**Rationale**:
- Works with OpenAI, Azure OpenAI, Gemini (OpenAI-compatible endpoint), Ollama, vLLM, LM Studio
- Single implementation covers all major local and cloud providers
- No vendor lock-in
- Streaming support built into the API standard

## 9. Why Aurora Glass Design System?

**Decision**: Custom CSS design system with glass morphism, deep navy base, cyan/violet accents.

**Rationale**:
- Immersive, focused reading environment
- Glass surfaces on controls/panels only (never on PDF canvas/text layer)
- High contrast for accessibility (WCAG AA)
- CSS custom properties for easy theming
- No component library dependencies to fight
- Respects `prefers-reduced-motion`

## 10. Why PDF.js for Frontend Rendering?

**Decision**: Use PDF.js (pdfjs-dist) for PDF rendering with text layer.

**Rationale**:
- Industry standard, Mozilla-maintained
- Text layer enables selection, search, highlight anchoring
- Worker-based rendering doesn't block main thread
- Lazy page rendering via IntersectionObserver for large PDFs
- No backend rendering needed

## 11. Chunking Strategy

**Decision**: Split on paragraph boundaries first, fallback to sentences, ~400-700 tokens, ~1 sentence overlap.

**Rationale**:
- Paragraphs preserve semantic coherence
- Sentence fallback prevents oversized chunks from single large paragraphs
- Overlap maintains context continuity across chunk boundaries
- Token estimate (words × 1.3) avoids tokenizer dependency
- Provenance tracking (page_start, page_end, section_heading) enables scoped retrieval

## 12. Honest "Not in Your Material" Handling

**Decision**: Return `grounded: false` when no relevant context found; LLM prompted to explicitly label general knowledge.

**Rationale**:
- Core product principle: context matters more than generic AI answers
- Students need to trust what comes from their material vs. hallucination
- `grounded` flag drives UI indicator (amber notice)
- System prompt enforces explicit labeling of non-document knowledge

## 13. Single-User Local App (No Auth)

**Decision**: No authentication in V1; single-user local application.

**Rationale**:
- Reduces V1 scope significantly
- Local-first philosophy: your documents never leave your machine
- Clean extension point for future multi-user/cloud versions
- Simplifies development and testing

## 14. Background Task Indexing

**Decision**: Run chunking, embedding, and indexing in FastAPI background tasks after upload.

**Rationale**:
- Upload returns immediately with `processing` status
- UI polls or uses WebSocket for status updates (future)
- Large PDFs can take 30+ seconds to process
- Non-blocking upload improves perceived performance

## 15. Highlight Anchoring Strategy

**Decision**: Store normalized highlight text + page + approximate rects; re-anchor on render by text matching.

**Rationale**:
- PDF text layer positions can shift slightly between renders
- Text-based re-anchoring is more robust than coordinate-only
- Fallback to page-level marker if text matching fails
- Normalized text matching handles minor extraction differences