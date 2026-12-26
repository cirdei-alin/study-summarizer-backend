from io import BytesIO

import pytest
from docx import Document as DocxDocument
from docx.oxml import parse_xml

from app.services.text_extraction import extract_text

NAMESPACE = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'


def t(text):
    return f"<m:r><m:t>{text}</m:t></m:r>"


FRACTION = f"<m:f><m:num>{t('U')}</m:num><m:den>{t('R')}</m:den></m:f>"
POWER = f"<m:sSup><m:e>{t('c')}</m:e><m:sup>{t('2')}</m:sup></m:sSup>"
VECTOR = f'<m:acc><m:accPr><m:chr m:val="\u20d7"/></m:accPr><m:e>{t("F")}</m:e></m:acc>'
MATRIX = (
    f"<m:m><m:mr><m:e>{t('1')}</m:e><m:e>{t('2')}</m:e></m:mr>"
    f"<m:mr><m:e>{t('3')}</m:e><m:e>{t('4')}</m:e></m:mr></m:m>"
)
UNKNOWN = f"<m:borderBox><m:e>{t('x=1')}</m:e></m:borderBox>"


def read_document(document):
    buffer = BytesIO()
    document.save(buffer)
    return extract_text(buffer.getvalue(), "docx")


def add_formula(paragraph, xml):
    paragraph._p.append(parse_xml(f"<m:oMath {NAMESPACE}>{xml}</m:oMath>"))


@pytest.mark.parametrize(
    "xml, expected",
    [
        (FRACTION, r"\frac{U}{R}"),
        (POWER, "{c}^{2}"),
        (VECTOR, r"\vec{F}"),
        (MATRIX, r"\begin{matrix}1 & 2 \\ 3 & 4\end{matrix}"),
        (t("50%"), r"50\%"),
        (UNKNOWN, "x=1"),
    ],
)
def test_formula_becomes_latex(xml, expected):
    document = DocxDocument()
    add_formula(document.add_paragraph(), xml)

    assert read_document(document) == f"$${expected}$$"


def test_formula_stays_in_its_place_in_the_sentence():
    document = DocxDocument()
    paragraph = document.add_paragraph("Curentul este ")
    add_formula(paragraph, FRACTION)
    paragraph.add_run(" amperi.")

    assert read_document(document) == r"Curentul este $$\frac{U}{R}$$ amperi."


def test_formula_alone_on_a_line():
    document = DocxDocument()
    paragraph = document.add_paragraph()
    paragraph._p.append(
        parse_xml(
            f"<m:oMathPara {NAMESPACE}><m:oMath>{POWER}</m:oMath></m:oMathPara>"
        )
    )

    assert read_document(document) == "$${c}^{2}$$"


def test_formula_inside_a_table():
    document = DocxDocument()
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Curent"
    add_formula(table.cell(0, 1).paragraphs[0], FRACTION)

    assert read_document(document) == r"Curent | $$\frac{U}{R}$$"
