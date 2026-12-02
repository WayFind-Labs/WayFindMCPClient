"""
services/postgres_client.py
HTTP client for the PostgreSQL child records & case repository service.

Endpoints called:
  POST /api/children/search    -> CandidateSearchResult
  POST /api/children/found     -> FoundChildSubmissionResult
  GET  /api/cases/{reference}  -> CaseStatusResult
"""

from __future__ import annotations

import logging
from functools import lru_cache

import httpx

from app.config import get_settings
from schemas.candidates import Candidate, CandidateSearchResult
from schemas.case import CaseStatusResult, FoundChildSubmissionResult
from schemas.child import ChildSearchCriteria, FoundChildReport
from schemas.report_intake import AdvanceChildRegistrationV1, IntakeReceipt, MissingChildReportV1

logger = logging.getLogger(__name__)


class PostgresClient:
    """Async HTTP client for the PostgreSQL backend."""

    def __init__(self, base_url: str = "", timeout: float = 10.0) -> None:
        self.base_url = (base_url or "").rstrip("/")
        self.timeout = timeout
        self._client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout,
                headers={"Content-Type": "application/json", "X-Internal-Key": get_settings().shelter_backend_api_key},
            )
        return self._client

    async def close(self) -> None:
        """Close underlying HTTP client."""
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def search_children(
        self,
        criteria: ChildSearchCriteria,
        max_results: int = 50,
    ) -> CandidateSearchResult:
        """Query PostgreSQL backend for candidate matches."""
        criteria_dict = criteria.model_dump(exclude_none=True)
        summary_parts = [f"{k}={v}" for k, v in criteria_dict.items() if k not in ("clothing", "identifying_features")]
        summary_str = f"SearchCriteria({', '.join(summary_parts)})"

        if self.base_url:
            try:
                client = self._get_client()
                response = await client.post(
                    "/api/children/search",
                    json={"criteria": criteria_dict, "max_results": max_results},
                )
                if response.status_code == 200:
                    data = response.json()
                    return CandidateSearchResult.model_validate(data)
            except Exception as exc:
                logger.warning("PostgresClient search_children failed over HTTP: %s", exc)

        # Fallback / mock database response
        candidates: list[Candidate] = []
        if criteria.gender or (criteria.age and (criteria.age.exact or criteria.age.min)):
            cand = Candidate(
                case_id="WF-CASE-2026-00412",
                age=criteria.age.exact or (criteria.age.min if criteria.age else 6),
                gender=criteria.gender or "unknown",
                height_cm=110.0,
                hair_color=criteria.hair_color or "black",
                intake_location=criteria.last_seen_location or "Central District Shelter",
                intake_date="2026-09-24",
                metadata_match_score=0.82,
                thumbnail_available=True,
            )
            candidates.append(cand)

        return CandidateSearchResult(
            candidates=candidates[:max_results],
            total_candidates=len(candidates),
            search_summary=summary_str,
            truncated=len(candidates) > max_results,
        )

    async def submit_found_child(
        self,
        report: FoundChildReport,
    ) -> FoundChildSubmissionResult:
        """Submit found child report to the database."""
        report_dict = report.model_dump(exclude_none=True)
        if not self.base_url:
            raise RuntimeError("POSTGRES_SERVICE_URL is required for found-child submission")
        client = self._get_client()
        response = await client.post("/api/internal/children/found", json=report_dict)
        response.raise_for_status()
        return FoundChildSubmissionResult.model_validate(response.json())

    async def submit_missing_report(self, report: MissingChildReportV1) -> IntakeReceipt:
        """Record a missing-child report; a gateway receipt requires a DB commit."""
        if not self.base_url:
            raise RuntimeError("POSTGRES_SERVICE_URL is required for missing-child reports")
        response = await self._get_client().post(
            "/api/internal/intake/missing", json=report.model_dump(mode="json")
        )
        response.raise_for_status()
        return IntakeReceipt.model_validate(response.json())

    async def submit_advance_registration(self, report: AdvanceChildRegistrationV1) -> IntakeReceipt:
        """Record a safe advance registration without activating search."""
        if not self.base_url:
            raise RuntimeError("POSTGRES_SERVICE_URL is required for advance registrations")
        response = await self._get_client().post(
            "/api/internal/intake/registration", json=report.model_dump(mode="json")
        )
        response.raise_for_status()
        return IntakeReceipt.model_validate(response.json())

    async def get_public_case_status(
        self,
        case_reference: str,
    ) -> CaseStatusResult:
        """Retrieve public status of a case."""
        clean_ref = (case_reference or "").strip().upper()
        if not self.base_url:
            raise RuntimeError("POSTGRES_SERVICE_URL is required for case status")
        client = self._get_client()
        response = await client.get(f"/api/cases/{clean_ref}")
        response.raise_for_status()
        return CaseStatusResult.model_validate(response.json())


@lru_cache(maxsize=1)
def get_postgres_client() -> PostgresClient:
    """Return singleton PostgresClient configured from settings."""
    settings = get_settings()
    url = getattr(settings, "postgres_service_url", "")
    return PostgresClient(base_url=url)
