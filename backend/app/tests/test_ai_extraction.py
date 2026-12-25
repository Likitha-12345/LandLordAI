"""Unit tests for PDF, DOCX, and OCR extraction modules."""

from __future__ import annotations

import io
from unittest.mock import patch

import pytest

from app.ai.extraction import (
    DOCX_MIME,
    PDF_MIME,
    DocumentExtractionError,
    OCRExtractionError,
    extract_document,
    extract_docx_pages,
    extract_pdf,
    extract_pdf_pages,
    is_scanned_page_text,
    ocr_image_bytes,
    split_marked_text_to_pages,
)

fitz = pytest.importorskip("fitz")
docx_mod = pytest.importorskip("docx")


def _make_multipage_pdf(pages_text: list[str]) -> bytes:
    doc = fitz.open()
    for content in pages_text:
        page = doc.new_page()
        if content:
            page.insert_text((72, 72), content)
    data = doc.tobytes()
    doc.close()
    return data


def _make_docx_with_table() -> bytes:
    document = docx_mod.Document()
    document.add_heading("Residential Lease Agreement", level=1)
    document.add_paragraph("Tenant agrees to pay monthly rent on the 1st of each month.")
    table = document.add_table(rows=2, cols=2)
    table.rows[0].cells[0].text = "Item"
    table.rows[0].cells[1].text = "Amount"
    table.rows[1].cells[0].text = "Monthly Rent"
    table.rows[1].cells[1].text = "INR 25,000"
    document.add_page_break()
    document.add_paragraph("Section 2: Termination requires 30 days written notice.")
    buf = io.BytesIO()
    document.save(buf)
    return buf.getvalue()


def test_pdf_extraction_preserves_pages():
    pdf_bytes = _make_multipage_pdf(
        [
            "Section 1: Residential Lease between Alice Landlord and Bob Tenant.",
            "Section 2: Monthly rent is $1,800 due on the 1st of every month.",
        ]
    )
    result = extract_pdf_pages(pdf_bytes)
    assert result["total_pages"] == 2
    assert result["ocr_used"] is False
    assert result["extraction_method"] == "pymupdf"
    assert len(result["pages"]) == 2
    assert result["pages"][0]["page"] == 1
    assert "Alice Landlord" in result["pages"][0]["text"]
    assert result["pages"][1]["page"] == 2
    assert "$1,800" in result["pages"][1]["text"]


def test_pdf_empty_and_corrupt_raise_errors():
    with pytest.raises(DocumentExtractionError):
        extract_pdf(b"")

    with pytest.raises(DocumentExtractionError):
        extract_pdf(b"not a valid pdf binary")


def test_scanned_pdf_triggers_ocr_fallback():
    # Create a blank/scanned-looking PDF page with no embedded text
    pdf_bytes = _make_multipage_pdf([""])
    assert is_scanned_page_text("") is True

    with patch("app.ai.extraction.pdf_extractor.is_tesseract_available", return_value=True), patch(
        "app.ai.extraction.pdf_extractor.ocr_pdf_page",
        return_value="Scanned Lease Agreement: Security deposit is $3,000.",
    ) as mock_ocr:
        extracted = extract_pdf(pdf_bytes, ocr_enabled=True)

    mock_ocr.assert_called_once()
    assert extracted.ocr_used is True
    assert extracted.extraction_method == "pymupdf+ocr"
    assert "Security deposit is $3,000" in extracted.pages[0].text


def test_scanned_pdf_ocr_failure_does_not_silently_return_empty():
    pdf_bytes = _make_multipage_pdf([""])
    with patch("app.ai.extraction.pdf_extractor.is_tesseract_available", return_value=True), patch(
        "app.ai.extraction.pdf_extractor.ocr_pdf_page",
        side_effect=OCRExtractionError("Tesseract missing"),
    ):
        with pytest.raises(DocumentExtractionError, match="OCR failed"):
            extract_pdf(pdf_bytes, ocr_enabled=True)


def test_ocr_image_bytes_empty_raises():
    with pytest.raises(OCRExtractionError):
        ocr_image_bytes(b"")


def test_docx_extraction_preserves_paragraphs_tables_and_pages():
    docx_bytes = _make_docx_with_table()
    result = extract_docx_pages(docx_bytes)
    assert result["extraction_method"] == "python-docx"
    assert result["total_pages"] == 2
    assert "Residential Lease Agreement" in result["pages"][0]["text"]
    assert "Monthly Rent | INR 25,000" in result["pages"][0]["text"]
    assert "30 days written notice" in result["pages"][1]["text"]


def test_docx_empty_and_corrupt_raise_errors():
    with pytest.raises(DocumentExtractionError):
        extract_docx_pages(b"")

    with pytest.raises(DocumentExtractionError):
        extract_docx_pages(b"corrupt docx bytes")


def test_extract_document_dispatcher_and_page_marker_recovery():
    pdf_bytes = _make_multipage_pdf(["Page one contract terms.", "Page two payment terms."])
    extracted = extract_document(pdf_bytes, PDF_MIME, filename="sample.pdf")
    recovered = split_marked_text_to_pages(extracted.combined_text)
    assert len(recovered) == 2
    assert recovered[0]["page"] == 1
    assert recovered[1]["page"] == 2

    with pytest.raises(DocumentExtractionError, match="Unsupported"):
        extract_document(b"hello", "application/octet-stream", filename="archive.bin")

    docx_bytes = _make_docx_with_table()
    docx_out = extract_document(docx_bytes, DOCX_MIME, filename="lease.docx")
    assert docx_out.total_pages == 2
