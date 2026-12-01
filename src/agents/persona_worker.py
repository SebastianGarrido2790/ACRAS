"""One bounded persona invocation: prompt -> gateway -> validated verdict (P4-02).

Governed by:
    INV-1 (ADR-001): persona output never feeds a Tier 1/2 calculation.
    INV-5 (ADR-005): every persona call uses ``temperature=0.0``; temperature is
        never used to manufacture divergence.
    INV-6 (ADR-006): every model call routes through ``GatewayService``; this
        module imports no provider SDK and no provider adapter.
    INV-8 (ADR-008): the personas remain CRO / Growth / Capital.
    T3-FR-05: a persona is built from the shared bundle plus its own rubric only.
    T3-FR-06: ``json_mode=True``, ``temperature=0.0``, configured token bound.
    T3-FR-07: at most one bounded repair; a second invalid output fails loudly
        and is never coerced, defaulted, or dropped.
    T3-FR-08: missing required evidence forces a ``limitations`` entry.
    ``plan.md`` §4: typed result with failure reason and attempt metadata.

The worker is the only place that turns provider text into a ``PersonaVerdict``.
It retains no raw completion text in its result, so an invalid reply is not
echoed into logs, traces, or a repair prompt.
"""

from __future__ import annotations

from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.agents.orchestration.escalation import PersonaFailureReason
from src.agents.prompts import capital, cro, growth
from src.agents.prompts.digest import PersonaKey
from src.config.loader import Tier3Config
from src.gateway.contracts import (
    GatewayError,
    GatewayErrorCategory,
    GatewayMessage,
    GatewayMessageRole,
    GatewayRequest,
    GatewayResult,
    ProviderUsage,
)
from src.schemas.evidence_bundle import EvidenceBundle, PersonaVerdict
from src.schemas.persona_verdict import (
    PersonaVerdictValidationError,
    parse_persona_verdict,
    with_bounded_repair,
)

#: T3-FR-07 permits exactly one repair re-ask.
MAX_REPAIRS: int = 1

#: Repair note. It states the failure class only; it never echoes invalid output.
REPAIR_NOTE: str = (
    "The previous reply did not match the required JSON schema or omitted a "
    "required limitations entry. Return only the corrected JSON object; do not "
    "repeat the invalid reply."
)


class GatewayCompleter(Protocol):
    """Minimal gateway surface the worker needs; ``GatewayService`` satisfies it."""

    def complete(self, request: GatewayRequest) -> GatewayResult: ...


class PersonaAttempt(BaseModel):
    """Sanitized metadata for one provider attempt; never raw completion text."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    attempt: int = Field(ge=1, le=2)
    provider: str | None = None
    model: str | None = None
    latency_ms: float | None = Field(default=None, ge=0.0)
    usage: ProviderUsage | None = None
    cost_usd: float | None = Field(default=None, ge=0.0)
    fallback_used: bool = False
    finish_reason: str | None = None
    error_category: GatewayErrorCategory | None = None


class PersonaResult(BaseModel):
    """Outcome of one persona invocation: a verdict or a typed failure."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    persona: PersonaKey
    verdict: PersonaVerdict | None = None
    failure_reason: PersonaFailureReason | None = None
    attempts: tuple[PersonaAttempt, ...] = ()
    repair_used: bool = False

    @model_validator(mode="after")
    def exactly_one_outcome(self) -> PersonaResult:
        """Require exactly one of a valid verdict or a failure reason."""
        if (self.verdict is None) == (self.failure_reason is None):
            raise ValueError("A persona result carries exactly one of verdict or failure_reason.")
        if self.verdict is not None and self.verdict.persona != self.persona:
            raise ValueError("A verdict's persona must match the result persona.")
        return self


class _PersonaModule(Protocol):
    def build_messages(self, bundle: EvidenceBundle) -> list[GatewayMessage]: ...

    def missing_required(self, bundle: EvidenceBundle) -> list[str]: ...


_PERSONA_MODULES: dict[PersonaKey, _PersonaModule] = {
    "cro": cro,
    "growth": growth,
    "capital": capital,
}


def run(
    persona: PersonaKey,
    bundle: EvidenceBundle,
    gateway: GatewayCompleter,
    config: Tier3Config,
    correlation_id: str,
    *,
    max_repairs: int = MAX_REPAIRS,
) -> PersonaResult:
    """Run one persona with a single bounded schema repair.

    Args:
        persona: Canonical persona key.
        bundle: The shared evidence bundle (no peer verdicts are read).
        gateway: Any object with ``complete(GatewayRequest) -> GatewayResult``.
        config: Tier 3 bounds (token cap); temperature is fixed at ``0.0``.
        correlation_id: Report correlation id carried on the gateway request.
        max_repairs: Must equal the approved one-repair budget.

    Returns:
        A ``PersonaResult`` carrying either a validated verdict or a typed
        failure reason plus attempt metadata. A second invalid output is never
        coerced into a verdict.

    Raises:
        ValueError: If ``max_repairs`` differs from the approved budget.
    """
    if max_repairs != MAX_REPAIRS:
        raise ValueError(
            f"Tier 3 allows exactly {MAX_REPAIRS} repair; got max_repairs={max_repairs}."
        )

    module = _PERSONA_MODULES[persona]
    base_messages = module.build_messages(bundle)
    missing = module.missing_required(bundle)
    attempts: list[PersonaAttempt] = []

    def call() -> str:
        attempt_no = len(attempts) + 1
        messages = list(base_messages)
        if attempt_no > 1:
            messages.append(GatewayMessage(role=GatewayMessageRole.USER, content=REPAIR_NOTE))
        request = GatewayRequest(
            correlation_id=correlation_id,
            messages=messages,
            max_tokens=config.max_tokens_per_persona,
            temperature=0.0,
            json_mode=True,
        )
        try:
            result = gateway.complete(request)
        except GatewayError as error:
            attempts.append(_attempt_from_error(error, attempt_no))
            raise
        attempts.append(_attempt_from_result(result, attempt_no))
        return result.content

    def parse(content: str) -> PersonaVerdict:
        verdict = parse_persona_verdict(content)
        if verdict.persona != persona:
            raise PersonaVerdictValidationError(
                f"Verdict persona {verdict.persona!r} does not match {persona!r}."
            )
        if missing and not verdict.limitations:
            raise PersonaVerdictValidationError(
                "Verdict omitted a limitations entry for missing evidence: " + ", ".join(missing)
            )
        return verdict

    try:
        verdict = with_bounded_repair(call, parse, max_repairs=max_repairs)
    except GatewayError as error:
        reason = (
            PersonaFailureReason.GATEWAY_TIMEOUT
            if error.category == GatewayErrorCategory.TIMEOUT_ERROR
            else PersonaFailureReason.GATEWAY_FAILURE
        )
        return _failure(persona, reason, attempts)
    except PersonaVerdictValidationError:
        return _failure(persona, PersonaFailureReason.INVALID_AFTER_REPAIR, attempts)

    return PersonaResult(
        persona=persona,
        verdict=verdict,
        attempts=tuple(attempts),
        repair_used=len(attempts) > 1,
    )


def _failure(
    persona: PersonaKey,
    reason: PersonaFailureReason,
    attempts: list[PersonaAttempt],
) -> PersonaResult:
    return PersonaResult(
        persona=persona,
        failure_reason=reason,
        attempts=tuple(attempts),
        repair_used=len(attempts) > 1,
    )


def _attempt_from_result(result: GatewayResult, attempt: int) -> PersonaAttempt:
    return PersonaAttempt(
        attempt=attempt,
        provider=result.provider,
        model=result.model,
        latency_ms=result.latency_ms,
        usage=result.usage,
        cost_usd=result.cost_usd,
        fallback_used=result.fallback_used,
        finish_reason=result.finish_reason,
    )


def _attempt_from_error(error: GatewayError, attempt: int) -> PersonaAttempt:
    return PersonaAttempt(
        attempt=attempt,
        provider=error.provider,
        error_category=error.category,
    )
