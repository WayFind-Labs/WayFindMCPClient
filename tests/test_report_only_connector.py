"""The report-only connector never turns a failed write into a receipt."""

from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest

from mcp_client.client import WayfindMCPClient
from schemas.report_intake import AdvanceChildRegistrationV1, MissingChildReportV1
from services.postgres_client import PostgresClient


def _missing() -> MissingChildReportV1:
    return MissingChildReportV1(
        submission_id="synthetic-missing-001",
        reporter_name="Synthetic Guardian",
        reporter_phone="+92 300 1234567",
        relationship_to_child="guardian",
        child_name="Synthetic Child",
        last_seen_location="Synthetic Karachi park",
        last_seen_time_unknown=True,
    )


def _registration() -> AdvanceChildRegistrationV1:
    return AdvanceChildRegistrationV1(
        submission_id="synthetic-registration-001",
        guardian_name="Synthetic Guardian",
        guardian_phone="+92 300 1234567",
        child_name="Synthetic Child",
        child_age=7,
    )


@pytest.mark.asyncio
async def test_postgres_connector_uses_only_private_report_routes():
    calls = []

    def handle(request):
        calls.append((request.url.path, request.headers.get("x-internal-key"), request.content))
        prefix = "WF-MISSING" if request.url.path.endswith("/missing") else "WF-REGISTER"
        return httpx.Response(200, json={
            "case_reference": f"{prefix}-12345678",
            "submitted_at": datetime.now(UTC).isoformat(),
            "status": "recorded",
            "message": "Recorded.",
        })

    client = PostgresClient("http://gateway.internal")
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(handle), base_url=client.base_url)
    try:
        missing = await client.submit_missing_report(_missing())
        registration = await client.submit_advance_registration(_registration())
        assert missing.case_reference.startswith("WF-MISSING-")
        assert registration.case_reference.startswith("WF-REGISTER-")
        assert [call[0] for call in calls] == [
            "/api/internal/intake/missing", "/api/internal/intake/registration"
        ]
        assert b"synthetic-missing-001" in calls[0][2]
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_report_connector_fails_closed_on_gateway_error():
    client = PostgresClient("http://gateway.internal")
    client._client = httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(503)), base_url=client.base_url
    )
    try:
        with pytest.raises(httpx.HTTPStatusError):
            await client.submit_missing_report(_missing())
        with pytest.raises(httpx.HTTPStatusError):
            await client.submit_advance_registration(_registration())
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_mcp_connector_requires_real_receipt():
    mcp = WayfindMCPClient(mcp_server=SimpleNamespace(
        submit_missing_child_report=lambda **_: None,
        submit_advance_registration=lambda **_: None,
    ))
    with pytest.raises(RuntimeError, match="valid backend receipt"):
        await mcp.submit_missing_child_report(_missing())
    with pytest.raises(RuntimeError, match="valid backend receipt"):
        await mcp.submit_advance_registration(_registration())
