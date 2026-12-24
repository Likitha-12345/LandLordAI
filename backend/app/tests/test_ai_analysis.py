"""Unit tests for Groq LLM client and contract analysis modules."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.ai.analysis import (
    GroqAPIError,
    GroqConfigurationError,
    GroqLLMClient,
    GroqRateLimitError,
    GroqResponseError,
    extract_clauses_and_payments,
    extract_important_dates,
    extract_obligations,
    extract_parties,
    identify_risks,
    summarize_contract,
)
from app.ai.analysis.llm_client import parse_json_payload
from app.ai.schemas.analysis_schema import PageContent


def _fake_sdk(payload_or_text):
    content = (
        json.dumps(payload_or_text)
        if isinstance(payload_or_text, dict)
        else str(payload_or_text)
    )
    sdk = MagicMock()
    sdk.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )
    return sdk


def _sample_pages():
    return [
        PageContent(
            page=1,
            text=(
                "Residential Lease Agreement between Apex Homes LLC (Landlord) and "
                "Priya Nair (Tenant). Start date: January 1, 2027. Monthly rent: INR 30,000 "
                "due on the 5th of each month. Security deposit: INR 60,000 refundable "
                "within 30 days after move-out."
            ),
        ),
        PageContent(
            page=2,
            text=(
                "Section 4: Early Termination. Either party may terminate with 30 days "
                "written notice. Late payment attracts a penalty of INR 500 per day. "
                "No dispute resolution jurisdiction is specified."
            ),
        ),
    ]


def test_parse_json_payload_handles_fences_and_invalid():
    parsed = parse_json_payload('```json\n{"short_summary": "ok"}\n```')
    assert parsed["short_summary"] == "ok"

    with pytest.raises(GroqResponseError):
        parse_json_payload("")

    with pytest.raises(GroqResponseError):
        parse_json_payload("not json at all")


def test_groq_client_error_handling():
    # Missing API key raises configuration error when no mock SDK supplied
    unconfigured = GroqLLMClient(api_key="", sdk_client=None)
    with pytest.raises(GroqConfigurationError):
        unconfigured.complete_text(system_prompt="s", user_prompt="u")

    # Rate limit error maps cleanly
    class FakeRateLimitError(Exception):
        status_code = 429

    rl_sdk = MagicMock()
    rl_sdk.chat.completions.create.side_effect = FakeRateLimitError("rate limited")
    rl_client = GroqLLMClient(api_key="dummy", max_retries=0, sdk_client=rl_sdk)
    with pytest.raises(GroqRateLimitError):
        rl_client.complete_text(system_prompt="s", user_prompt="u")

    # Timeout maps cleanly
    class FakeTimeoutError(Exception):
        pass

    to_sdk = MagicMock()
    to_sdk.chat.completions.create.side_effect = FakeTimeoutError("timed out")
    to_client = GroqLLMClient(api_key="dummy", max_retries=0, sdk_client=to_sdk)
    with pytest.raises(GroqAPIError, match="timed out"):
        to_client.complete_text(system_prompt="s", user_prompt="u")

    # Empty choices raises GroqResponseError
    empty_sdk = MagicMock()
    empty_sdk.chat.completions.create.return_value = SimpleNamespace(choices=[])
    empty_client = GroqLLMClient(api_key="dummy", max_retries=0, sdk_client=empty_sdk)
    with pytest.raises(GroqResponseError):
        empty_client.complete_text(system_prompt="s", user_prompt="u")


def test_analysis_modules_structured_outputs():
    pages = _sample_pages()

    sum_client = GroqLLMClient(
        api_key="dummy",
        sdk_client=_fake_sdk(
            {
                "short_summary": "A 1-year lease between Apex Homes LLC and Priya Nair.",
                "detailed_summary": "Detailed lease explanation in simple English.",
                "contract_purpose": "Residential property rental",
                "main_terms_and_conditions": ["Monthly rent INR 30,000", "30 days notice"],
                "glossary": [{"term": "Security Deposit", "plain_english": "Refundable upfront money."}],
                "source_pages": [1, 2],
            }
        ),
    )
    summary = summarize_contract(pages, sum_client, filename="lease.pdf")
    assert "Apex Homes" in summary.short_summary
    assert summary.source_pages == [1, 2]
    assert summary.glossary[0]["term"] == "Security Deposit"

    parties_client = GroqLLMClient(
        api_key="dummy",
        sdk_client=_fake_sdk(
            {
                "parties": [
                    {
                        "name": "Apex Homes LLC",
                        "role": "Landlord",
                        "responsibilities": "Maintain property",
                        "contact_details": None,
                        "page": 1,
                    }
                ]
            }
        ),
    )
    parties = extract_parties(pages, parties_client)
    assert len(parties) == 1
    assert parties[0].contact_details is None

    dates_client = GroqLLMClient(
        api_key="dummy",
        sdk_client=_fake_sdk(
            {
                "important_dates": [
                    {
                        "label": "Agreement Start Date",
                        "date": "January 1, 2027",
                        "category": "start",
                        "page": 1,
                    },
                    {
                        "label": "Renewal Date",
                        "date": "Not mentioned in the contract",
                        "category": "renewal",
                        "page": None,
                    },
                ]
            }
        ),
    )
    dates = extract_important_dates(pages, dates_client)
    assert dates[0].date == "January 1, 2027"
    assert dates[1].date == "Not mentioned in the contract"

    clause_client = GroqLLMClient(
        api_key="dummy",
        sdk_client=_fake_sdk(
            {
                "clauses": [
                    {
                        "category": "Termination",
                        "title": "Early Termination",
                        "original_excerpt": "30 days written notice",
                        "explanation": "Either side can end the lease with 30 days notice.",
                        "page": 2,
                    }
                ],
                "payment_terms": [
                    {
                        "item": "Monthly Rent",
                        "amount": "INR 30,000",
                        "currency": "INR",
                        "frequency": "Monthly",
                        "due_date": "5th of each month",
                        "penalty": "INR 500 per day",
                        "page": 1,
                    }
                ],
            }
        ),
    )
    clauses, payments = extract_clauses_and_payments(pages, clause_client)
    assert clauses[0].category == "Termination"
    assert payments[0].amount == "INR 30,000"
    assert payments[0].currency == "INR"

    ob_client = GroqLLMClient(
        api_key="dummy",
        sdk_client=_fake_sdk(
            {
                "obligations": [
                    {
                        "party": "Tenant",
                        "obligation": "Pay rent by the 5th of each month",
                        "deadline": "5th of each month",
                        "consequences": "INR 500/day late fee",
                        "page": 1,
                    }
                ]
            }
        ),
    )
    obligations = extract_obligations(pages, ob_client)
    assert obligations[0].party == "Tenant"

    risk_client = GroqLLMClient(
        api_key="dummy",
        sdk_client=_fake_sdk(
            {
                "potential_risks": [
                    {
                        "title": "Missing dispute resolution forum",
                        "label": "Missing Information",
                        "description": "No jurisdiction or mediation process is specified.",
                        "why_it_matters": "Disputes could be harder to resolve.",
                        "relevant_clause": "General Terms",
                        "page": 2,
                        "suggested_question": "Which city or court handles disputes?",
                    }
                ]
            }
        ),
    )
    risks = identify_risks(pages, risk_client)
    assert risks[0].label == "Missing Information"
    assert risks[0].page == 2
    assert risks[0].suggested_question
