from datetime import datetime, timezone
from typing import Annotated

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
    Title,
)
from app.services import ai, generating, images, storage, text_extraction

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

    new_text = document_in.extracted_text
    if new_text is not None and new_text != document.extracted_text:
        document.extracted_text = new_text
        document.text_updated_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(document)
    return document


@router.post("/upload", status_code=201)
def upload_document(
    title: Annotated[Title, Form()],
    file: UploadFile = File(),
    db: Session = Depends(get_db),
):
    file_type = storage.get_file_type(file.filename)
    content = storage.read_file(file)

    try:
        if file_type in storage.IMAGE_TYPES:
            text = ai.read_image(images.prepare_image(content))
        else:
            text = text_extraction.extract_text(content, file_type)
    except text_extraction.ExtractionError:
        raise HTTPException(status_code=422, detail="The file could not be read")
    except ai.AIError:
        raise HTTPException(
            status_code=503, detail="The AI service is not available right now"
        )
    if not text:
        raise HTTPException(
            status_code=422, detail="No text could be extracted from this document"
        )

    document = Document(
        title=title,
        file_type=file_type,
        original_filename=file.filename[-255:],
        stored_name=storage.save_file(content, file_type),
        size_bytes=len(content),
        extracted_text=text,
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

    if not document.extracted_text:
        raise HTTPException(
            status_code=422, detail="No text could be extracted from this document"
        )

    if not generating.start(document_id, request.summary_type):
        raise HTTPException(
            status_code=409, detail="This summary is already being generated"
        )
    try:
        return generate_summary(document, request.summary_type, db)
    finally:
        generating.finish(document_id, request.summary_type)


def generate_summary(document: Document, summary_type: str, db: Session) -> Summary:
    document_id = document.id
    text = document.extracted_text
    started_at = datetime.now(timezone.utc)
    db.commit()  # eliberează conexiunea cât timp lucrează AI-ul

    try:
        content = ai.summarize(text, summary_type)
    except ai.AIError:
        raise HTTPException(
            status_code=503, detail="The AI service is not available right now"
        )

    document = get_document_or_404(document_id, db)
    summary = next(
        (item for item in document.summaries if item.summary_type == summary_type),
        None,
    )
    if summary is None:
        summary = Summary(
            summary_type=summary_type, content=content, created_at=started_at
        )
        document.summaries.append(summary)
    else:
        summary.content = content
        summary.created_at = started_at

    document.status = "summarized"
    db.commit()
    db.refresh(summary)
    return summary
