"""Highlights routes for managing user highlights and notes."""
from uuid import uuid4
from typing import List

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Document, Highlight, HighlightColor
from app.schemas import HighlightCreate, HighlightUpdate, HighlightResponse

router = APIRouter()


@router.post("/documents/{doc_id}/highlights", response_model=HighlightResponse)
async def create_highlight(doc_id: str, highlight: HighlightCreate, db: Session = Depends(get_db)):
    """Create a new highlight."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if highlight.page < 1 or highlight.page > doc.page_count:
        raise HTTPException(status_code=400, detail="Invalid page number")

    new_highlight = Highlight(
        id=str(uuid4()),
        document_id=doc_id,
        page=highlight.page,
        text=highlight.text,
        color=highlight.color,
        note=highlight.note,
        anchor=highlight.anchor,
    )
    db.add(new_highlight)
    db.commit()
    db.refresh(new_highlight)

    return new_highlight


@router.get("/documents/{doc_id}/highlights", response_model=List[HighlightResponse])
async def list_highlights(doc_id: str, db: Session = Depends(get_db)):
    """List all highlights for a document."""
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    highlights = db.query(Highlight).filter(
        Highlight.document_id == doc_id
    ).order_by(Highlight.page, Highlight.created_at).all()

    return highlights


@router.get("/highlights/{highlight_id}", response_model=HighlightResponse)
async def get_highlight(highlight_id: str, db: Session = Depends(get_db)):
    """Get a specific highlight."""
    highlight = db.query(Highlight).filter(Highlight.id == highlight_id).first()
    if not highlight:
        raise HTTPException(status_code=404, detail="Highlight not found")
    return highlight


@router.patch("/highlights/{highlight_id}", response_model=HighlightResponse)
async def update_highlight(highlight_id: str, update: HighlightUpdate, db: Session = Depends(get_db)):
    """Update a highlight (color or note)."""
    highlight = db.query(Highlight).filter(Highlight.id == highlight_id).first()
    if not highlight:
        raise HTTPException(status_code=404, detail="Highlight not found")

    if update.color is not None:
        highlight.color = update.color
    if update.note is not None:
        highlight.note = update.note

    db.commit()
    db.refresh(highlight)

    return highlight


@router.delete("/highlights/{highlight_id}")
async def delete_highlight(highlight_id: str, db: Session = Depends(get_db)):
    """Delete a highlight."""
    highlight = db.query(Highlight).filter(Highlight.id == highlight_id).first()
    if not highlight:
        raise HTTPException(status_code=404, detail="Highlight not found")

    db.delete(highlight)
    db.commit()

    return {"success": True}