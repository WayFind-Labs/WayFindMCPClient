"""Opt-in synthetic full flow through gateway, agent, MCP and Neon.

Start MCP on :9000, agent with ENABLE_REPORT_ONLY_INTAKES=true on :8000,
and gateway on :8001 before running this test. Test rows are deleted afterward.
"""

import os
from uuid import NAMESPACE_URL, uuid5

import asyncpg
import httpx
import pytest

from app.config import get_settings


@pytest.mark.asyncio
@pytest.mark.parametrize("kind,opening,expected_prefix,table", [
    (
        "missing",
        "My child is missing. Please record a report. I am the guardian, Synthetic Guardian. "
        "My phone is +92 300 1234567. The child's name is Synthetic Child, age 7. "
        "I last saw them at Synthetic Test Park in Karachi about an hour ago. "
        "They wore a blue shirt and have a small scar on the left eyebrow.",
        "WF-MISSING-", "missing_child_reports",
    ),
    (
        "registration",
        "I want to register my child in advance. I am Synthetic Guardian and my phone is "
        "+92 300 1234567. My child's name is Synthetic Child, age 7. "
        "They have a small scar on the left eyebrow.",
        "WF-REGISTER-", "advance_child_registrations",
    ),
])
async def test_live_report_only_flow(kind, opening, expected_prefix, table):
    if os.environ.get("WAYFIND_RUN_LIVE_TESTS") != "1":
        pytest.skip("Set WAYFIND_RUN_LIVE_TESTS=1 for the full synthetic flow")
    settings = get_settings()
    if not settings.database_url:
        pytest.skip("DATABASE_URL is not configured")

    submission_id = None
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8001", timeout=45) as client:
        created = await client.post("/api/sessions")
        created.raise_for_status()
        session = created.json()
        path = f"/api/sessions/{session['session_id']}/messages"
        headers = {"Authorization": f"Bearer {session['token']}"}
        try:
            initial = await client.post(path, json={"content": opening}, headers=headers)
            initial.raise_for_status()
            events = initial.json()
            assert events and events[0]["type"] != "error", events
            replies = {
                "relationship": "I am the child's guardian.",
                "full name": "My full name is Synthetic Guardian.",
                "phone number": "My phone number is +92 300 1234567.",
                "last seen": "I last saw the child about an hour ago at Synthetic Test Park in Karachi.",
                "child's name": "The child's name is Synthetic Child.",
                "old is the child": "The child is 7 years old.",
                "wearing": "The child wore a blue shirt.",
                "distinguishing": "A small scar on the left eyebrow.",
            }
            for _ in range(10):
                if events[0]["type"] == "request_confirmation":
                    break
                assert events[0]["type"] == "assistant_message", events
                question = events[0]["content"].lower()
                reply = next((answer for phrase, answer in replies.items() if phrase in question), None)
                assert reply, events
                followed = await client.post(path, json={"content": reply}, headers=headers)
                followed.raise_for_status()
                events = followed.json()
            assert events[0]["type"] == "request_confirmation", events
            draft_id = events[0]["draft_id"]
            submission_id = str(uuid5(NAMESPACE_URL, f"wayfind-{kind}:{session['session_id']}:{draft_id}"))
            snapshot = await client.get(
                f"/api/sessions/{session['session_id']}/snapshot", headers=headers
            )
            snapshot.raise_for_status()
            assert snapshot.json()[0]["type"] == "request_confirmation"

            confirmed = await client.post(path, json={"form_data": {
                "confirm_report_only": True, "draft_id": draft_id,
            }}, headers=headers)
            confirmed.raise_for_status()
            receipt = confirmed.json()[0]
            assert receipt["type"] == "submission_complete", confirmed.json()
            assert receipt["record_id"].startswith(expected_prefix)
            assert "300 1234567" not in confirmed.text

            repeated = await client.post(path, json={"form_data": {
                "confirm_report_only": True, "draft_id": draft_id,
            }}, headers=headers)
            repeated.raise_for_status()
            assert repeated.json()[0]["record_id"] == receipt["record_id"]

            private = await client.get(
                f"/api/internal/intake/{kind}/{receipt['record_id']}",
                headers={"X-Internal-Key": settings.shelter_backend_api_key},
            )
            private.raise_for_status()
            assert private.json()["report"]["child_name"] == "Synthetic Child"
        finally:
            if submission_id:
                conn = await asyncpg.connect(settings.database_url)
                try:
                    await conn.execute(f"DELETE FROM {table} WHERE submission_id=$1", submission_id)
                finally:
                    await conn.close()
