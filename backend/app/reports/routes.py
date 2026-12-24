"""Report retrieval endpoints (in-memory PDF, TXT, and JSON — no permanent disk files)."""

from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Any, Dict, List
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse, StreamingResponse
from pymongo.database import Database
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.auth.dependencies import get_current_user
from app.database import collections
from app.database.mongodb import get_db
from app.security.permissions import get_owned_document_or_404
from app.security.validation import sanitize_filename, validate_document_id

router = APIRouter(prefix="/reports", tags=["Reports"])

DISCLAIMER = (
    "Disclaimer: This report summarizes document text for informational understanding only. "
    "It does not constitute legal advice or determine legal validity."
)


def _fmt_item(item: Any) -> str:
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        return " | ".join(f"{k}: {v}" for k, v in item.items() if v is not None and v != "")
    return str(item)


def _build_txt_report(analysis: Dict[str, Any], language: str) -> bytes:
    lines: List[str] = [
        "AI Contract Explainer - Simplified Report",
        "=========================================",
        f"Document ID: {analysis.get('document_id')}",
        f"Filename: {analysis.get('filename')}",
        f"Language: {language.upper()}",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        DISCLAIMER,
        "",
        "SUMMARY",
        str(analysis.get("summary") or "No summary available."),
        "",
    ]

    sections = [
        ("PARTIES", "parties"),
        ("IMPORTANT DATES", "important_dates"),
        ("OBLIGATIONS", "obligations"),
        ("PAYMENT TERMS", "payment_terms"),
        ("CLAUSES", "clauses"),
        ("CONFIDENTIALITY CONDITIONS", "confidentiality_conditions"),
        ("TERMINATION CONDITIONS", "termination_conditions"),
        ("POTENTIAL RISKS", "potential_risks"),
        ("SOURCE REFERENCES", "source_references"),
    ]
    for title, key in sections:
        items = analysis.get(key) or []
        lines.append(title)
        if not items:
            lines.append("- None recorded.")
        else:
            for item in items:
                lines.append(f"- {_fmt_item(item)}")
        lines.append("")

    return "\n".join(lines).encode("utf-8")


def _xml_escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _build_pdf_report(analysis: Dict[str, Any], language: str) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=LETTER, title=f"Report - {analysis.get('filename')}")
    styles = getSampleStyleSheet()
    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        spaceBefore=12,
        spaceAfter=4,
    )
    body_style = styles["BodyText"]

    story = [
        Paragraph("AI Contract Explainer - Report", styles["Title"]),
        Paragraph(
            _xml_escape(
                f"Document: {analysis.get('filename')} ({analysis.get('document_id')}) | "
                f"Language: {language.upper()}"
            ),
            body_style,
        ),
        Spacer(1, 8),
        Paragraph(_xml_escape(DISCLAIMER), body_style),
        Spacer(1, 10),
        Paragraph("Summary", heading_style),
        Paragraph(_xml_escape(str(analysis.get("summary") or "No summary available.")), body_style),
    ]

    sections = [
        ("Parties", "parties"),
        ("Important Dates", "important_dates"),
        ("Obligations", "obligations"),
        ("Payment Terms", "payment_terms"),
        ("Clauses", "clauses"),
        ("Confidentiality Conditions", "confidentiality_conditions"),
        ("Termination Conditions", "termination_conditions"),
        ("Potential Risks", "potential_risks"),
        ("Source References", "source_references"),
    ]
    for title, key in sections:
        story.append(Paragraph(title, heading_style))
        items = analysis.get(key) or []
        if not items:
            story.append(Paragraph("None recorded.", body_style))
        else:
            for item in items:
                story.append(Paragraph(f"&bull; {_xml_escape(_fmt_item(item))}", body_style))

    doc.build(story)
    return buf.getvalue()


@router.get("/{document_id}")
def get_report(
    document_id: str,
    lang: str = Query(default="en", min_length=2, max_length=16),
    format: str = Query(default="pdf", pattern="^(pdf|txt|json)$"),
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
):
    """Return a generated contract analysis report in PDF, TXT, or JSON format."""
    doc_id = validate_document_id(document_id)
    get_owned_document_or_404(db, doc_id, current_user["user_id"])

    analysis = db[collections.CONTRACT_ANALYSIS].find_one(
        {"document_id": doc_id, "user_id": current_user["user_id"]},
        {"_id": 0, "user_id": 0},
    )
    if not analysis:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No completed report is available for this document yet.",
        )

    if isinstance(analysis.get("analyzed_at"), datetime):
        dt = analysis["analyzed_at"]
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        analysis["analyzed_at"] = dt.isoformat()

    if format == "json":
        return JSONResponse(
            content=analysis,
            headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
        )

    base_name = sanitize_filename(str(analysis.get("filename", "contract"))).rsplit(".", 1)[0]
    if format == "txt":
        data = _build_txt_report(analysis, lang)
        media_type = "text/plain; charset=utf-8"
        dl_name = f"{base_name}_report_{lang}.txt"
    else:
        data = _build_pdf_report(analysis, lang)
        media_type = "application/pdf"
        dl_name = f"{base_name}_report_{lang}.pdf"

    headers = {
        "Content-Disposition": f"attachment; filename=\"{dl_name}\"; filename*=UTF-8''{quote(dl_name)}",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Content-Length": str(len(data)),
    }
    return StreamingResponse(io.BytesIO(data), media_type=media_type, headers=headers)
