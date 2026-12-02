"""Opt-in live Groq check for report-only extraction and safety classification."""

import os

import pytest

from app.config import get_settings
from mcp_client.llm import WayfindLLM


@pytest.mark.asyncio
async def test_live_report_only_extracts_location_and_safety_topic():
    if os.environ.get("WAYFIND_RUN_LIVE_TESTS") != "1":
        pytest.skip("Set WAYFIND_RUN_LIVE_TESTS=1 for live Groq checks")
    settings = get_settings()
    if not settings.groq_api_key:
        pytest.skip("GROQ_API_KEY is not configured")
    llm = WayfindLLM(provider="groq", api_key=settings.groq_api_key, model=settings.llm_model)
    location = await llm.extract_report_only(
        "missing", {}, "I last saw my child at the synthetic test park in Karachi.",
        "last_seen_location",
    )
    assert "park" in location.get("last_seen_location", "").lower()
    assert location.get("reporter_phone") is None
    assert location.get("_safety_topic") == "none"

    safety = await llm.extract_report_only(
        "missing", {"last_seen_location": "Synthetic test park"},
        "Should I post the child's photo online?", "child_name",
    )
    assert safety.get("_safety_topic") == "photo"
    assert safety.get("child_name") is None


@pytest.mark.asyncio
async def test_live_missing_report_extracts_multiple_explicit_facts():
    if os.environ.get("WAYFIND_RUN_LIVE_TESTS") != "1":
        pytest.skip("Set WAYFIND_RUN_LIVE_TESTS=1 for live Groq checks")
    settings = get_settings()
    if not settings.groq_api_key:
        pytest.skip("GROQ_API_KEY is not configured")
    llm = WayfindLLM(provider="groq", api_key=settings.groq_api_key, model=settings.llm_model)
    details = await llm.extract_report_only(
        "missing", {},
        "I am the child's guardian. My full name is Synthetic Guardian. My phone is +92 300 1234567. "
        "My child is Synthetic Child, age 7. I last saw them at Synthetic Test Park "
        "in Karachi about an hour ago. They wore a blue shirt.",
        "last_seen_location",
    )
    assert details.get("relationship_to_child") == "guardian"
    assert details.get("reporter_name") == "Synthetic Guardian"
    assert details.get("reporter_phone") == "+92 300 1234567"
    assert details.get("child_name") == "Synthetic Child"
    assert details.get("age") == 7
    assert "park" in details.get("last_seen_location", "").lower()


@pytest.mark.asyncio
async def test_live_colloquial_report_and_terse_correction():
    if os.environ.get("WAYFIND_RUN_LIVE_TESTS") != "1":
        pytest.skip("Set WAYFIND_RUN_LIVE_TESTS=1 for live Groq checks")
    settings = get_settings()
    if not settings.groq_api_key:
        pytest.skip("GROQ_API_KEY is not configured")
    llm = WayfindLLM(provider="groq", api_key=settings.groq_api_key, model=settings.llm_model)
    details = await llm.extract_report_only(
        "missing", {},
        "My daughter is missing. I'm her father, Synthetic Father. Call me at +92 300 1234567. "
        "Her name is Synthetic Child, she's 7. Last saw her near Synthetic Test Park, "
        "Gulshan-e-Iqbal, Karachi, about an hour ago. Blue shirt, white shoes.",
        "last_seen_location",
    )
    assert details.get("reporter_name") == "Synthetic Father"
    assert details.get("relationship_to_child") in {"father", "parent"}
    assert details.get("reporter_phone") == "+92 300 1234567"
    assert details.get("child_name") == "Synthetic Child"
    assert details.get("age") == 7
    assert "park" in details.get("last_seen_location", "").lower()
    assert details.get("last_seen_time_description")
    assert "blue" in details.get("clothing", "").lower()

    corrected = await llm.extract_report_only(
        "missing", details, "Actually, red shirt, not blue.", "identifying_features",
    )
    assert "red" in corrected.get("clothing", "").lower()


@pytest.mark.asyncio
async def test_live_registration_extracts_multiple_explicit_facts():
    if os.environ.get("WAYFIND_RUN_LIVE_TESTS") != "1":
        pytest.skip("Set WAYFIND_RUN_LIVE_TESTS=1 for live Groq checks")
    settings = get_settings()
    if not settings.groq_api_key:
        pytest.skip("GROQ_API_KEY is not configured")
    llm = WayfindLLM(provider="groq", api_key=settings.groq_api_key, model=settings.llm_model)
    details = await llm.extract_report_only(
        "registration", {},
        "Please register my child Synthetic Child, age 7. I am her guardian, "
        "Synthetic Guardian. My phone is +92 300 1234567. She has a small scar "
        "above her left eyebrow.",
        "child_name",
    )
    assert details.get("child_name") == "Synthetic Child"
    assert details.get("child_age") == 7
    assert details.get("guardian_name") == "Synthetic Guardian"
    assert details.get("guardian_phone") == "+92 300 1234567"
    assert "scar" in details.get("identifying_features", "").lower()
