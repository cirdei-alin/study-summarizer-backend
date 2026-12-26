from io import BytesIO

from docx import Document as DocxDocument
from docx.table import Table
from pypdf import PdfReader

from app.services.word_formulas import replace_formulas_with_text


class ExtractionError(Exception):
    pass


def extract_text(content: bytes, file_type: str) -> str:
    extractors = {"txt": extract_txt, "pdf": extract_pdf, "docx": extract_docx}

    try:
        text = extractors[file_type](content)
    except Exception as error:
        raise ExtractionError("The file could not be read") from error

    # PostgreSQL nu acceptă caracterul NUL în coloanele de text.
    return text.replace("\x00", "").strip()


def extract_txt(content: bytes) -> str:
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):
        return content.decode("utf-16")
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1250", errors="replace")


def extract_pdf(content: bytes) -> str:
    reader = PdfReader(BytesIO(content))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_docx(content: bytes) -> str:
    document = DocxDocument(BytesIO(content))
    replace_formulas_with_text(document)

    lines = []
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                lines.append(" | ".join(cell.text for cell in dict.fromkeys(row.cells)))
        else:
            lines.append(block.text)
    return "\n".join(lines)
