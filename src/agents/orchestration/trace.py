"""Typed in-memory Tier 3 trace and bound accounting (P4-04 / T3-FR-17/18).

Governed by:
    INV-1: the trace records persona interpretation only; it feeds no Tier 1/2
        calculation.
    INV-6: every model call is visible as a gateway attempt record.
    T3-FR-17: correlation id, per-persona attempts (provider, latency, usage,
        cost, repair used), provider events, divergence input/output, confidence
        proxy + value, and outcome + reasons.
    T3-FR-18: call, token, time, and cost bounds are recorded and enforced.
    D4-06: the trace is returned in memory only; no durable storage in Phase 4.

No field holds raw prompt or completion text. ``ProviderAttemptEvent`` is
reconstructed from the gateway's sanitized ``PersonaAttempt`` metadata, so the
trace does not depend on parsing gateway log lines.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.agents.orchestration.escalation import (
    EscalationReason,
    PersonaFailureReason,
    Tier3Status,
)
from src.agents.persona_worker import PersonaAttempt, PersonaResult
from src.agents.prompts.digest import PersonaKey
from src.gateway.contracts import (
    GatewayErrorCategory,
    ProviderUsage,
)
from src.schemas.evidence_bundle import PersonaVerdict

#: Canonical persona order for deterministic trace and report rendering.
CANONICAL_ORDER: tuple[PersonaKey, ...] = ("cro", "growth", "capital")

#: Bound names that can be breached (T3-FR-18).
BoundName = Literal["gateway_calls", "tokens", "time", "cost"]


class ProviderAttemptEvent(BaseModel):
    """Sanitized record of one gateway attempt (T3-FR-17).

    Mirrors the gateway's redacted provider-event payload without a wall-clock
    timestamp, so the trace stays deterministic under fixed settings. Raw
    prompt and completion content is never included.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    persona: PersonaKey
    attempt: int = Field(ge=1, le=2)
    provider: str | None = None
    model: str | None = None
    latency_ms: float | None = Field(default=None, ge=0.0)
    usage: ProviderUsage | None = None
    cost_usd: float | None = Field(default=None, ge=0.0)
    fallback_used: bool = False
    finish_reason: str | None = None
    error_category: GatewayErrorCategory | None = None


class PersonaTrace(BaseModel):
    """Per-persona outcome and attempt accounting for the trace."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    persona: PersonaKey
    verdict: PersonaVerdict | None = None
    failure_reason: PersonaFailureReason | None = None
    attempts: tuple[PersonaAttempt, ...] = ()
    repair_used: bool = False


class Tier3Bounds(BaseModel):
    """Measured usage against the configured per-report caps (T3-FR-18)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    gateway_calls: int = Field(ge=0)
    max_gateway_calls: int = Field(ge=1)
    total_tokens: int = Field(ge=0)
    max_tokens_per_persona: int = Field(ge=1)
    elapsed_s: float = Field(ge=0.0)
    max_elapsed_s: float = Field(gt=0.0)
    total_cost_usd: float | None = Field(default=None, ge=0.0)
    cost_cap_usd: float = Field(gt=0.0)
    cost_unknown: bool = False
    breached: tuple[BoundName, ...] = ()


class Tier3Trace(BaseModel):
    """In-memory machine-readable trace for one Tier 3 report (D4-06)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    correlation_id: str = Field(min_length=1)
    persona_results: tuple[PersonaTrace, ...]
    provider_events: tuple[ProviderAttemptEvent, ...] = ()
    divergence_inputs: tuple[PersonaVerdict, ...] = ()
    divergence: float | None = Field(default=None, ge=0.0, le=1.0)
    divergence_threshold: float = Field(ge=0.0, le=1.0)
    tier1_confidence_proxy: str = Field(min_length=1)
    tier1_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    status: Tier3Status
    reasons: tuple[EscalationReason, ...]
    human_review_required: bool
    cost_unknown: bool
    bounds: Tier3Bounds


def ordered_results(
    results: dict[PersonaKey, PersonaResult],
) -> tuple[PersonaResult | None, ...]:
    """Return results in canonical persona order; missing slots stay ``None``."""
    return tuple(results.get(persona) for persona in CANONICAL_ORDER)


def build_trace(
    *,
    correlation_id: str,
    results: dict[PersonaKey, PersonaResult],
    divergence: float | None,
    divergence_threshold: float,
    tier1_confidence_proxy: str,
    tier1_confidence: float | None,
    status: Tier3Status,
    reasons: tuple[EscalationReason, ...],
    human_review_required: bool,
    cost_unknown: bool,
    bounds: Tier3Bounds,
) -> Tier3Trace:
    """Assemble the immutable trace from the completed graph state."""
    ordered = ordered_results(results)
    persona_traces = tuple(
        PersonaTrace(
            persona=persona,
            verdict=result.verdict if result is not None else None,
            failure_reason=(
                result.failure_reason
                if result is not None
                else PersonaFailureReason.GATEWAY_FAILURE
            ),
            attempts=result.attempts if result is not None else (),
            repair_used=result.repair_used if result is not None else False,
        )
        for persona, result in zip(CANONICAL_ORDER, ordered, strict=True)
    )
    provider_events = tuple(
        ProviderAttemptEvent(
            persona=persona,
            attempt=attempt.attempt,
            provider=attempt.provider,
            model=attempt.model,
            latency_ms=attempt.latency_ms,
            usage=attempt.usage,
            cost_usd=attempt.cost_usd,
            fallback_used=attempt.fallback_used,
            finish_reason=attempt.finish_reason,
            error_category=attempt.error_category,
        )
        for persona, result in zip(CANONICAL_ORDER, ordered, strict=True)
        if result is not None
        for attempt in result.attempts
    )
    divergence_inputs = tuple(
        result.verdict
        for result in ordered
        if result is not None and result.verdict is not None
    )
    return Tier3Trace(
        correlation_id=correlation_id,
        persona_results=persona_traces,
        provider_events=provider_events,
        divergence_inputs=divergence_inputs,
        divergence=divergence,
        divergence_threshold=divergence_threshold,
        tier1_confidence_proxy=tier1_confidence_proxy,
        tier1_confidence=tier1_confidence,
        status=status,
        reasons=reasons,
        human_review_required=human_review_required,
        cost_unknown=cost_unknown,
        bounds=bounds,
    )
