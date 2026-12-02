"""Agent-side copy of the gateway's versioned report-only wire contract."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class MissingChildReportV1(BaseModel):
    schema_version: Literal["MissingChildReportV1"] = "MissingChildReportV1"
    submission_id: str
    reporter_name: str
    reporter_phone: str
    relationship_to_child: str
    child_name: str | None = None
    child_description: str | None = None
    age: int | None = Field(default=None, ge=0, le=18)
    clothing: str | None = None
    identifying_features: str | None = None
    last_seen_location: str
    last_seen_at: datetime | None = None
    last_seen_time_description: str | None = None
    last_seen_time_unknown: bool = False
    confirmation: Literal[True] = True


class AdvanceChildRegistrationV1(BaseModel):
    schema_version: Literal["AdvanceChildRegistrationV1"] = "AdvanceChildRegistrationV1"
    submission_id: str
    guardian_name: str
    guardian_phone: str
    child_name: str
    child_age: int | None = Field(default=None, ge=0, le=18)
    child_date_of_birth: datetime | None = None
    age_unknown: bool = False
    identifying_features: str | None = None
    confirmation: Literal[True] = True


class IntakeReceipt(BaseModel):
    case_reference: str
    submitted_at: datetime
    status: str
    message: str
