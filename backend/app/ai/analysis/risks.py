"""Potential risk and unclear-clause identification using Groq (neutral, non-legal-advice)."""

from __future__ import annotations

from typing import List, Literal

from app.ai.analysis.llm_client import (
    GroqLLMClient,
    coerce_page,
    format_pages_for_prompt,
)
from app.ai.schemas.analysis_schema import PageContent, RiskItem

_ALLOWED_LABELS = ("Needs Review", "Important", "Unclear", "Missing Information")

_SYSTEM_PROMPT = (
    "Carefully review the contract for potential concerns and unclear terms:\n"
    "- Ambiguous or vague language\n"
    "- Unusual or high penalties\n"
    "- Missing important terms (e.g., refund timeline, notice period, dispute process)\n"
    "- Unclear payment or renewal conditions\n"
    "- One-sided obligations or potentially unfavorable clauses\n\n"
    "STRICT POLICY:\n"
    "- Do NOT claim that any contract or clause is legally valid, invalid, illegal, or enforceable.\n"
    "- Do NOT provide legal advice.\n"
    '- Use only neutral labels: "Needs Review", "Important", "Unclear", or "Missing Information".\n'
    "- For each concern, include a suggested question the user can ask a qualified legal professional.\n\n"
    "Return a JSON object:\n"
    "{\n"
    '  "potential_risks": [\n'
    "    {\n"
    '      "title": "Short title",\n'
    '      "label": "Needs Review",\n'
    '      "description": "Neutral description of the concern",\n'
    '      "why_it_matters": "Why a reader may want to pay attention",\n'
    '      "relevant_clause": "Clause name or brief excerpt",\n'
    '      "page": 1,\n'
    '      "source": "Page 1 - Section 6",\n'
    '      "suggested_question": "Question to ask a qualified legal professional"\n'
    "    }\n"
    "  ]\n"
    "}"
)


def _normalize_label(raw: object) -> Literal["Needs Review", "Important", "Unclear", "Missing Information"]:
    text = str(raw or "").strip().lower()
    if "missing" in text:
        return "Missing Information"
    if "unclear" in text or "ambiguous" in text:
        return "Unclear"
    if "important" in text or "high" in text:
        return "Important"
    return "Needs Review"


def identify_risks(
    pages: List[PageContent],
    client: GroqLLMClient,
    *,
    language: str = "en",
) -> List[RiskItem]:
    """Flag potential concerns, ambiguities, and missing terms with neutral review labels."""
    context = format_pages_for_prompt(pages)
    if not context:
        return []

    data = client.complete_json(
        system_prompt=_SYSTEM_PROMPT,
        user_prompt=f"Contract text:\n{context}",
        language=language,
        max_tokens=1800,
    )

    risks: List[RiskItem] = []
    for item in data.get("potential_risks") or []:
        if not isinstance(item, dict):
            continue
        desc = str(item.get("description") or item.get("detail") or "").strip()
        title = str(item.get("title") or "Potential Concern").strip()
        if not desc and not title:
            continue
        page = coerce_page(item.get("page"))
        source = str(item.get("source") or (f"Page {page}" if page else "")).strip()
        label = _normalize_label(item.get("label"))
        assert label in _ALLOWED_LABELS
        risks.append(
            RiskItem(
                title=title,
                label=label,
                description=desc,
                why_it_matters=str(item.get("why_it_matters") or "").strip(),
                relevant_clause=str(item.get("relevant_clause") or "").strip(),
                page=page,
                source=source,
                suggested_question=str(item.get("suggested_question") or "").strip(),
            )
        )
    return risks
