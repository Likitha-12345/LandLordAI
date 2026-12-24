"""Plain-English contract summarizer using Groq."""

from __future__ import annotations

from typing import Dict, List

from app.ai.analysis.llm_client import (
    GroqLLMClient,
    coerce_page,
    format_pages_for_prompt,
)
from app.ai.schemas.analysis_schema import ContractSummary, PageContent

_SYSTEM_PROMPT = (
    "You are an expert contract explainer helping non-lawyers understand agreements. "
    "Summarize the uploaded contract in simple, clear English and explain any legal "
    "jargon in a glossary. Base everything ONLY on the contract text.\n\n"
    "Return a JSON object with keys:\n"
    "{\n"
    '  "short_summary": "2-3 concise sentences",\n'
    '  "detailed_summary": "Comprehensive plain-English walkthrough",\n'
    '  "contract_purpose": "Primary purpose of the agreement",\n'
    '  "main_terms_and_conditions": ["key term 1", "key term 2"],\n'
    '  "glossary": [{"term": "Legal term", "plain_english": "Simple explanation"}],\n'
    '  "source_pages": [1, 2]\n'
    "}"
)


def summarize_contract(
    pages: List[PageContent],
    client: GroqLLMClient,
    *,
    filename: str = "",
    language: str = "en",
) -> ContractSummary:
    """Generate a structured plain-English summary and legal glossary from pages."""
    context = format_pages_for_prompt(pages)
    if not context:
        return ContractSummary(
            short_summary="No readable text was found in this document.",
            detailed_summary="No readable text was available to summarize.",
            contract_purpose="Unknown (empty document)",
        )

    user_prompt = (
        f"Document filename: {filename or 'contract'}\n\n"
        f"Contract text:\n{context}"
    )
    data = client.complete_json(
        system_prompt=_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        language=language,
        max_tokens=1800,
    )

    raw_terms = data.get("main_terms_and_conditions") or []
    main_terms = [str(item).strip() for item in raw_terms if str(item).strip()]

    glossary: List[Dict[str, str]] = []
    for entry in data.get("glossary") or []:
        if isinstance(entry, dict) and entry.get("term"):
            glossary.append(
                {
                    "term": str(entry.get("term", "")).strip(),
                    "plain_english": str(
                        entry.get("plain_english") or entry.get("explanation") or ""
                    ).strip(),
                }
            )

    source_pages = sorted(
        {
            p
            for p in (coerce_page(x) for x in (data.get("source_pages") or []))
            if p is not None
        }
    )

    return ContractSummary(
        short_summary=str(data.get("short_summary") or "").strip(),
        detailed_summary=str(data.get("detailed_summary") or "").strip(),
        contract_purpose=str(data.get("contract_purpose") or "").strip(),
        main_terms_and_conditions=main_terms,
        glossary=glossary,
        source_pages=source_pages,
    )
