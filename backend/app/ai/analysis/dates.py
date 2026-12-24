"""Important contract dates and notice-period extraction using Groq."""

from __future__ import annotations

from typing import List

from app.ai.analysis.llm_client import (
    GroqLLMClient,
    coerce_page,
    format_pages_for_prompt,
)
from app.ai.schemas.analysis_schema import ImportantDate, PageContent

_SYSTEM_PROMPT = (
    "Extract important dates, deadlines, and notice periods mentioned in the contract:\n"
    "- Agreement start date\n"
    "- Agreement end date\n"
    "- Renewal date\n"
    "- Payment due dates\n"
    "- Notice period\n"
    "- Termination dates\n\n"
    "STRICT RULE: Never invent or guess a missing date. If a date is not mentioned in "
    "the text, either omit it or set date to 'Not mentioned in the contract'.\n\n"
    "Return a JSON object:\n"
    "{\n"
    '  "important_dates": [\n'
    "    {\n"
    '      "label": "Agreement Start Date",\n'
    '      "date": "Exact date or period from contract",\n'
    '      "detail": "Short plain-English context",\n'
    '      "category": "start|end|renewal|payment_due|notice_period|termination|other",\n'
    '      "page": 1,\n'
    '      "source": "Page 1 - Section 2"\n'
    "    }\n"
    "  ]\n"
    "}"
)


def extract_important_dates(
    pages: List[PageContent],
    client: GroqLLMClient,
    *,
    language: str = "en",
) -> List[ImportantDate]:
    """Extract explicitly mentioned contractual dates and notice periods."""
    context = format_pages_for_prompt(pages)
    if not context:
        return []

    data = client.complete_json(
        system_prompt=_SYSTEM_PROMPT,
        user_prompt=f"Contract text:\n{context}",
        language=language,
        max_tokens=1200,
    )

    dates: List[ImportantDate] = []
    for item in data.get("important_dates") or []:
        if not isinstance(item, dict):
            continue
        label = str(item.get("label") or "").strip()
        if not label:
            continue
        page = coerce_page(item.get("page"))
        source = str(item.get("source") or (f"Page {page}" if page else "")).strip()
        dates.append(
            ImportantDate(
                label=label,
                date=str(item.get("date") or "Not mentioned in the contract").strip(),
                detail=str(item.get("detail") or "").strip(),
                category=str(item.get("category") or "other").strip(),
                source=source,
                page=page,
            )
        )
    return dates
