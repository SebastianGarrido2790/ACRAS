"""Typed response schemas for the Phase 6 dashboard API (P6-02).

Governed by:
    P6-02-FR-05: `/health` exposes readiness and governance metadata only.
    P6-02-FR-11 / INV-10: no response model carries an `approved` field.

Assessment, run, and reconstruction models are added with their routes in later
tasks; this module currently defines only the health contract so the factory and
its test surface stay small.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, computed_field

from src.agents.orchestration.escalation import Tier3Status
from src.agents.orchestration.report import Tier3Report
from src.assessment.models import AuditRecord, ExecutionMode
from src.dashboard.governance import GovernanceDisclosure, mode_badge


class ComponentHealth(BaseModel):
    """Readiness of one dependency, with a non-secret failure category."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    ready: bool
    detail: str | None = None


class HealthResponse(BaseModel):
    """`GET /health` payload: dependency readiness plus governance context."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    ready: bool
    audit_store: ComponentHealth
    scorer: ComponentHealth
    run_count: int | None = None
    governance: GovernanceDisclosure


__all__ = [
    "AssessmentResponse",
    "ComponentHealth",
    "ErrorResponse",
    "HealthResponse",
    "PresetListResponse",
    "PresetSummary",
    "ReconstructionResponse",
    "RunDetailResponse",
    "RunListResponse",
    "RunSummary",
    "TraceResponse",
]


class ErrorResponse(BaseModel):
    """Stable API error shape; never includes paths, prompts, or secrets."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    detail: str
    category: str


class PresetSummary(BaseModel):
    """One checked-in sample profile exposed to API clients and the UI."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    preset_id: str = Field(min_length=1)
    description: str = Field(min_length=1)
    profile: dict[str, Any]


class PresetListResponse(BaseModel):
    """`GET /api/v1/presets` payload."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    presets: tuple[PresetSummary, ...]


class RunSummary(BaseModel):
    """Non-secret, read-only projection of one stored audit record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: str = Field(min_length=1)
    created_at: datetime
    company_id: str = Field(min_length=1)
    status: Tier3Status
    human_review_required: bool
    execution_mode: ExecutionMode
    report_sha256: str | None = None
    reasons: tuple[str, ...] = ()

    @computed_field  # type: ignore[prop-decorator]
    @property
    def mode_badge(self) -> str:
        """Disclosed execution mode (`P6-02-FR-14`)."""
        return mode_badge(self.execution_mode)


class RunListResponse(BaseModel):
    """`GET /api/v1/runs` payload with its governance context."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    runs: tuple[RunSummary, ...]
    governance: GovernanceDisclosure


class AssessmentResponse(BaseModel):
    """`POST /api/v1/assessments` payload; no approval field exists."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: str = Field(min_length=1)
    status: Tier3Status
    human_review_required: bool
    execution_mode: ExecutionMode
    report_sha256: str | None = None
    report: Tier3Report | None = None
    governance: GovernanceDisclosure

    @computed_field  # type: ignore[prop-decorator]
    @property
    def mode_badge(self) -> str:
        """Disclosed execution mode (`P6-02-FR-14`)."""
        return mode_badge(self.execution_mode)


class RunDetailResponse(BaseModel):
    """`GET /api/v1/runs/{run_id}` payload with the verified report."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    run: RunSummary
    report: Tier3Report | None = None
    governance: GovernanceDisclosure


class TraceResponse(BaseModel):
    """`GET /api/v1/runs/{run_id}/trace` payload: the immutable record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    record: AuditRecord
    governance: GovernanceDisclosure

    @computed_field  # type: ignore[prop-decorator]
    @property
    def mode_badge(self) -> str:
        """Disclosed execution mode (`P6-02-FR-14`)."""
        return mode_badge(self.record.execution_mode)


class ReconstructionResponse(BaseModel):
    """Deterministic reconstruction result and SHA-256 verification status."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: str = Field(min_length=1)
    execution_mode: ExecutionMode
    verified: bool | None = None
    report_sha256: str | None = None
    report: Tier3Report | None = None
    governance: GovernanceDisclosure

    @computed_field  # type: ignore[prop-decorator]
    @property
    def mode_badge(self) -> str:
        """Disclosed execution mode (`P6-02-FR-14`)."""
        return mode_badge(self.execution_mode)
