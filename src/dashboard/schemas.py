"""Typed response schemas for the Phase 6 dashboard API (P6-02).

Governed by:
    P6-02-FR-05: `/health` exposes readiness and governance metadata only.
    P6-02-FR-11 / INV-10: no response model carries an `approved` field.

Assessment, run, and reconstruction models are added with their routes in later
tasks; this module currently defines only the health contract so the factory and
its test surface stay small.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from src.dashboard.governance import GovernanceDisclosure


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


__all__ = ["ComponentHealth", "HealthResponse"]
