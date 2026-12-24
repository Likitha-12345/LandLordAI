"""Clause identification and payment-term extraction using Groq."""

from __future__ import annotations

from typing import List, Tuple

from app.ai.analysis.llm_client import (
    GroqLLMClient,
    coerce_page,
    format_pages_for_prompt,
)
from app.ai.schemas.analysis_schema import ClauseInfo, PageContent, PaymentTerm

_SYSTEM_PROMPT = (
    "Identify important contract clauses AND financial/payment terms.\n"
    "Look for these clause categories: Termination, Confidentiality, Payment, Renewal, "
    "Liability, Dispute Resolution, Penalty, and Other.\n"
    "For payment_terms, extract: rent or contract amount, security deposit, payment "
    "frequency, late payment penalties, additional charges, and refund conditions. "
    "ALWAYS preserve original currency symbols/codes and exact amounts.\n\n"
    "Return a JSON object:\n"
    "{\n"
    '  "clauses": [\n'
    "    {\n"
    '      "category": "Termination",\n'
    '      "title": "Early Termination",\n'
    '      "original_excerpt": "Short verbatim excerpt if present",\n'
    '      "explanation": "Simple English explanation",\n'
    '      "page": 1,\n'
    '      "source": "Page 1 - Section 5"\n'
    "    }\n"
    "  ],\n"
    '  "payment_terms": [\n'
    "    {\n"
    '      "item": "Monthly Rent",\n'
    '      "amount": "Exact amount with original currency",\n'
    '      "currency": "USD/INR/EUR/etc. if present",\n'
    '      "frequency": "Monthly / One-time / Annual / Not specified",\n'
    '      "due_date": "1st of each month or Not specified",\n'
    '      "penalty": "Late payment penalty if mentioned",\n'
    '      "additional_charges": "Additional charges if mentioned",\n'
    '      "refund_conditions": "Refund conditions if mentioned",\n'
    '      "page": 1,\n'
    '      "source": "Page 1 - Section 3"\n'
    "    }\n"
    "  ]\n"
    "}"
)


def extract_clauses_and_payments(
    pages: List[PageContent],
    client: GroqLLMClient,
    *,
    language: str = "en",
) -> Tuple[List[ClauseInfo], List[PaymentTerm]]:
    """Extract categorized clauses with plain-English explanations and payment terms."""
    context = format_pages_for_prompt(pages)
    if not context:
        return [], []

    data = client.complete_json(
        system_prompt=_SYSTEM_PROMPT,
        user_prompt=f"Contract text:\n{context}",
        language=language,
        max_tokens=2200,
    )

    clauses: List[ClauseInfo] = []
    for item in data.get("clauses") or []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or item.get("category") or "").strip()
        if not title:
            continue
        page = coerce_page(item.get("page"))
        source = str(item.get("source") or (f"Page {page}" if page else "")).strip()
        clauses.append(
            ClauseInfo(
                category=str(item.get("category") or "Other").strip(),
                title=title,
                original_excerpt=str(item.get("original_excerpt") or "").strip(),
                explanation=str(item.get("explanation") or "").strip(),
                source=source,
                page=page,
            )
        )

    payment_terms: List[PaymentTerm] = []
    for item in data.get("payment_terms") or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("item") or "").strip()
        if not name:
            continue
        page = coerce_page(item.get("page"))
        source = str(item.get("source") or (f"Page {page}" if page else "")).strip()
        payment_terms.append(
            PaymentTerm(
                item=name,
                amount=str(item.get("amount") or "Not specified").strip(),
                currency=str(item.get("currency") or "").strip(),
                frequency=str(item.get("frequency") or "Not specified").strip(),
                due_date=str(item.get("due_date") or "Not specified").strip(),
                penalty=str(item.get("penalty") or "").strip(),
                additional_charges=str(item.get("additional_charges") or "").strip(),
                refund_conditions=str(item.get("refund_conditions") or "").strip(),
                source=source,
                page=page,
            )
        )

    return clauses, payment_terms
