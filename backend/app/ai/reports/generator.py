"""Professional in-memory PDF contract analysis report generator using ReportLab."""

from __future__ import annotations

import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Union

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.ai.schemas.analysis_schema import LEGAL_DISCLAIMER, ContractAnalysisResult

_NAVY = colors.HexColor("#102A43")
_SLATE = colors.HexColor("#486581")
_LIGHT_BG = colors.HexColor("#F0F4F8")
_BORDER = colors.HexColor("#BCCCDC")
_WARN_BG = colors.HexColor("#FFFBEB")
_WARN_BORDER = colors.HexColor("#D97706")


def _esc(value: Any) -> str:
    """Safely escape arbitrary text for ReportLab Paragraph XML markup."""
    text = str(value if value is not None else "")
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("\n", "<br/>")
    )


def _as_dict(analysis_data: Union[ContractAnalysisResult, Dict[str, Any]]) -> Dict[str, Any]:
    if isinstance(analysis_data, ContractAnalysisResult):
        return analysis_data.to_backend_dict()
    return dict(analysis_data or {})


def _draw_footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(_SLATE)
    canvas.drawString(
        0.65 * inch,
        0.4 * inch,
        "LandLordAI Contract Analysis Report - Informational Use Only (Not Legal Advice)",
    )
    canvas.drawRightString(
        LETTER[0] - 0.65 * inch,
        0.4 * inch,
        f"Page {doc.page}",
    )
    canvas.restoreState()


def _styled_table(headers: List[str], rows: List[List[str]], col_widths: List[float], cell_style: ParagraphStyle, header_style: ParagraphStyle) -> Table:
    data = [[Paragraph(_esc(h), header_style) for h in headers]]
    for row in rows:
        data.append([Paragraph(_esc(val or "-"), cell_style) for val in row])

    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), _NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _LIGHT_BG]),
                ("GRID", (0, 0), (-1, -1), 0.4, _BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def generate_analysis_report_bytes(
    document_id: str,
    analysis_data: Union[ContractAnalysisResult, Dict[str, Any]],
) -> bytes:
    """Generate a professional downloadable PDF report in memory and return PDF bytes."""
    data = _as_dict(analysis_data)
    filename = str(data.get("filename") or document_id)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    language = str(data.get("selected_language") or data.get("language") or "en").upper()
    doc_type = str(data.get("document_type") or "Contract / Agreement")
    disclaimer = str(data.get("disclaimer") or LEGAL_DISCLAIMER)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.7 * inch,
        title=f"LandLordAI Report - {filename}",
    )
    content_width = LETTER[0] - 1.3 * inch

    base = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=base["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=24,
        textColor=_NAVY,
        alignment=0,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=base["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=_SLATE,
        spaceAfter=8,
    )
    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=base["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        leading=16,
        textColor=_NAVY,
        spaceBefore=12,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=base["BodyText"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#243B53"),
        spaceAfter=4,
    )
    cell_style = ParagraphStyle(
        "Cell",
        parent=base["BodyText"],
        fontSize=8.5,
        leading=11.5,
        textColor=colors.HexColor("#243B53"),
    )
    header_style = ParagraphStyle(
        "HeaderCell",
        parent=base["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.white,
    )
    disclaimer_style = ParagraphStyle(
        "Disclaimer",
        parent=base["BodyText"],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#78350F"),
    )

    story: List[Any] = []

    # 1. Contract Title & Metadata
    story.append(Paragraph("LandLordAI &ndash; Contract Analysis Report", title_style))
    story.append(
        Paragraph(
            _esc(
                f"Document: {filename}  |  ID: {document_id}  |  Type: {doc_type}  |  "
                f"Language: {language}  |  Generated: {generated_at}"
            ),
            subtitle_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1.5, color=_NAVY, spaceAfter=8))

    # Disclaimer banner at top (also repeated at bottom as Section 10)
    banner = Table([[Paragraph(_esc(disclaimer), disclaimer_style)]], colWidths=[content_width])
    banner.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), _WARN_BG),
                ("BOX", (0, 0), (-1, -1), 0.75, _WARN_BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(banner)
    story.append(Spacer(1, 6))

    # 2. Summary
    story.append(Paragraph("1. Contract Summary", heading_style))
    summary_details = data.get("summary_details") or {}
    short_sum = str(summary_details.get("short_summary") or data.get("summary") or "No summary available.")
    detailed_sum = str(summary_details.get("detailed_summary") or "").strip()
    purpose = str(summary_details.get("contract_purpose") or "").strip()

    story.append(Paragraph(f"<b>Overview:</b> {_esc(short_sum)}", body_style))
    if purpose:
        story.append(Paragraph(f"<b>Contract Purpose:</b> {_esc(purpose)}", body_style))
    if detailed_sum and detailed_sum != short_sum:
        story.append(Paragraph(f"<b>Detailed Summary:</b> {_esc(detailed_sum)}", body_style))

    main_terms = summary_details.get("main_terms_and_conditions") or []
    if main_terms:
        story.append(Paragraph("<b>Key Terms &amp; Conditions:</b>", body_style))
        for term in main_terms:
            story.append(Paragraph(f"&bull; {_esc(term)}", body_style))

    # 3. Parties Involved
    story.append(Paragraph("2. Parties Involved", heading_style))
    parties = data.get("parties") or []
    if parties:
        rows = [
            [
                p.get("name", ""),
                p.get("role", ""),
                p.get("responsibilities", ""),
                p.get("contact_details") or "Not specified",
                p.get("source") or (f"Page {p['page']}" if p.get("page") else ""),
            ]
            for p in parties
        ]
        story.append(
            _styled_table(
                ["Party", "Role", "Responsibilities", "Contact Details", "Source"],
                rows,
                [content_width * 0.19, content_width * 0.15, content_width * 0.32, content_width * 0.20, content_width * 0.14],
                cell_style,
                header_style,
            )
        )
    else:
        story.append(Paragraph("No parties explicitly recorded.", body_style))

    # 4. Important Dates
    story.append(Paragraph("3. Important Dates &amp; Notice Periods", heading_style))
    dates = data.get("important_dates") or []
    if dates:
        rows = [
            [
                d.get("label", ""),
                d.get("date", ""),
                d.get("detail", ""),
                d.get("source") or (f"Page {d['page']}" if d.get("page") else ""),
            ]
            for d in dates
        ]
        story.append(
            _styled_table(
                ["Item", "Date / Period", "Details", "Source"],
                rows,
                [content_width * 0.24, content_width * 0.24, content_width * 0.36, content_width * 0.16],
                cell_style,
                header_style,
            )
        )
    else:
        story.append(Paragraph("No explicit dates recorded.", body_style))

    # 5. Payment Terms
    story.append(Paragraph("4. Payment Terms", heading_style))
    payments = data.get("payment_terms") or []
    if payments:
        rows = [
            [
                pm.get("item", ""),
                pm.get("amount", ""),
                pm.get("frequency", ""),
                pm.get("due_date", ""),
                "; ".join(
                    x
                    for x in [
                        pm.get("penalty", ""),
                        pm.get("additional_charges", ""),
                        pm.get("refund_conditions", ""),
                    ]
                    if x
                )
                or "-",
                pm.get("source") or (f"Page {pm['page']}" if pm.get("page") else ""),
            ]
            for pm in payments
        ]
        story.append(
            _styled_table(
                ["Item", "Amount", "Frequency", "Due Date", "Penalties / Extras / Refunds", "Source"],
                rows,
                [
                    content_width * 0.16,
                    content_width * 0.15,
                    content_width * 0.13,
                    content_width * 0.14,
                    content_width * 0.28,
                    content_width * 0.14,
                ],
                cell_style,
                header_style,
            )
        )
    else:
        story.append(Paragraph("No payment terms recorded.", body_style))

    # 6. Important Clauses
    story.append(Paragraph("5. Important Clauses", heading_style))
    clauses = data.get("clauses") or []
    if clauses:
        rows = [
            [
                cl.get("category", ""),
                cl.get("title", ""),
                cl.get("explanation", ""),
                cl.get("source") or (f"Page {cl['page']}" if cl.get("page") else ""),
            ]
            for cl in clauses
        ]
        story.append(
            _styled_table(
                ["Category", "Clause", "Plain-English Explanation", "Source"],
                rows,
                [content_width * 0.18, content_width * 0.20, content_width * 0.47, content_width * 0.15],
                cell_style,
                header_style,
            )
        )
    else:
        story.append(Paragraph("No clauses recorded.", body_style))

    # 7. Obligations
    story.append(Paragraph("6. Party Obligations", heading_style))
    obligations = data.get("obligations") or []
    if obligations:
        rows = [
            [
                ob.get("party", ""),
                ob.get("obligation", ""),
                ob.get("deadline", ""),
                ob.get("consequences") or ob.get("conditions") or "-",
                ob.get("source") or (f"Page {ob['page']}" if ob.get("page") else ""),
            ]
            for ob in obligations
        ]
        story.append(
            _styled_table(
                ["Party", "Obligation", "Deadline", "Conditions / Consequences", "Source"],
                rows,
                [
                    content_width * 0.16,
                    content_width * 0.30,
                    content_width * 0.14,
                    content_width * 0.26,
                    content_width * 0.14,
                ],
                cell_style,
                header_style,
            )
        )
    else:
        story.append(Paragraph("No party obligations recorded.", body_style))

    # 8. Potential Risks & Unclear Terms
    story.append(Paragraph("7. Potential Risks &amp; Unclear Terms", heading_style))
    risks = data.get("potential_risks") or []
    if risks:
        for risk in risks:
            label = risk.get("label", "Needs Review")
            title = risk.get("title", "Potential Concern")
            desc = risk.get("description", "")
            why = risk.get("why_it_matters", "")
            clause_ref = risk.get("relevant_clause", "")
            source = risk.get("source") or (f"Page {risk['page']}" if risk.get("page") else "")
            question = risk.get("suggested_question", "")

            lines = [f"<b>[{_esc(label)}] {_esc(title)}</b>"]
            if desc:
                lines.append(_esc(desc))
            if why:
                lines.append(f"<b>Why it may matter:</b> {_esc(why)}")
            if clause_ref or source:
                ref = " | ".join(x for x in [clause_ref, source] if x)
                lines.append(f"<b>Reference:</b> {_esc(ref)}")
            if question:
                lines.append(f"<b>Question to ask a legal professional:</b> {_esc(question)}")

            story.append(Paragraph("<br/>".join(lines), body_style))
            story.append(Spacer(1, 4))
    else:
        story.append(Paragraph("No potential risks or unclear terms flagged.", body_style))

    # 9. Source Page References
    story.append(Paragraph("8. Source Page References", heading_style))
    refs = data.get("source_references") or []
    if refs:
        rows = [
            [
                f"Page {r.get('page', '?')}",
                r.get("clause") or r.get("section") or "-",
                r.get("note") or "-",
            ]
            for r in refs
        ]
        story.append(
            _styled_table(
                ["Page", "Clause / Section", "Reference Note"],
                rows,
                [content_width * 0.14, content_width * 0.34, content_width * 0.52],
                cell_style,
                header_style,
            )
        )
    else:
        story.append(Paragraph("No source page references recorded.", body_style))

    # 10. Legal Disclaimer
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width="100%", thickness=0.75, color=_BORDER, spaceAfter=6))
    story.append(Paragraph("9. Legal Disclaimer", heading_style))
    story.append(Paragraph(_esc(disclaimer), disclaimer_style))

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buffer.getvalue()


def generate_analysis_report(
    document_id: str,
    analysis_data: Union[ContractAnalysisResult, Dict[str, Any]],
) -> io.BytesIO:
    """Return an in-memory BytesIO stream containing the PDF analysis report."""
    return io.BytesIO(generate_analysis_report_bytes(document_id, analysis_data))
