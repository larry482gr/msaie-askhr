"""PDF path: render the fixture policy to a real PDF (reportlab), then load it with pypdf and parse it.

Skipped when reportlab is not installed (it is a test-only convenience, not a runtime dependency).
tests/test_real_policies.py covers the real PDFs in hr_policies/.
"""
import re

import pytest

pytest.importorskip("reportlab")
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402

from rag.loaders import DocumentLoadError, load_pages  # noqa: E402
from rag.parsing import parse_policy  # noqa: E402


def _render(text_pages, path):
    c = canvas.Canvas(str(path), pagesize=A4)
    for lines in text_pages:
        y = 800
        for ln in lines:
            c.setFont("Helvetica", 10)
            c.drawString(50, y, ln)
            y -= 14
        c.showPage()
    c.save()


def _pages_of(text):
    parts = re.split(r"(?m)^(?=ACME TEST / .*POL-\d{3} \| \d+$)", text)
    return [p.strip().split("\n") for p in parts if p.strip()]


def test_pdf_pages_load_and_parse_like_the_markdown_source(tmp_path, sample_path, sample_doc):
    pdf = tmp_path / "POL-900_Sample_Leave.pdf"
    _render(_pages_of(sample_path.read_text()), pdf)

    pages = load_pages(pdf)
    assert len(pages) == 2
    doc = parse_policy(pages, pdf.name)

    assert doc.document_id == "POL-900" and doc.title == "Sample Leave Policy" and doc.version == "2.1"
    assert [s.section_id for s in doc.sections] == [s.section_id for s in sample_doc.sections]
    assert {s.section_id: s.body for s in doc.sections} == {s.section_id: s.body for s in sample_doc.sections}
    assert {s.section_id: s.page for s in doc.sections} == {s.section_id: s.page for s in sample_doc.sections}


def test_split_left_right_header_in_a_real_pdf_does_not_leak(tmp_path, sample_path, sample_doc):
    """Header drawn as left text + right-aligned marker on one baseline (a common PDF layout)."""
    pdf = tmp_path / "POL-900_Sample_Leave.pdf"
    c = canvas.Canvas(str(pdf), pagesize=A4)
    for lines in _pages_of(sample_path.read_text()):
        y = 800
        left, right = lines[0].rsplit(" POL-", 1)
        c.setFont("Helvetica", 8)
        c.drawString(50, y, left)
        c.drawRightString(545, y, "POL-" + right)
        y -= 14
        for ln in lines[1:]:
            c.setFont("Helvetica", 10)
            c.drawString(50, y, ln)
            y -= 14
        c.showPage()
    c.save()

    doc = parse_policy(load_pages(pdf), pdf.name)
    assert {s.section_id: s.body for s in doc.sections} == {s.section_id: s.body for s in sample_doc.sections}
    assert all("Synthetic fixture policy" not in s.body for s in doc.sections)


def test_garbage_with_a_pdf_extension_is_a_load_error(tmp_path):
    bad = tmp_path / "POL-901_Bad.pdf"
    bad.write_bytes(b"not really a pdf")
    with pytest.raises(DocumentLoadError):
        load_pages(bad)


def test_blank_pdf_is_a_load_error(tmp_path):
    blank = tmp_path / "POL-902_Blank.pdf"
    _render([[""]], blank)
    with pytest.raises(DocumentLoadError, match="no extractable text"):
        load_pages(blank)
