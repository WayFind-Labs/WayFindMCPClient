"""Private MCP tools for report-only intakes; no search or match side effects."""

from schemas.report_intake import AdvanceChildRegistrationV1, IntakeReceipt, MissingChildReportV1
from services.postgres_client import get_postgres_client


async def submit_missing_child_report(report: MissingChildReportV1) -> IntakeReceipt:
    return await get_postgres_client().submit_missing_report(report)


async def submit_advance_registration(report: AdvanceChildRegistrationV1) -> IntakeReceipt:
    return await get_postgres_client().submit_advance_registration(report)
