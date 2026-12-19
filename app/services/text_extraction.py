from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader


def extract_text(file_path: Path, file_type: str) -> str:
    if file_type == "txt":
        text = file_path.read_text(encoding="utf-8", errors="replace")
    elif file_type == "pdf":
        reader = PdfReader(file_path)
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    elif file_type == "docx":
        document = DocxDocument(file_path)
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    else:
        raise ValueError(f"Unsupported file type: {file_type}")

    return text.strip()