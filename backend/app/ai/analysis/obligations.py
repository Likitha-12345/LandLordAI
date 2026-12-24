"""Party obligation extraction using Groq."""

from __future__ import annotations

from typing import List

from app.ai.analysis.llm_client import (
    GroqLLMClient,
    coerce_page,
    format_pages_for_prompt,
)
from app.ai.schemas.analysis_schema import ObligationInfo, PageContent

_SYSTEM_PROMPT = (
    "Extract concrete obligations and responsibilities of each party in the contract.\n"
    "Include deadlines, conditions, and consequences of non-compliance only when "
    "explicitly supported by the contract.\n\n"
    "Return a JSON object:\n"
    "{\n"
    '  "obligations": [\n'
    "    {\n"
    '      "party": "Party name or role",\n'
    '      "obligation": "Clear plain-English description of duty",\n'
    '      "deadline": "Deadline or frequency, or Not specified",\n'
    '      "conditions": "Any trigger or condition",\n'
    '      "consequences": "Consequence of non-compliance if stated",\n'
    '      "page": 1,\n'
    '      "source": "Page 1 - Section 4"\n'
    "    }\n"
    "  ]\n"
    "}"
)


def extract_obligations(
    pages: List[PageContent],
    client: GroqLLMClient,
    *,
    language: str = "en",
) -> List[ObligationInfo]:
    """Identify responsibilities, deadlines, conditions, and non-compliance consequences."""
    context = format_pages_for_prompt(pages)
    if not context:
        return []

    data = client.complete_json(
        system_prompt=_SYSTEM_PROMPT,
        user_prompt=f"Contract text:\n{context}",
        language=language,
        max_tokens=1600,
    )

    obligations: List[ObligationInfo] = []
    for item in data.get("obligations") or []:
        if not isinstance(item, dict):
            continue
        duty = str(item.get("obligation") or "").strip()
        if not duty:
            continue
        page = coerce_page(item.get("page"))
        source = str(item.get("source") or (f"Page {page}" if page else "")).strip()
        obligations.append(
            ObligationInfo(
                party=str(item.get("party") or "Not specified").strip(),
                obligation=duty,
                deadline=str(item.get("deadline") or "Not specified").strip(),
                conditions=str(item.get("conditions") or "").strip(),
                consequences=str(item.get("consequences") or "").strip(),
                source=source,
                page=page,
            )
        )
    return obligations
