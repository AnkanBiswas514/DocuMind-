"""Document routes for upload, listing, and management."""
import os
from pathlib import Path
from uuid import uuid4
from typing import List

from fastapi import APIRouter, UploadFile, File, HTTPException, Depends, BackgroundTasks, Response
from fastapi.responses import StreamingResponse, FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db, get_db_context
from app.models import Document, DocumentStatus, Page
from app.schemas import (
    DocumentResponse,
    DocumentListResponse,
    DocumentUploadResponse,
    DocumentUploadResult,
    PageResponse,
    ProgressUpdate,
    ProgressResponse,
    SearchResponse,
    SearchHit,
)
from app.services.pdf_processor import pdf_processor
from app.services.chunker import chunker
from app.services.embeddings import embedding_service
from app.services.vector_store import vector_store

router = APIRouter()


def validate_pdf(file: UploadFile) -> tuple[bool, str]:
    """Validate PDF file by extension and magic bytes using PyMuPDF."""
    # Check extension
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        return False, "File must have .pdf extension"

    # Check magic bytes (first 5 bytes should be %PDF-)
    file.file.seek(0)
    header = file.file.read(5)
    file.file.seek(0)

    if header != b"%PDF-":
        return False, "File is not a valid PDF (invalid magic bytes)"

    return True, ""


@router.post("/documents", response_model=DocumentUploadResponse)
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    """Upload one or more PDF documents."""
    results = []

    for file in files:
        # Validate file
        valid, error = validate_pdf(file)
        if not valid:
            results.append(DocumentUploadResult(
                filename=file.filename or "unknown",
                success=False,
                error=error,
            ))
            continue

        # Check file size
        file.file.seek(0, os.SEEK_END)
        size = file.file.tell()
        file.file.seek(0)

        if size > settings.max_upload_bytes:
            results.append(DocumentUploadResult(
                filename=file.filename,
                success=False,
                error=f"File exceeds maximum size of {settings.max_upload_mb}MB",
            ))
            continue

        # Generate document ID and save file
        doc_id = str(uuid4())
        file_path = settings.upload_dir / f"{doc_id}.pdf"

        try:
            content = await file.read()
            file_path.write_bytes(content)
        except Exception as e:
            results.append(DocumentUploadResult(
                filename=file.filename,
                success=False,
                error=f"Failed to save file: {str(e)}",
            ))
            continue

        # Process PDF in background
        background_tasks.add_task(process_document, doc_id, file_path, file.filename, db)

        results.append(DocumentUploadResult(
            id=doc_id,
            filename=file.filename,
            success=True,
            page_count=None,  # Will be updated after processing
        ))

    return DocumentUploadResponse(results=results)


def process_document(doc_id: str, file_path: Path, filename: str, db: Session):
    """Background task to process PDF: extract text, chunk, embed, index."""
    from app.database import SessionLocal
    import logging

    logger = logging.getLogger(__name__)
    session = SessionLocal()
    try:
        logger.info(f"Starting processing for document {doc_id}")

        # Extract text and metadata
        pages_data, page_count, has_text_layer_count = pdf_processor.extract_text(file_path)
        logger.info(f"Extracted {page_count} pages, {has_text_layer_count} with text layer")

        # Create document record
        doc = Document(
            id=doc_id,
            title=Path(filename).stem,
            filename=filename,
            page_count=page_count,
            status=DocumentStatus.PROCESSING,
            has_text_layer_ratio=has_text_layer_count / page_count if page_count > 0 else 0.0,
        )
        session.add(doc)

        # Create page records
        for page_data in pages_data:
            page = Page(
                document_id=doc_id,
                page_number=page_data["page_number"],
                text=page_data["text"],
                has_text_layer=page_data["has_text_layer"],
                char_count=page_data["char_count"],
            )
            session.add(page)

        session.commit()
        logger.info("Committed document and pages")

        # Chunk the document
        chunks = chunker.chunk_document(doc_id, pages_data, session)
        logger.info(f"Created {len(chunks)} chunks")

        # Generate embeddings and store in vector DB
        if chunks:
            texts = [chunk["text"] for chunk in chunks]
            logger.info("Generating embeddings...")
            embeddings = embedding_service.embed_batch(texts)
            logger.info(f"Generated {len(embeddings)} embeddings")

            # Prepare metadata for vector store
            metadatas = []
            ids = []
            for i, chunk in enumerate(chunks):
                chunk_id = f"{doc_id}:{i}"
                ids.append(chunk_id)
                # ChromaDB requires metadata values to be str, int, float, or bool (not None)
                section_heading = chunk.get("section_heading")
                if section_heading is None:
                    section_heading = ""
                metadatas.append({
                    "document_id": doc_id,
                    "page_start": chunk["page_start"],
                    "page_end": chunk["page_end"],
                    "section_heading": section_heading,
                })

            logger.info("Adding to vector store...")
            vector_store.add(ids=ids, embeddings=embeddings, metadatas=metadatas, documents=texts)
            logger.info("Added to vector store")

        # Update document status to ready
        doc.status = DocumentStatus.READY
        session.commit()
        logger.info(f"Document {doc_id} status set to READY")

    except Exception as e:
        logger.exception(f"Error processing document {doc_id}: {e}")
        # Mark document as failed
        doc = session.query(Document).filter(Document.id == doc_id).first()
        if doc:
            doc.status = DocumentStatus.FAILED
            session.commit()
        # Clean up file on failure
        if file_path.exists():
            file_path.unlink()
    finally:
        session.close()


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents(db: Session = Depends(get_db)):
    """List all documents with metadata."""
    documents = db.query(Document).order_by(Document.created_at.desc()).all()
    return DocumentListResponse(documents=documents)


@router.get("/documents/{doc_id}", response_model=DocumentResponse)
async def get_document(doc_id: str, db: Session = Depends(get_db)):
    """Get document by ID."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str, db: Session = Depends(get_db)):
    """Delete document, its file, pages, chunks, highlights, conversations, and vectors."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete vectors from ChromaDB
    vector_store.delete_by_document(doc_id)

    # Delete file
    file_path = settings.upload_dir / f"{doc_id}.pdf"
    if file_path.exists():
        file_path.unlink()

    # Delete from database (cascades to pages, chunks, highlights, conversations)
    db.delete(doc)
    db.commit()

    return {"success": True}


@router.get("/documents/{doc_id}/file")
async def get_document_file(doc_id: str, db: Session = Depends(get_db)):
    """Stream PDF file for PDF.js viewer."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    file_path = settings.upload_dir / f"{doc_id}.pdf"
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="PDF file not found")

    return FileResponse(
        file_path,
        media_type="application/pdf",
        filename=doc.filename,
    )


@router.get("/documents/{doc_id}/pages/{page_number}", response_model=PageResponse)
async def get_page(doc_id: str, page_number: int, db: Session = Depends(get_db)):
    """Get page text by page number."""
    page = db.query(Page).filter(
        Page.document_id == doc_id,
        Page.page_number == page_number
    ).first()
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    return page


@router.put("/documents/{doc_id}/progress", response_model=ProgressResponse)
async def update_progress(doc_id: str, progress: ProgressUpdate, db: Session = Depends(get_db)):
    """Update reading progress for a document."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    from datetime import datetime
    doc.last_read_page = progress.page
    doc.last_opened_at = datetime.utcnow()
    db.commit()

    return ProgressResponse(last_read_page=doc.last_read_page, last_opened_at=doc.last_opened_at)


@router.get("/documents/{doc_id}/search", response_model=SearchResponse)
async def search_document(doc_id: str, q: str, db: Session = Depends(get_db)):
    """Search within a document using page text."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if not q.strip():
        return SearchResponse(hits=[])

    # Search in page text
    pages = db.query(Page).filter(
        Page.document_id == doc_id,
        Page.text.ilike(f"%{q}%")
    ).order_by(Page.page_number).all()

    hits = []
    for page in pages:
        # Find context around match
        text = page.text
        idx = text.lower().find(q.lower())
        if idx >= 0:
            start = max(0, idx - 100)
            end = min(len(text), idx + len(q) + 100)
            snippet = text[start:end].strip()
            if start > 0:
                snippet = "..." + snippet
            if end < len(text):
                snippet = snippet + "..."
            hits.append(SearchHit(page=page.page_number, snippet=snippet))

    return SearchResponse(hits=hits)