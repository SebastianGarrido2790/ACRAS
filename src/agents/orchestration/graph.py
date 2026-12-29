"""Static Tier 3 LangGraph orchestration (P4-04 / T3-T13..T3-T15).

Governed by:
    INV-1: persona interpretation is a terminal layer; nothing here feeds a
        Tier 1/2 calculation.
    INV-2: every node reads the single typed ``EvidenceBundle``.
    INV-6: persona nodes call ``GatewayService`` only through the worker.
    INV-9/INV-10: escalation always requires human review on divergence or
        failure, and no outcome approves credit.
    T3-FR-05/10/13: static three-way fan-out, deterministic convergence, typed
        outcome.
    T3-FR-16: ``incomplete`` yields no report.
    T3-FR-17: the in-memory trace is assembled after the graph run.
    T3-FR-18: call, token, time, and cost bounds are enforced at fan-in.
    D4-04: LangGraph, pinned in the ``tier3`` dependency group.

The graph is static: ``START`` fan-out to CRO, Growth, and Capital, a join into
the deterministic convergence node, then the report node. There are exactly
three LLM nodes and no agent-to-agent edges. Stage 0 verified that LangGraph
1.2.19 executes sibling nodes concurrently under sync ``invoke``; no async
gateway change is required.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from typing import Annotated, Any, Protocol, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, model_validator

from src.agents.orchestration.divergence import compute_divergence
from src.agents.orchestration.escalation import (
    EscalationInputs,
    EscalationReason,
    EscalationResult,
    PersonaFailure,
    PersonaFailureReason,
    Tier3Status,
    evaluate_escalation,
)
from src.agents.orchestration.report import Tier3Report, build_report
from src.agents.orchestration.tier1_confidence import compute_tier1_confidence
from src.agents.orchestration.trace import (
    CANONICAL_ORDER,
    BoundName,
    Tier3Bounds,
    Tier3Trace,
    build_trace,
    ordered_results,
)
from src.agents.persona_worker import GatewayCompleter, PersonaResult
from src.agents.persona_worker import run as run_persona
from src.agents.prompts.digest import PersonaKey
from src.config.loader import RatingThreshold, Tier3Config
from src.schemas.evidence_bundle import EvidenceBundle, PersonaVerdict


def _merge_persona_results(
    left: dict[PersonaKey, PersonaResult] | None,
    right: dict[PersonaKey, PersonaResult],
) -> dict[PersonaKey, PersonaResult]:
    """Merge concurrent persona-node writes keyed by persona."""
    merged: dict[PersonaKey, PersonaResult] = dict(left or {})
    merged.update(right)
    return merged


class _Tier3StateRequired(TypedDict):
    """Inputs every node may read; present from the first invocation."""

    bundle: EvidenceBundle
    correlation_id: str
    persona_results: Annotated[dict[PersonaKey, PersonaResult], _merge_persona_results]


class Tier3State(_Tier3StateRequired, total=False):
    """Typed graph state; persona nodes read only the shared bundle."""

    divergence: float | None
    tier1_confidence: float | None
    escalation: EscalationResult
    bounds: Tier3Bounds
    report: Tier3Report | None


class Tier3Outcome(BaseModel):
    """Typed end-to-end result. Deliberately carries no approval field."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Tier3Status
    reasons: tuple[EscalationReason, ...]
    report: Tier3Report | None
    trace: Tier3Trace
    human_review_required: bool

    @model_validator(mode="after")
    def report_matches_status(self) -> Tier3Outcome:
        """Keep ``report is None`` exactly equivalent to ``incomplete``."""
        if self.status == "incomplete":
            if self.report is not None:
                raise ValueError("An incomplete outcome must not carry a report.")
            if not self.human_review_required:
                raise ValueError("An incomplete outcome must require human review.")
        else:
            if self.report is None:
                raise ValueError(f"A {self.status} outcome requires a report.")
            if self.report.status != self.status:
                raise ValueError("Report status must match the outcome status.")
        return self


class _StateNode(Protocol):
    """A sync graph node over ``Tier3State`` (named parameter for LangGraph)."""

    def __call__(self, state: Tier3State) -> dict[str, object]: ...


def _persona_node(
    persona: PersonaKey,
    gateway: GatewayCompleter,
    config: Tier3Config,
    event_sink: StageEventSink | None = None,
) -> _StateNode:
    """Create one thin persona node over ``persona_worker.run``.

    Phase 8 M2: emits `persona_started`/`persona_finished` around the
    unchanged worker call (observation only — never affects the verdict).
    """

    def node(state: Tier3State) -> dict[str, object]:
        _emit(event_sink, "persona_started", persona=persona)
        result = run_persona(
            persona,
            state["bundle"],
            gateway,
            config,
            state["correlation_id"],
        )
        _emit(
            event_sink,
            "persona_finished",
            persona=persona,
            outcome=(
                "verdict" if result.verdict is not None else "failed"
            ),
            recommendation=(
                result.verdict.recommendation if result.verdict is not None else None
            ),
            repair_used=result.repair_used,
            attempts=len(result.attempts),
        )
        return {"persona_results": {persona: result}}

    return node


def _measure_bounds(
    results: dict[PersonaKey, PersonaResult],
    elapsed_s: float,
    config: Tier3Config,
) -> Tier3Bounds:
    """Measure one run against the configured caps (T3-FR-18)."""
    attempts = [
        attempt
        for result in ordered_results(results)
        if result is not None
        for attempt in result.attempts
    ]
    gateway_calls = len(attempts)
    total_tokens = sum(
        attempt.usage.total_tokens
        for attempt in attempts
        if attempt.usage is not None
    )
    token_breach = any(
        attempt.usage is not None
        and attempt.usage.completion_tokens > config.max_tokens_per_persona
        for attempt in attempts
    )
    known_costs = [
        attempt.cost_usd for attempt in attempts if attempt.cost_usd is not None
    ]
    cost_unknown = any(attempt.cost_usd is None for attempt in attempts)
    total_cost = (
        None if cost_unknown or not known_costs else sum(known_costs)
    )

    breached: list[BoundName] = []
    if gateway_calls > config.max_gateway_calls_per_report:
        breached.append("gateway_calls")
    if token_breach:
        breached.append("tokens")
    if elapsed_s > config.report_timeout_s:
        breached.append("time")
    if total_cost is not None and total_cost > config.cost_cap_usd_per_report:
        breached.append("cost")

    return Tier3Bounds(
        gateway_calls=gateway_calls,
        max_gateway_calls=config.max_gateway_calls_per_report,
        total_tokens=total_tokens,
        max_tokens_per_persona=config.max_tokens_per_persona,
        elapsed_s=elapsed_s,
        max_elapsed_s=config.report_timeout_s,
        total_cost_usd=total_cost,
        cost_cap_usd=config.cost_cap_usd_per_report,
        cost_unknown=cost_unknown,
        breached=tuple(breached),
    )


def converge_results(
    *,
    bundle: EvidenceBundle,
    results: dict[PersonaKey, PersonaResult],
    config: Tier3Config,
    rating_thresholds: Sequence[RatingThreshold],
    elapsed_s: float,
) -> tuple[float | None, float, EscalationResult, Tier3Bounds]:
    """Compute bounds, divergence, confidence, and the escalation outcome.

    Exposed separately from the graph node so the convergence decision can be
    tested (and falsified) without wiring a model.

    A missing persona result is treated as a gateway failure: a partial fan-in
    can never be mistaken for agreement.
    """
    bounds = _measure_bounds(results, elapsed_s, config)
    verdicts: list[PersonaVerdict] = []
    failures: list[PersonaFailure] = []
    for persona, result in zip(
        CANONICAL_ORDER, ordered_results(results), strict=True
    ):
        if result is None:
            failures.append(
                PersonaFailure(
                    persona=persona, reason=PersonaFailureReason.GATEWAY_FAILURE
                )
            )
        elif result.verdict is None:
            failures.append(
                PersonaFailure(
                    persona=persona,
                    reason=result.failure_reason
                    or PersonaFailureReason.GATEWAY_FAILURE,
                )
            )
        else:
            verdicts.append(result.verdict)

    tier1_confidence = compute_tier1_confidence(
        bundle,
        config.tier1_confidence_proxy,
        band_dispersion_ref=config.band_dispersion_ref,
        thresholds=rating_thresholds,
    )
    divergence = (
        compute_divergence(tuple(verdicts)) if len(verdicts) == 3 else None
    )
    fallback_used = any(
        attempt.fallback_used
        for result in ordered_results(results)
        if result is not None
        for attempt in result.attempts
    )
    escalation = evaluate_escalation(
        EscalationInputs(
            verdicts=tuple(verdicts),
            failures=tuple(failures),
            divergence=divergence if divergence is not None else 0.0,
            divergence_threshold=config.divergence_threshold,
            tier1_confidence=tier1_confidence,
            tier1_confidence_threshold=config.tier1_confidence_threshold,
            fallback_used=fallback_used,
            bound_breached=bool(bounds.breached),
            cost_unknown=bounds.cost_unknown,
        )
    )
    return divergence, tier1_confidence, escalation, bounds


def _converge_node(
    *,
    config: Tier3Config,
    rating_thresholds: Sequence[RatingThreshold],
    clock: Callable[[], float],
    started: float,
) -> _StateNode:
    """Create the deterministic convergence node."""

    def node(state: Tier3State) -> dict[str, object]:
        divergence, confidence, escalation, bounds = converge_results(
            bundle=state["bundle"],
            results=state.get("persona_results", {}),
            config=config,
            rating_thresholds=rating_thresholds,
            elapsed_s=clock() - started,
        )
        return {
            "divergence": divergence,
            "tier1_confidence": confidence,
            "escalation": escalation,
            "bounds": bounds,
        }

    return node


def _report_node(
    *,
    config: Tier3Config,
) -> _StateNode:
    """Create the deterministic report node; incomplete yields no report."""

    def node(state: Tier3State) -> dict[str, object]:
        escalation = state.get("escalation")
        if escalation is None:
            raise RuntimeError("Convergence did not produce an escalation outcome.")
        if escalation.status == "incomplete":
            return {"report": None}
        verdicts = tuple(
            result.verdict
            for result in ordered_results(state.get("persona_results", {}))
            if result is not None and result.verdict is not None
        )
        report = build_report(
            state["bundle"],
            verdicts,
            escalation,
            divergence=state.get("divergence") or 0.0,
            divergence_threshold=config.divergence_threshold,
            tier1_confidence=state.get("tier1_confidence") or 0.0,
            tier1_confidence_proxy=config.tier1_confidence_proxy,
        )
        return {"report": report}

    return node


def build_tier3_graph(
    gateway: GatewayCompleter,
    config: Tier3Config,
    rating_thresholds: Sequence[RatingThreshold],
    *,
    clock: Callable[[], float] = time.perf_counter,
    started: float | None = None,
    event_sink: StageEventSink | None = None,
) -> Any:
    """Compile the static fan-out -> convergence -> report graph."""
    start = clock() if started is None else started
    builder = StateGraph(Tier3State)
    for persona in CANONICAL_ORDER:
        builder.add_node(persona, _persona_node(persona, gateway, config, event_sink))
    builder.add_node(
        "converge",
        _converge_node(
            config=config,
            rating_thresholds=rating_thresholds,
            clock=clock,
            started=start,
        ),
    )
    builder.add_node("report", _report_node(config=config))

    for persona in CANONICAL_ORDER:
        builder.add_edge(START, persona)
        builder.add_edge(persona, "converge")
    builder.add_edge("converge", "report")
    builder.add_edge("report", END)
    return builder.compile()


StageEventSink = Callable[[str, dict[str, object]], None]


def _emit(sink: StageEventSink | None, event_type: str, **fields: object) -> None:
    """Observer-only notification; sink failures never affect the outcome."""
    if sink is None:
        return
    try:
        sink(event_type, fields)
    except Exception:  # pragma: no cover - observer must never break execution
        pass


def run_tier3(
    bundle: EvidenceBundle,
    gateway: GatewayCompleter,
    config: Tier3Config,
    correlation_id: str,
    *,
    rating_thresholds: Sequence[RatingThreshold],
    clock: Callable[[], float] = time.perf_counter,
    event_sink: StageEventSink | None = None,
) -> Tier3Outcome:
    """Run one bounded Tier 3 report and return the typed outcome and trace.

    Args:
        bundle: The shared validated evidence bundle.
        gateway: Any object with ``complete(GatewayRequest) -> GatewayResult``.
        config: Tier 3 bounds, thresholds, and calibration marker.
        correlation_id: Report correlation id.
        rating_thresholds: Ascending brackets for the rating-boundary proxy.
        clock: Monotonic clock used to measure the wall-clock bound.

    Returns:
        A ``Tier3Outcome``; ``report`` is present only for ``success`` and
        ``escalate``, and ``incomplete`` always carries reasons and no report.
    """
    graph = build_tier3_graph(
        gateway,
        config,
        rating_thresholds,
        clock=clock,
        started=clock(),
        event_sink=event_sink,
    )
    final = graph.invoke(
        {
            "bundle": bundle,
            "correlation_id": correlation_id,
            "persona_results": {},
        }
    )
    results: dict[PersonaKey, PersonaResult] = final.get("persona_results", {})
    escalation: EscalationResult = final["escalation"]
    bounds: Tier3Bounds = final["bounds"]
    trace = build_trace(
        correlation_id=correlation_id,
        results=results,
        divergence=final.get("divergence"),
        divergence_threshold=config.divergence_threshold,
        tier1_confidence_proxy=config.tier1_confidence_proxy,
        tier1_confidence=final.get("tier1_confidence"),
        status=escalation.status,
        reasons=escalation.reasons,
        human_review_required=escalation.human_review_required,
        cost_unknown=bounds.cost_unknown,
        bounds=bounds,
    )
    return Tier3Outcome(
        status=escalation.status,
        reasons=escalation.reasons,
        report=final.get("report"),
        trace=trace,
        human_review_required=escalation.human_review_required,
    )
