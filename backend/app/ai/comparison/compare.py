"""Contract version comparison using Python difflib + optional Groq plain-English explanations."""

from __future__ import annotations

import difflib
import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.ai.analysis.llm_client import GroqClientError, GroqLLMClient
from app.ai.rag.chunking import detect_clause_hint
from app.ai.schemas.analysis_schema import (
    LEGAL_DISCLAIMER,
    ComparisonChange,
    ContractComparisonResult,
    PageContent,
)

logger = logging.getLogger(__name__)

_PAYMENT_RE = re.compile(
    r"(\$|€|£|₹|USD|EUR|GBP|INR|rent|deposit|fee|penalty|payment|amount|charge)",
    re.IGNORECASE,
)
_DATE_RE = re.compile(
    r"(\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b\d{4}-\d{2}-\d{2}\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}|notice\s+period|\b\d+\s*(?:day|week|month|year)s?\b|start\s+date|end\s+date|renewal|expir)",
    re.IGNORECASE,
)
_RESPONSIBILITY_RE = re.compile(
    r"\b(shall|must|agree[sd]?\s+to|responsible|obligation|duty|maintain|provide|deliver|pay)\b",
    re.IGNORECASE,
)
_CONDITION_RE = re.compile(
    r"\b(if|unless|subject\s+to|provided\s+that|terminat|confidential|renewal|liabilit|dispute|arbitrat)\b",
    re.IGNORECASE,
)

_EXPLAIN_SYSTEM_PROMPT = (
    "You are explaining textual differences between two versions of a contract.\n"
    "The exact diffs were computed deterministically by difflib; do NOT alter or invent text.\n"
    "For each change id, write a concise plain-English explanation of what changed and "
    "why it may matter, without claiming legal validity or giving legal advice.\n\n"
    "Return a JSON object:\n"
    "{\n"
    '  "overview": "2-3 sentence summary of the most important changes",\n'
    '  "explanations": [\n'
    '    {"id": "CHG-1", "category": "payment_amount|date|responsibility|condition|clause", "explanation": "Plain-English explanation"}\n'
    "  ]\n"
    "}"
)


def _segment_pages(pages: List[PageContent]) -> List[Dict[str, Any]]:
    """Split pages into comparable clause/paragraph blocks preserving page numbers."""
    segments: List[Dict[str, Any]] = []
    current_heading = ""
    for page in sorted(pages, key=lambda p: p.page):
        raw = (page.text or "").replace("\r\n", "\n")
        blocks = [b.strip() for b in re.split(r"\n{2,}", raw) if b.strip()]
        for block in blocks:
            normalized = " ".join(block.split())
            if not normalized:
                continue
            hint = detect_clause_hint(block, fallback=current_heading)
            if hint:
                current_heading = hint
            segments.append(
                {
                    "page": page.page,
                    "text": block,
                    "normalized": normalized,
                    "clause": hint or f"Page {page.page}",
                }
            )
    return segments


def _classify_change(original_text: str, revised_text: str) -> str:
    combined = f"{original_text}\n{revised_text}"
    if _PAYMENT_RE.search(combined) and re.search(r"\d", combined):
        return "payment_amount"
    if _DATE_RE.search(combined):
        return "date"
    if _RESPONSIBILITY_RE.search(combined):
        return "responsibility"
    if _CONDITION_RE.search(combined):
        return "condition"
    return "clause"


def _unified_diff_excerpt(original_text: str, revised_text: str, max_chars: int = 1200) -> str:
    diff_lines = list(
        difflib.unified_diff(
            original_text.splitlines(),
            revised_text.splitlines(),
            fromfile="original",
            tofile="revised",
            lineterm="",
        )
    )
    excerpt = "\n".join(diff_lines)
    if len(excerpt) > max_chars:
        return excerpt[:max_chars] + "\n..."
    return excerpt


def _compute_raw_changes(
    orig_segments: List[Dict[str, Any]],
    rev_segments: List[Dict[str, Any]],
) -> List[ComparisonChange]:
    """Compare segmented contract text with difflib.SequenceMatcher."""
    orig_norm = [s["normalized"] for s in orig_segments]
    rev_norm = [s["normalized"] for s in rev_segments]

    matcher = difflib.SequenceMatcher(a=orig_norm, b=rev_norm, autojunk=False)
    changes: List[ComparisonChange] = []
    change_num = 1

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue

        if tag == "insert":
            for seg in rev_segments[j1:j2]:
                diff_text = _unified_diff_excerpt("", seg["text"])
                changes.append(
                    ComparisonChange(
                        id=f"CHG-{change_num}",
                        type="added",
                        category=_classify_change("", seg["text"]),
                        clause=seg["clause"],
                        original_page=None,
                        revised_page=seg["page"],
                        original_text="",
                        revised_text=seg["text"],
                        diff_excerpt=diff_text,
                        ai_explanation="",
                        explanation="",
                        explanation_source="diff_only",
                    )
                )
                change_num += 1
        elif tag == "delete":
            for seg in orig_segments[i1:i2]:
                diff_text = _unified_diff_excerpt(seg["text"], "")
                changes.append(
                    ComparisonChange(
                        id=f"CHG-{change_num}",
                        type="deleted",
                        category=_classify_change(seg["text"], ""),
                        clause=seg["clause"],
                        original_page=seg["page"],
                        revised_page=None,
                        original_text=seg["text"],
                        revised_text="",
                        diff_excerpt=diff_text,
                        ai_explanation="",
                        explanation="",
                        explanation_source="diff_only",
                    )
                )
                change_num += 1
        elif tag == "replace":
            orig_slice = orig_segments[i1:i2]
            rev_slice = rev_segments[j1:j2]
            pair_count = min(len(orig_slice), len(rev_slice))

            for idx in range(pair_count):
                o_seg = orig_slice[idx]
                r_seg = rev_slice[idx]
                diff_text = _unified_diff_excerpt(o_seg["text"], r_seg["text"])
                changes.append(
                    ComparisonChange(
                        id=f"CHG-{change_num}",
                        type="modified",
                        category=_classify_change(o_seg["text"], r_seg["text"]),
                        clause=r_seg["clause"] or o_seg["clause"],
                        original_page=o_seg["page"],
                        revised_page=r_seg["page"],
                        original_text=o_seg["text"],
                        revised_text=r_seg["text"],
                        diff_excerpt=diff_text,
                        ai_explanation="",
                        explanation="",
                        explanation_source="diff_only",
                    )
                )
                change_num += 1

            for o_seg in orig_slice[pair_count:]:
                changes.append(
                    ComparisonChange(
                        id=f"CHG-{change_num}",
                        type="deleted",
                        category=_classify_change(o_seg["text"], ""),
                        clause=o_seg["clause"],
                        original_page=o_seg["page"],
                        revised_page=None,
                        original_text=o_seg["text"],
                        revised_text="",
                        diff_excerpt=_unified_diff_excerpt(o_seg["text"], ""),
                        ai_explanation="",
                        explanation="",
                        explanation_source="diff_only",
                    )
                )
                change_num += 1

            for r_seg in rev_slice[pair_count:]:
                changes.append(
                    ComparisonChange(
                        id=f"CHG-{change_num}",
                        type="added",
                        category=_classify_change("", r_seg["text"]),
                        clause=r_seg["clause"],
                        original_page=None,
                        revised_page=r_seg["page"],
                        original_text="",
                        revised_text=r_seg["text"],
                        diff_excerpt=_unified_diff_excerpt("", r_seg["text"]),
                        ai_explanation="",
                        explanation="",
                        explanation_source="diff_only",
                    )
                )
                change_num += 1

    return changes


def _default_explanation(change: ComparisonChange) -> str:
    label_map = {
        "payment_amount": "payment or monetary term",
        "date": "date or notice-period term",
        "responsibility": "party responsibility",
        "condition": "condition or clause requirement",
        "clause": "clause text",
    }
    subject = label_map.get(change.category, "clause text")
    if change.type == "added":
        return f"New {subject} was added in the revised contract (exact text diff shown)."
    if change.type == "deleted":
        return f"Existing {subject} was removed from the revised contract (exact text diff shown)."
    return f"Existing {subject} was modified between versions (exact text diff shown)."


def _enrich_with_groq(
    changes: List[ComparisonChange],
    llm_client: GroqLLMClient,
    *,
    language: str = "en",
    max_changes_to_explain: int = 25,
) -> Tuple[str, str]:
    """Attach plain-English AI explanations while preserving factual diffs separately."""
    if not changes:
        return "No textual differences were detected between the two uploaded documents.", "difflib"

    payload_items = []
    for ch in changes[:max_changes_to_explain]:
        payload_items.append(
            {
                "id": ch.id,
                "type": ch.type,
                "detected_category": ch.category,
                "clause": ch.clause,
                "original_text": ch.original_text[:600],
                "revised_text": ch.revised_text[:600],
            }
        )

    user_prompt = (
        "Explain the following factual contract differences in plain English:\n"
        f"{payload_items}"
    )
    try:
        resp = llm_client.complete_json(
            system_prompt=_EXPLAIN_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            language=language,
            max_tokens=1800,
        )
    except GroqClientError as exc:
        logger.warning("Skipping AI diff explanation due to Groq error (%s).", type(exc).__name__)
        for ch in changes:
            fallback = _default_explanation(ch)
            ch.ai_explanation = fallback
            ch.explanation = fallback
            ch.explanation_source = "diff_only"
        return (
            f"Detected {len(changes)} textual difference(s) using difflib. "
            "Plain-English AI explanations are temporarily unavailable.",
            "difflib",
        )

    by_id: Dict[str, Dict[str, Any]] = {}
    for item in resp.get("explanations") or []:
        if isinstance(item, dict) and item.get("id"):
            by_id[str(item["id"])] = item

    for ch in changes:
        enriched = by_id.get(ch.id)
        if enriched and enriched.get("explanation"):
            text = str(enriched["explanation"]).strip()
            ch.ai_explanation = text
            ch.explanation = text
            ch.explanation_source = "ai_generated"
            cat = str(enriched.get("category") or "").strip().lower()
            if cat in {"payment_amount", "date", "responsibility", "condition", "clause"}:
                ch.category = cat
        else:
            fallback = _default_explanation(ch)
            ch.ai_explanation = fallback
            ch.explanation = fallback
            ch.explanation_source = "diff_only"

    overview = str(resp.get("overview") or "").strip()
    if not overview:
        overview = f"Detected {len(changes)} textual difference(s) between the two contract versions."
    return overview, "difflib+groq"


def compare_contract_pages(
    document1_pages: List[PageContent],
    document2_pages: List[PageContent],
    *,
    original_filename: str = "original",
    revised_filename: str = "revised",
    llm_client: Optional[GroqLLMClient] = None,
    language: str = "en",
) -> ContractComparisonResult:
    """Compare two contract page lists using difflib and explain changes with Groq."""
    orig_segments = _segment_pages(document1_pages)
    rev_segments = _segment_pages(document2_pages)

    changes = _compute_raw_changes(orig_segments, rev_segments)
    added = sum(1 for c in changes if c.type == "added")
    deleted = sum(1 for c in changes if c.type == "deleted")
    modified = sum(1 for c in changes if c.type == "modified")

    if llm_client is not None and changes:
        overview, provider = _enrich_with_groq(changes, llm_client, language=language)
    else:
        for ch in changes:
            fallback = _default_explanation(ch)
            ch.ai_explanation = fallback
            ch.explanation = fallback
            ch.explanation_source = "diff_only"
        overview = (
            "No textual differences were detected between the two uploaded documents."
            if not changes
            else (
                f"Detected {len(changes)} textual difference(s): "
                f"{added} added, {deleted} removed, {modified} modified."
            )
        )
        provider = "difflib"

    category_counts: Dict[str, int] = {}
    for ch in changes:
        category_counts[ch.category] = category_counts.get(ch.category, 0) + 1

    return ContractComparisonResult(
        original_filename=original_filename,
        revised_filename=revised_filename,
        compared_at=datetime.now(timezone.utc).isoformat(),
        provider=provider,
        summary={
            "total_changes": len(changes),
            "added": added,
            "deleted": deleted,
            "modified": modified,
            "categories": category_counts,
            "overview": overview,
            "diff_note": (
                "Exact textual differences (original_text, revised_text, diff_excerpt) "
                "are computed deterministically with Python difflib and separated from "
                "AI-generated plain-English explanations (ai_explanation)."
            ),
        },
        changes=changes,
        disclaimer=LEGAL_DISCLAIMER,
    )
