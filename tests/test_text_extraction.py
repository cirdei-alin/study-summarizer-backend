from io import BytesIO

import pytest
from docx import Document as DocxDocument
from pypdf import PdfWriter

from app.services.text_extraction import ExtractionError, extract_text


def test_txt_utf8():
    content = "Rețele de calculatoare\nCursul 3".encode("utf-8")

    assert extract_text(content, "txt") == "Rețele de calculatoare\nCursul 3"


def test_txt_saved_as_unicode_in_notepad():
    content = "Curs de fizică".encode("utf-16")

    assert extract_text(content, "txt") == "Curs de fizică"


def test_txt_with_old_windows_encoding():
    content = "Curs în română".encode("cp1250")

    assert extract_text(content, "txt") == "Curs în română"


def test_nul_characters_are_removed():
    assert extract_text(b"abc\x00def", "txt") == "abcdef"


def test_docx_keeps_paragraphs_and_tables_in_order():
    document = DocxDocument()
    document.add_paragraph("Înainte de tabel")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "TCP"
    table.cell(0, 1).text = "sigur"
    document.add_paragraph("După tabel")
    buffer = BytesIO()
    document.save(buffer)

    text = extract_text(buffer.getvalue(), "docx")

    assert text == "Înainte de tabel\nTCP | sigur\nDupă tabel"


def test_pdf_without_text_returns_empty_text():
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    buffer = BytesIO()
    writer.write(buffer)

    assert extract_text(buffer.getvalue(), "pdf") == ""


@pytest.mark.parametrize("file_type", ["pdf", "docx"])
def test_broken_file_is_rejected(file_type):
    with pytest.raises(ExtractionError):
        extract_text(b"nu este un document adevarat", file_type)


def test_unknown_type_is_rejected():
    with pytest.raises(ExtractionError):
        extract_text(b"text", "jpg")
