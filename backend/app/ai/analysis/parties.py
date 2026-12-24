"""Contract party identification using Groq."""

from __future__ import annotations

from typing import List

from app.ai.analysis.llm_client import (
    GroqLLMClient,
    coerce_page,
    format_pages_for_prompt,
)
from app.ai.schemas.analysis_schema import PageContent, PartyInfo

_SYSTEM_PROMPT = (
    "Extract every party explicitly named in the contract.\n"
    "Include contact_details ONLY when an address, email, or phone number is explicitly "
    "written in the contract; otherwise set contact_details to null.\n\n"
    "Return a JSON object:\n"
    "{\n"
    '  "parties": [\n'
    "    {\n"
    '      "name": "Exact party name",\n'
    '      "role": "e.g. Landlord / Tenant / Client / Vendor",\n'
    '      "responsibilities": "Plain-English summary of their responsibilities",\n'
    '      "contact_details": null,\n'
    '      "page": 1,\n'
    '      "source": "Page 1 - Section 1"\n'
    "    }\n"
    "  ]\n"
    "}"
)


def extract_parties(
    pages: List[PageContent],
    client: GroqLLMClient,
    *,
    language: str = "en",
) -> List[PartyInfo]:
    """Identify contract parties, roles, responsibilities, and explicit contact details."""
    context = format_pages_for_prompt(pages)
    if not context:
        return []

    data = client.complete_json(
        system_prompt=_SYSTEM_PROMPT,
        user_prompt=f"Contract text:\n{context}",
        language=language,
        max_tokens=1200,
    )

    parties: List[PartyInfo] = []
    for item in data.get("parties") or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        page = coerce_page(item.get("page"))
        raw_contact = item.get("contact_details")
        contact = str(raw_contact).strip() if raw_contact not in (None, "", "null", "None") else None
        source = str(item.get("source") or (f"Page {page}" if page else "")).strip()
        parties.append(
            PartyInfo(
                name=name,
                role=str(item.get("role") or "Not specified").strip(),
                responsibilities=str(item.get("responsibilities") or "Not specified in the contract").strip(),
                contact_details=contact,
                source=source,
                page=page,
            )
        )
    return parties
