from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from agent.dependencies import set_llm, set_mcp_client
from agent.graph import build_graph
from agent.nodes.report_only_intake import report_only_intake
from agent.state import Intent, initial_state
from mcp_client.llm import WayfindLLM, _ReportOnlyLLM


@pytest.mark.asyncio
async def test_missing_report_starts_with_emergency_action_and_one_question():
    llm = MagicMock(extract_report_only=AsyncMock(return_value={"_unknown_fields": []}))
    set_llm(llm)
    state = initial_state("synthetic-missing-session")
    state.update(intent=Intent.MISSING_CHILD, user_prompt="My child is missing")
    result = await report_only_intake(state)
    message = result["agent_events"][0]
    assert "call Karachi police at 15" in message["content"]
    assert "Where was the child last seen?" in message["content"]
    assert result["report_only_kind"] == "missing"
    assert result["report_only_draft_id"]
    assert result["report_only_last_question"] == "last_seen_location"


@pytest.mark.asyncio
async def test_advance_registration_states_limits_and_asks_child_name():
    llm = MagicMock(extract_report_only=AsyncMock(return_value={"_unknown_fields": []}))
    set_llm(llm)
    state = initial_state("synthetic-registration-session")
    state.update(intent=Intent.REGISTER_CHILD, user_prompt="Register my child")
    result = await report_only_intake(state)
    message = result["agent_events"][0]["content"]
    assert "does not verify guardianship" in message
    assert "What is the child's name?" in message
    assert result["report_only_kind"] == "registration"


@pytest.mark.asyncio
async def test_missing_review_requires_confirmation_and_returns_real_receipt():
    state = initial_state("synthetic-missing-session")
    state.update(
        intent=Intent.MISSING_CHILD,
        report_only_kind="missing",
        report_only_draft_id="draft-1",
        report_only_draft={
            "child_name": "Synthetic Child", "last_seen_location": "Synthetic Karachi park",
            "last_seen_time_description": "about an hour ago", "relationship_to_child": "guardian",
            "reporter_name": "Synthetic Guardian", "reporter_phone": "+92 300 1234567",
        },
        report_only_skipped=["age", "clothing", "identifying_features"],
        user_prompt="",
    )
    set_mcp_client(MagicMock())
    review = await report_only_intake(state)
    assert review["agent_events"][0]["type"] == "request_confirmation"
    assert "Synthetic Guardian" in review["agent_events"][0]["content"]
    state.update(review)
    state["agent_events"] = []
    state["last_form_data"] = {"confirm_report_only": True, "draft_id": "draft-1"}
    receipt = SimpleNamespace(case_reference="WF-MISSING-12345678", submitted_at=datetime.now(UTC))
    mcp = MagicMock(submit_missing_child_report=AsyncMock(return_value=receipt))
    set_mcp_client(mcp)
    committed = await report_only_intake(state)
    assert committed["report_only_reference"] == "WF-MISSING-12345678"
    assert committed["agent_events"][0]["type"] == "submission_complete"
    state.update(committed)
    state["agent_events"] = []
    await report_only_intake(state)
    mcp.submit_missing_child_report.assert_awaited_once()


@pytest.mark.asyncio
async def test_report_write_failure_keeps_draft_open():
    state = initial_state("synthetic-registration-session")
    state.update(
        intent=Intent.REGISTER_CHILD, report_only_kind="registration",
        report_only_draft_id="draft-2", user_prompt="",
        report_only_draft={
            "child_name": "Synthetic Child", "child_age": 7,
            "guardian_name": "Synthetic Guardian", "guardian_phone": "+92 300 1234567",
        },
        report_only_skipped=["identifying_features"],
        last_form_data={"confirm_report_only": True, "draft_id": "draft-2"},
    )
    set_mcp_client(MagicMock(submit_advance_registration=AsyncMock(side_effect=RuntimeError("db down"))))
    result = await report_only_intake(state)
    assert result["agent_events"][0]["type"] == "error"
    assert not result.get("report_only_reference")


@pytest.mark.asyncio
async def test_overage_registration_requests_correction_before_confirmation():
    state = initial_state("synthetic-overage-session")
    state.update(
        intent=Intent.REGISTER_CHILD, report_only_kind="registration",
        report_only_draft_id="draft-overage", user_prompt="",
        report_only_draft={
            "child_name": "Synthetic Adult", "child_age": 21,
            "guardian_name": "Synthetic Guardian", "guardian_phone": "+92 300 1234567",
        },
        report_only_skipped=["identifying_features"],
    )
    mcp = MagicMock(submit_advance_registration=AsyncMock())
    set_mcp_client(mcp)
    review = await report_only_intake(state)
    assert review["agent_events"][0]["type"] == "assistant_message"
    assert "18 or younger" in review["agent_events"][0]["content"]
    assert review["report_only_draft"]["child_age"] == 21

    state.update(review)
    state["agent_events"] = []
    state["last_form_data"] = {"confirm_report_only": True, "draft_id": "draft-overage"}
    rejected = await report_only_intake(state)
    assert rejected["agent_events"][0]["type"] == "error"
    assert "18 or younger" in rejected["agent_events"][0]["message"]
    mcp.submit_advance_registration.assert_not_awaited()


@pytest.mark.asyncio
async def test_graph_can_route_new_journey_without_old_search(monkeypatch):
    monkeypatch.setattr("agent.graph.get_settings", lambda: SimpleNamespace(
        enable_report_only_intakes=True, enable_deferred_features=False,
    ))
    set_llm(MagicMock(
        extract_intent=AsyncMock(return_value=SimpleNamespace(intent=Intent.MISSING_CHILD, confidence=0.99)),
        extract_report_only=AsyncMock(return_value={"_unknown_fields": []}),
    ))
    mcp = MagicMock()
    set_mcp_client(mcp)
    state = initial_state("synthetic-graph-session")
    state["user_prompt"] = "My child is missing"
    result = await build_graph().ainvoke(state)
    assert result["report_only_kind"] == "missing"
    assert "call Karachi police at 15" in result["agent_events"][0]["content"]
    mcp.search_child_records.assert_not_called()


@pytest.mark.asyncio
async def test_report_only_llm_uses_current_question_without_inventing_other_fields():
    captured = []

    async def invoke(messages):
        captured.extend(messages)
        return _ReportOnlyLLM(last_seen_location="Synthetic Karachi park")

    llm = WayfindLLM(provider="groq", api_key="")
    llm._llm = SimpleNamespace(with_structured_output=lambda *_args, **_kwargs: SimpleNamespace(ainvoke=invoke))
    result = await llm.extract_report_only("missing", {}, "Synthetic Karachi park", "last_seen_location")
    assert result == {"last_seen_location": "Synthetic Karachi park", "_unknown_fields": [], "_safety_topic": "none"}
    assert captured[0]["role"] == "system"
    assert "Current question field: last_seen_location" in captured[0]["content"]
    assert captured[1] == {"role": "user", "content": "Synthetic Karachi park"}


@pytest.mark.asyncio
async def test_dense_reply_rechecks_only_missing_required_facts():
    calls = []

    async def invoke(messages):
        calls.append(messages)
        if len(calls) == 1:
            return _ReportOnlyLLM(
                child_name="Synthetic Child", last_seen_location="Synthetic Park",
                relationship_to_child="father", reporter_name="Synthetic Father",
            )
        return _ReportOnlyLLM(reporter_phone="+92 300 1234567")

    llm = WayfindLLM(provider="groq", api_key="")
    llm._llm = SimpleNamespace(with_structured_output=lambda *_args, **_kwargs: SimpleNamespace(ainvoke=invoke))
    result = await llm.extract_report_only(
        "missing", {},
        "My child Synthetic Child went missing from Synthetic Park in Karachi. "
        "I am the father, Synthetic Father. My phone is +92 300 1234567. "
        "I last saw the child about an hour ago.",
        "last_seen_location",
    )
    assert len(calls) == 2
    assert "reporter_phone" in calls[1][0]["content"]
    assert result["reporter_phone"] == "+92 300 1234567"
    assert result["child_name"] == "Synthetic Child"


@pytest.mark.asyncio
async def test_unknown_child_name_requests_description_and_correction_updates_draft():
    llm = MagicMock(extract_report_only=AsyncMock(side_effect=[
        {"_unknown_fields": ["child_name"]},
        {"child_description": "Child with a blue shirt", "_unknown_fields": []},
        {"child_description": "Child with a red shirt", "_unknown_fields": []},
    ]))
    set_llm(llm)
    state = initial_state("synthetic-correction")
    state.update(intent=Intent.MISSING_CHILD, user_prompt="I don't know the child's name",
                 report_only_kind="missing", report_only_draft_id="draft-3",
                 report_only_last_question="child_name", report_only_draft={"last_seen_location": "Synthetic park"})
    first = await report_only_intake(state)
    assert first["report_only_last_question"] == "child_description"
    state.update(first)
    state.update(user_prompt="Child with a blue shirt", agent_events=[])
    second = await report_only_intake(state)
    assert second["report_only_draft"]["child_description"] == "Child with a blue shirt"
    state.update(second)
    state.update(user_prompt="Actually, a red shirt", agent_events=[])
    corrected = await report_only_intake(state)
    assert corrected["report_only_draft"]["child_description"] == "Child with a red shirt"


@pytest.mark.asyncio
async def test_safety_interruption_answers_and_preserves_active_question():
    set_llm(MagicMock(extract_report_only=AsyncMock(return_value={
        "_unknown_fields": [], "_safety_topic": "photo",
    })))
    state = initial_state("synthetic-safety")
    state.update(intent=Intent.MISSING_CHILD, user_prompt="Should I post a photo?",
                 report_only_kind="missing", report_only_draft_id="draft-4",
                 report_only_last_question="last_seen_location", report_only_draft={})
    result = await report_only_intake(state)
    assert "do not post" in result["agent_events"][0]["content"]
    assert "Where was the child last seen?" in result["agent_events"][0]["content"]
    assert result["report_only_last_question"] == "last_seen_location"
