import pytest
from docx import Document as DocxDocument

from app.services.text_extraction import extract_text


def test_extract_text_from_txt(tmp_path):
    file_path = tmp_path / "curs.txt"
    file_path.write_text("Rețele de calculatoare\nCursul 3", encoding="utf-8")

    assert extract_text(file_path, "txt") == "Rețele de calculatoare\nCursul 3"


def test_extract_text_from_docx(tmp_path):
    file_path = tmp_path / "curs.docx"
    document = DocxDocument()
    document.add_paragraph("Primul paragraf")
    document.add_paragraph("Al doilea paragraf")
    document.save(file_path)

    assert extract_text(file_path, "docx") == "Primul paragraf\nAl doilea paragraf"


def test_extract_text_rejects_unknown_type(tmp_path):
    with pytest.raises(ValueError):
        extract_text(tmp_path / "poza.jpg", "jpg")