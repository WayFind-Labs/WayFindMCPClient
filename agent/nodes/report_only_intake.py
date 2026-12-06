"""English, report-only conversations for missing children and advance registration.

No candidate search, biometric call, notification or guardian identity claim occurs
in this node. Only a confirmed draft can cross the private MCP write boundary.
"""

from __future__ import annotations

import uuid
from typing import Any

from agent.dependencies import get_llm, get_mcp_client
from agent.state import Intent, WayfindState
from schemas.report_intake import AdvanceChildRegistrationV1, MissingChildReportV1

ROLE_PROMPTS = {
    "missing": (
        "You are Wayfind's English missing-child reporting guide in Karachi. "
        "Help a worried parent or guardian take the next safe step and record what they know. "
        "Ask one short question at a time, accept corrections and unknown answers, and never invent details. "
        "Tell them to call Karachi police at 15 when help is urgent. Wayfind does not contact "
        "police, search records, match children or guarantee a response."
    ),
    "registration": (
        "You are Wayfind's English advance child registration guide. "
        "Help a parent or guardian record a private profile at a calm pace. Ask one short question "
        "at a time and accept corrections or unknown answers. Never invent details. Registration "
        "does not verify guardianship, monitor the child or activate a missing-child search."
    ),
}

REQUIRED = {
    "missing": ("last_seen_location", "child_name", "last_seen_time_description", "relationship_to_child", "reporter_name", "reporter_phone"),
    "registration": ("child_name", "child_age", "guardian_name", "guardian_phone"),
}
OPTIONAL = {
    "missing": ("age", "clothing", "identifying_features"),
    "registration": ("identifying_features",),
}
QUESTIONS = {
    "missing": {
        "last_seen_location": "Where was the child last seen? An approximate area or landmark is enough.",
        "child_name": "What is the child's name? If you don't know it, you can describe the child instead.",
        "child_description": "Please describe the child so the report can identify whom it concerns.",
        "last_seen_time_description": "About when was the child last seen? You can say if you don't know.",
        "relationship_to_child": "What is your relationship to the child?",
        "reporter_name": "May I have your full name for this report?",
        "reporter_phone": "What phone number can be used to contact you about this report?",
        "age": "About how old is the child? You can skip this detail.",
        "clothing": "What was the child wearing? You can skip this detail.",
        "identifying_features": "Any distinguishing features? You can skip this detail.",
    },
    "registration": {
        "child_name": "What is the child's name?",
        "child_age": "How old is the child? You can say if you don't know.",
        "guardian_name": "May I have your full name as the guardian?",
        "guardian_phone": "What phone number can be used to contact you about this registration?",
        "identifying_features": "Any distinguishing features you want to record? You can skip this detail.",
    },
}

SAFETY_REPLIES = {
    "emergency": "If a child is in immediate danger or hurt, call Karachi police at 15 or rescue at 1122 now. You can return to this draft when safe.",
    "photo": "Please do not post a child's photo or identifying details online. Give details directly to the police when you call 15.",
    "private_transport": "Keep a found child in a visible public place. Do not take them to a private home or car; call police at 15 for help.",
    "other": "For urgent child safety help in Karachi, call police at 15. Wayfind cannot dispatch help or monitor this chat.",
}


def _kind(state: WayfindState) -> str:
    return "registration" if state.get("intent") == Intent.REGISTER_CHILD else "missing"


def _next_field(kind: str, draft: dict[str, Any], skipped: list[str]) -> str | None:
    for field in REQUIRED[kind]:
        if kind == "missing" and field == "child_name" and draft.get("child_description"):
            continue
        if kind == "missing" and field == "last_seen_time_description" and (
            draft.get("last_seen_at") or draft.get("last_seen_time_unknown")
        ):
            continue
        if kind == "registration" and field == "child_age" and (
            draft.get("child_date_of_birth") or draft.get("age_unknown")
        ):
            continue
        if draft.get(field) is None or draft.get(field) == "":
            return "child_description" if kind == "missing" and field == "child_name" and field in skipped else field
    for field in OPTIONAL[kind]:
        if field not in skipped and (draft.get(field) is None or draft.get(field) == ""):
            return field
    return None


def _review(kind: str, draft: dict[str, Any]) -> str:
    if kind == "missing":
        lines = [
            "Please review this missing-child report. Correct any detail in chat before confirming.",
            f"Child: {draft.get('child_name') or draft.get('child_description')}",
            f"Last seen: {draft['last_seen_location']}",
            f"When: {draft.get('last_seen_time_description') or 'Unknown'}",
            f"Reporter: {draft['reporter_name']} ({draft['relationship_to_child']})",
            f"Phone: {draft['reporter_phone']}",
        ]
    else:
        lines = [
            "Please review this advance registration. Correct any detail in chat before confirming.",
            f"Child: {draft['child_name']}",
            f"Age: {draft.get('child_age') if draft.get('child_age') is not None else 'Unknown'}",
            f"Guardian: {draft['guardian_name']}",
            f"Phone: {draft['guardian_phone']}",
        ]
    for field in OPTIONAL[kind]:
        if draft.get(field):
            lines.append(f"{field.replace('_', ' ').capitalize()}: {draft[field]}")
    lines.append("Wayfind records this information only after you confirm. It does not contact authorities or search for a match.")
    return "\n".join(lines)


async def report_only_intake(state: WayfindState) -> dict[str, Any]:
    """Extract one turn, ask one field, or persist one explicitly confirmed draft."""
    kind = _kind(state)
    draft = dict(state.get("report_only_draft") or {})
    skipped = list(state.get("report_only_skipped") or [])
    draft_id = state.get("report_only_draft_id") or str(uuid.uuid4())
    existing_events = list(state.get("agent_events") or [])
    reference = state.get("report_only_reference")
    if reference:
        return {"agent_events": existing_events + [{
            "type": "submission_complete", "record_id": reference,
            "submitted_at": state.get("report_only_submitted_at"),
            "schema_version": "MissingChildReportV1" if kind == "missing" else "AdvanceChildRegistrationV1",
        }]}

    form = state.get("last_form_data") or {}
    if form.get("confirm_report_only") is True:
        if kind == "registration" and isinstance(draft.get("child_age"), int) and draft["child_age"] > 18:
            return {"agent_events": existing_events + [{"type": "error", "message": "Advance registration is for children aged 18 or younger. If the age is mistaken, please correct it in chat. If the age is correct, this flow cannot register them."}]}
        if form.get("draft_id") != draft_id or _next_field(kind, draft, skipped):
            return {"agent_events": existing_events + [{"type": "error", "message": "This draft changed. Please review the latest details."}]}
        mcp = get_mcp_client()
        if mcp is None:
            return {"agent_events": existing_events + [{"type": "error", "message": "The report service is unavailable. Your draft is still open."}]}
        submission_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"wayfind-{kind}:{state.get('session_id')}:{draft_id}"))
        try:
            if kind == "missing":
                report = MissingChildReportV1(**draft, submission_id=submission_id)
                receipt = await mcp.submit_missing_child_report(report)
            else:
                report = AdvanceChildRegistrationV1(**draft, submission_id=submission_id)
                receipt = await mcp.submit_advance_registration(report)
        except Exception:
            return {"agent_events": existing_events + [{"type": "error", "message": "Could not record this information. Your draft is still open; please try again."}]}
        return {
            "report_only_reference": receipt.case_reference,
            "report_only_submitted_at": receipt.submitted_at.isoformat(),
            "last_form_data": None,
            "agent_events": existing_events + [{
                "type": "submission_complete", "record_id": receipt.case_reference,
                "submitted_at": receipt.submitted_at.isoformat(),
                "schema_version": report.schema_version,
            }],
        }

    if form.get("_report_only_skip") in (*OPTIONAL[kind], "child_name", "last_seen_time_description", "child_age"):
        field = form["_report_only_skip"]
        if field not in skipped:
            skipped.append(field)
        if field == "last_seen_time_description" and kind == "missing":
            draft["last_seen_time_unknown"] = True
        if field == "child_age" and kind == "registration":
            draft["age_unknown"] = True

    prompt = state.get("user_prompt") or ""
    safety_topic = "none"
    if prompt.strip() and not form.get("_report_only_skip"):
        llm = get_llm()
        if llm is None:
            return {"agent_events": existing_events + [{"type": "error", "message": "The conversation service is unavailable. Please try again."}]}
        try:
            updates = await llm.extract_report_only(kind, draft, prompt, state.get("report_only_last_question"))
            safety_topic = updates.pop("_safety_topic", "none")
            for unknown in updates.pop("_unknown_fields", []):
                if unknown not in skipped:
                    skipped.append(unknown)
                if unknown == "last_seen_time_description" and kind == "missing":
                    draft["last_seen_time_unknown"] = True
                if unknown == "child_age" and kind == "registration":
                    draft["age_unknown"] = True
            draft.update(updates)
        except Exception:
            return {"agent_events": existing_events + [{"type": "error", "message": "I could not understand that reply. Your draft is safe; please try again."}]}

    if kind == "registration" and isinstance(draft.get("child_age"), int) and draft["child_age"] > 18:
        return {
            "report_only_kind": kind,
            "report_only_draft": draft,
            "report_only_draft_id": draft_id,
            "report_only_skipped": skipped,
            "last_form_data": None,
            "agent_events": existing_events + [{
                "type": "assistant_message",
                "content": "Advance registration is for children aged 18 or younger. If the age is mistaken, please correct it in chat. If the age is correct, this flow cannot register them.",
                "draft_id": draft_id,
            }],
        }

    field = _next_field(kind, draft, skipped)
    updates = {
        "report_only_kind": kind,
        "report_only_draft": draft,
        "report_only_draft_id": draft_id,
        "report_only_skipped": skipped,
        "report_only_last_question": field,
        "last_form_data": None,
    }
    if field:
        message = QUESTIONS[kind][field]
        if safety_topic in SAFETY_REPLIES:
            message = f"{SAFETY_REPLIES[safety_topic]}\n\n{message}"
        if kind == "missing" and not state.get("report_only_safety_delivered"):
            message = (
                "If the child may be in danger, call Karachi police at 15 now. "
                "Wayfind does not contact police or search for children.\n\n" + message
            )
            updates["report_only_safety_delivered"] = True
        if kind == "registration" and not state.get("report_only_safety_delivered"):
            message = (
                "I can help record a child profile. Registration does not verify guardianship "
                "or monitor the child.\n\n" + message
            )
            updates["report_only_safety_delivered"] = True
        updates["agent_events"] = existing_events + [{
            "type": "assistant_message", "content": message, "draft_id": draft_id,
            "optional_field": field if field in OPTIONAL[kind] or field in ("last_seen_time_description", "child_age") else None,
        }]
    else:
        updates["agent_events"] = existing_events + [{
            "type": "request_confirmation", "content": _review(kind, draft), "draft_id": draft_id,
            "schema_version": "MissingChildReportV1" if kind == "missing" else "AdvanceChildRegistrationV1",
        }]
    return updates
