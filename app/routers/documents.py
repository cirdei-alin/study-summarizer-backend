from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Document, Summary
from app.schemas import (
    DocumentDetail,
    DocumentListItem,
    DocumentUpdate,
    SummaryOut,
    SummaryRequest,
)
from app.services import ai, storage, text_extraction

router = APIRouter(prefix="/api/documents", tags=["documents"])


def get_document_or_404(document_id: int, db: Session) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.get("", response_model=list[DocumentListItem])
def list_documents(db: Session = Depends(get_db)):
    return db.scalars(select(Document).order_by(Document.id)).all()


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: int, db: Session = Depends(get_db)):
    return get_document_or_404(document_id, db)


@router.delete("/{document_id}")
def delete_document(document_id: int, db: Session = Depends(get_db)):
    document = get_document_or_404(document_id, db)

    stored_name = document.stored_name
    db.delete(document)
    db.commit()

    if stored_name is not None:
        storage.delete_file(stored_name)

    return {"message": "Document deleted successfully"}


@router.patch("/{document_id}", response_model=DocumentDetail)
def update_document(
    document_id: int, document_in: DocumentUpdate, db: Session = Depends(get_db)
):
    document = get_document_or_404(document_id, db)

    if document_in.title is not None:
        document.title = document_in.title
    if document_in.file_type is not None:
        document.file_type = document_in.file_type

    db.commit()
    db.refresh(document)
    return document


@router.post("/upload", status_code=201)
def upload_document(
    title: str = Form(min_length=1, max_length=255),
    file: UploadFile = File(),
    db: Session = Depends(get_db),
):
    file_type = storage.get_file_type(file.filename)
    stored_name, size_bytes = storage.save_file(file, file_type)

    document = Document(
        title=title,
        file_type=file_type,
        original_filename=file.filename,
        stored_name=stored_name,
        size_bytes=size_bytes,
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    return {"message": "Document uploaded successfully", "id": document.id}


@router.get("/{document_id}/file")
def download_document_file(document_id: int, db: Session = Depends(get_db)):
    document = get_document_or_404(document_id, db)
    if document.stored_name is None:
        raise HTTPException(status_code=404, detail="This document has no file")

    file_path = storage.get_file_path(document.stored_name)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found on the server")

    return FileResponse(file_path, filename=document.original_filename)


@router.post("/{document_id}/summarize", response_model=SummaryOut)
def summarize_document(
    document_id: int, request: SummaryRequest, db: Session = Depends(get_db)
):
    document = get_document_or_404(document_id, db)
    if document.stored_name is None:
        raise HTTPException(status_code=400, detail="This document has no file")
    if request.summary_type not in ai.PROMPTS:
        raise HTTPException(status_code=422, detail="Unknown summary type")

    if document.extracted_text is None:
        file_path = storage.get_file_path(document.stored_name)
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File not found on the server")
        document.extracted_text = text_extraction.extract_text(
            file_path, document.file_type
        )

    if not document.extracted_text:
        raise HTTPException(
            status_code=422, detail="No text could be extracted from this document"
        )

    try:
        content = ai.summarize(document.extracted_text, request.summary_type)
    except ai.SummaryError:
        raise HTTPException(
            status_code=503, detail="The AI service is not available right now"
        )

    summary = next(
        (item for item in document.summaries if item.summary_type == request.summary_type),
        None,
    )
    if summary is None:
        summary = Summary(summary_type=request.summary_type, content=content)
        document.summaries.append(summary)
    else:
        summary.content = content
        summary.created_at = datetime.now(timezone.utc)

    document.status = "summarized"
    db.commit()
    db.refresh(summary)
    return summary
