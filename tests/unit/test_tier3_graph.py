"""End-to-end Tier 3 orchestration tests with a fake gateway (P4-04 / Stage 4).

Covers the Stage 4 gate: all three outcomes offline, numeric traceability,
trace completeness, exactly three LLM nodes, no peer context, and bounds that
stop rather than truncate. No provider SDK, network, or live model is used.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from src.agents.orchestration.escalation import (
    EscalationReason,
    PersonaFailureReason,
)
from src.agents.orchestration.graph import (
    build_tier3_graph,
    converge_results,
    run_tier3,
)
from src.agents.orchestration.report import build_report
from src.agents.persona_worker import PersonaResult
from src.agents.prompts.digest import PersonaKey
from src.config.loader import Tier3Config, load_params
from src.gateway.contracts import (
    GatewayError,
    GatewayErrorCategory,
    GatewayRequest,
    GatewayResult,
    ProviderUsage,
)
from src.schemas.evidence_bundle import EvidenceBundle, PersonaVerdict

FIXTURE_DIR = Path(__file__).parent.parent / "fixtures"
PARAMS = load_params("params.yaml")
TIER3 = PARAMS.tier3
THRESHOLDS = PARAMS.rating_thresholds
CORRELATION_ID = "corr-p4-04-stage4"
PERSONA_MARKER = re.compile(r'"persona": "(cro|growth|capital)"')


def load_bundle(filename: str = "sc_01_bundle.json") -> EvidenceBundle:
    """Load one recorded v2 evidence bundle fixture."""
    data: dict[str, Any] = json.loads(
        (FIXTURE_DIR / filename).read_text(encoding="utf-8")
    )
    data.pop("_fixture", None)
    data.pop("_version", None)
    return EvidenceBundle(**data)


def verdict_json(
    persona: str,
    *,
    recommendation: str = "conditional",
    lean: float = 0.0,
    confidence: float = 0.8,
    rationale: str | None = None,
    limitations: list[str] | None = None,
) -> str:
    """Build a schema-valid PersonaVerdict JSON string."""
    payload: dict[str, Any] = {
        "persona": persona,
        "recommendation": recommendation,
        "lean": lean,
        "confidence": confidence,
        "rationale": rationale or f"RATIONALE-{persona.upper()} auditable reasoning.",
    }
    if limitations is not None:
        payload["limitations"] = limitations
    return json.dumps(payload)


def agreed_replies() -> dict[str, str | GatewayError]:
    """Replies that converge: identical structure, zero divergence."""
    return {
        "cro": verdict_json("cro"),
        "growth": verdict_json("growth"),
        "capital": verdict_json("capital"),
    }


def diverged_replies() -> dict[str, str | GatewayError]:
    """Replies that span approve/conditional/reject, forcing escalation."""
    return {
        "cro": verdict_json("cro", recommendation="approve", lean=1.0),
        "growth": verdict_json("growth", recommendation="conditional", lean=0.0),
        "capital": verdict_json("capital", recommendation="reject", lean=-1.0),
    }


class PersonaGateway:
    """Per-persona scripted gateway double that records outbound requests."""

    def __init__(
        self,
        replies: dict[str, str | GatewayError],
        *,
        cost_usd: float | None = 0.0,
        completion_tokens: int = 20,
        latency_ms: float = 1.0,
    ) -> None:
        self.replies = replies
        self.cost_usd = cost_usd
        self.completion_tokens = completion_tokens
        self.latency_ms = latency_ms
        self.requests: list[GatewayRequest] = []

    def complete(self, request: GatewayRequest) -> GatewayResult:
        self.requests.append(request)
        match = PERSONA_MARKER.search(request.messages[0].content)
        persona = match.group(1) if match else "unknown"
        reply = self.replies[persona]
        if isinstance(reply, GatewayError):
            raise reply
        return GatewayResult(
            correlation_id=request.correlation_id,
            content=reply,
            provider="fake-provider",
            model="fake-model",
            latency_ms=self.latency_ms,
            usage=ProviderUsage(
                prompt_tokens=10,
                completion_tokens=self.completion_tokens,
                total_tokens=10 + self.completion_tokens,
            ),
            cost_usd=self.cost_usd,
        )


def run(gateway: PersonaGateway, config: Tier3Config = TIER3, *, clock=None):
    """Run the graph with the shared fixture bundle."""
    if clock is None:
        return run_tier3(
            load_bundle(),
            gateway,
            config,
            CORRELATION_ID,
            rating_thresholds=THRESHOLDS,
        )
    return run_tier3(
        load_bundle(),
        gateway,
        config,
        CORRELATION_ID,
        rating_thresholds=THRESHOLDS,
        clock=clock,
    )


def test_convergent_run_succeeds_with_report() -> None:
    gateway = PersonaGateway(agreed_replies())
    outcome = run(gateway)

    assert outcome.status == "success"
    assert outcome.reasons == ()
    assert outcome.human_review_required is False
    assert outcome.report is not None
    assert outcome.report.status == "success"
    assert len(gateway.requests) == 3


def test_divergent_run_escalates_with_flagged_report() -> None:
    gateway = PersonaGateway(diverged_replies())
    outcome = run(gateway)

    assert outcome.status == "escalate"
    assert outcome.reasons == (EscalationReason.DIVERGENCE_THRESHOLD,)
    assert outcome.human_review_required is True
    assert outcome.report is not None
    assert outcome.report.human_review_required is True
    assert "Human review required" in outcome.report.markdown
    assert "does not approve credit" in outcome.report.markdown
    assert len(outcome.trace.divergence_inputs) == 3
    assert outcome.trace.divergence is not None
    assert outcome.trace.divergence >= TIER3.divergence_threshold
    assert outcome.trace.status == "escalate"
    assert outcome.trace.reasons == outcome.reasons


def test_failed_persona_is_incomplete_without_report() -> None:
    replies = agreed_replies()
    replies["growth"] = GatewayError(
        GatewayErrorCategory.CONNECTION_ERROR, "provider down"
    )
    gateway = PersonaGateway(replies)
    outcome = run(gateway)

    assert outcome.status == "incomplete"
    assert outcome.reasons == (EscalationReason.GATEWAY_FAILURE,)
    assert outcome.human_review_required is True
    assert outcome.report is None
    growth = next(t for t in outcome.trace.persona_results if t.persona == "growth")
    assert growth.verdict is None
    assert growth.failure_reason == PersonaFailureReason.GATEWAY_FAILURE
    assert outcome.trace.divergence is None
    assert len(outcome.trace.divergence_inputs) == 2
    assert outcome.trace.status == "incomplete"
    assert outcome.trace.reasons == (EscalationReason.GATEWAY_FAILURE,)
    assert outcome.trace.bounds.gateway_calls == 3


def test_report_numbers_trace_to_bundle_and_trace_fields() -> None:
    bundle = load_bundle()
    outcome = run(PersonaGateway(agreed_replies()))
    report = outcome.report
    assert report is not None

    assert report.company_id == bundle.company_id
    assert report.pd == bundle.pd
    assert report.credit_rating == bundle.credit_rating
    assert bundle.pd_band is not None
    assert report.pd_band_p10 == bundle.pd_band.p10
    assert report.pd_band_p50 == bundle.pd_band.p50
    assert report.pd_band_p90 == bundle.pd_band.p90
    assert report.divergence == outcome.trace.divergence
    assert report.divergence_threshold == outcome.trace.divergence_threshold
    assert report.tier1_confidence == outcome.trace.tier1_confidence
    assert report.tier1_confidence_proxy == outcome.trace.tier1_confidence_proxy

    # Every rendered number is the fixed-precision form of a typed field.
    assert f"{bundle.pd:.6f}" in report.markdown
    assert f"{report.divergence:.6f}" in report.markdown
    assert f"{report.tier1_confidence:.6f}" in report.markdown


def test_trace_records_every_required_section() -> None:
    outcome = run(PersonaGateway(agreed_replies()))
    trace = outcome.trace

    assert trace.correlation_id == CORRELATION_ID
    assert [t.persona for t in trace.persona_results] == ["cro", "growth", "capital"]
    assert all(t.verdict is not None for t in trace.persona_results)
    assert len(trace.provider_events) == 3
    assert all(event.attempt == 1 for event in trace.provider_events)
    assert len(trace.divergence_inputs) == 3
    assert trace.divergence == 0.0
    assert trace.divergence_threshold == TIER3.divergence_threshold
    assert trace.tier1_confidence_proxy == TIER3.tier1_confidence_proxy
    assert trace.tier1_confidence is not None
    assert trace.status == outcome.status
    assert trace.reasons == outcome.reasons
    assert trace.human_review_required == outcome.human_review_required
    assert trace.bounds.gateway_calls == 3
    assert trace.bounds.breached == ()


def test_graph_has_exactly_three_llm_nodes_and_no_peer_context() -> None:
    gateway = PersonaGateway(agreed_replies())
    graph = build_tier3_graph(gateway, TIER3, THRESHOLDS)
    nodes = set(graph.get_graph().nodes) - {"__start__", "__end__"}

    assert {"cro", "growth", "capital", "converge", "report"} == nodes

    outcome = run(gateway)
    assert outcome.status == "success"
    assert len(gateway.requests) == 3

    peer_markers = {'"persona": "cro"', '"persona": "growth"', '"persona": "capital"'}
    for request in gateway.requests:
        system = request.messages[0].content
        present = {marker for marker in peer_markers if marker in system}
        assert len(present) == 1
        for text in (message.content for message in request.messages):
            for marker in ("RATIONALE-CRO", "RATIONALE-GROWTH", "RATIONALE-CAPITAL"):
                assert marker not in text


def test_missing_persona_result_is_incomplete_and_never_reported() -> None:
    """Falsification: drop one persona from fan-in and no report may exist."""
    bundle = load_bundle()
    cro = PersonaVerdict.model_validate_json(verdict_json("cro"))
    growth = PersonaVerdict.model_validate_json(verdict_json("growth"))

    results: dict[PersonaKey, PersonaResult] = {
        "cro": PersonaResult(persona="cro", verdict=cro),
        "growth": PersonaResult(persona="growth", verdict=growth),
    }
    divergence, confidence, escalation, bounds = converge_results(
        bundle=bundle,
        results=results,
        config=TIER3,
        rating_thresholds=THRESHOLDS,
        elapsed_s=0.5,
    )

    assert divergence is None
    assert confidence is not None
    assert escalation.status == "incomplete"
    assert escalation.reasons == (EscalationReason.GATEWAY_FAILURE,)
    assert bounds.breached == ()

    with pytest.raises(ValueError, match="no report"):
        build_report(
            bundle,
            (cro, growth),
            escalation,
            divergence=0.0,
            divergence_threshold=TIER3.divergence_threshold,
            tier1_confidence=1.0,
            tier1_confidence_proxy=TIER3.tier1_confidence_proxy,
        )


@pytest.mark.parametrize(
    ("updates", "expected_bound", "cost_usd", "completion_tokens"),
    [
        ({"max_gateway_calls_per_report": 2}, "gateway_calls", 0.0, 20),
        ({"max_tokens_per_persona": 5}, "tokens", 0.0, 20),
        ({"cost_cap_usd_per_report": 0.001}, "cost", 0.01, 20),
    ],
)
def test_exceeded_bounds_stop_with_incomplete_and_no_report(
    updates: dict[str, object],
    expected_bound: str,
    cost_usd: float | None,
    completion_tokens: int,
) -> None:
    config = TIER3.model_copy(update=updates)
    gateway = PersonaGateway(
        agreed_replies(),
        cost_usd=cost_usd,
        completion_tokens=completion_tokens,
    )
    outcome = run(gateway, config)

    assert outcome.status == "incomplete"
    assert EscalationReason.BOUND_EXCEEDED in outcome.reasons
    assert outcome.report is None
    assert expected_bound in outcome.trace.bounds.breached


def test_wall_clock_bound_stops_with_incomplete_and_no_report() -> None:
    times = iter([100.0, 161.0])
    outcome = run(PersonaGateway(agreed_replies()), clock=lambda: next(times))

    assert outcome.status == "incomplete"
    assert EscalationReason.BOUND_EXCEEDED in outcome.reasons
    assert outcome.report is None
    assert "time" in outcome.trace.bounds.breached


def test_unknown_cost_escalates_and_is_never_recorded_as_zero() -> None:
    outcome = run(PersonaGateway(agreed_replies(), cost_usd=None))

    assert outcome.status == "escalate"
    assert outcome.reasons == (EscalationReason.COST_UNKNOWN,)
    assert outcome.human_review_required is True
    assert outcome.report is not None
    assert outcome.trace.cost_unknown is True
    assert outcome.trace.bounds.cost_unknown is True
    assert outcome.trace.bounds.total_cost_usd is None


def test_partial_cost_knowledge_does_not_report_a_partial_total() -> None:
    class MixedCostGateway(PersonaGateway):
        def complete(self, request: GatewayRequest) -> GatewayResult:
            result = super().complete(request)
            match = PERSONA_MARKER.search(request.messages[0].content)
            if match is not None and match.group(1) == "growth":
                return result.model_copy(update={"cost_usd": None})
            return result

    outcome = run(MixedCostGateway(agreed_replies(), cost_usd=0.01))

    assert outcome.status == "escalate"
    assert EscalationReason.COST_UNKNOWN in outcome.reasons
    assert outcome.trace.bounds.cost_unknown is True
    assert outcome.trace.bounds.total_cost_usd is None


def test_report_quotes_rationale_verbatim_and_lists_limitations() -> None:
    replies = agreed_replies()
    replies["cro"] = verdict_json(
        "cro",
        rationale="CRO verbatim rationale with a distinct marker.",
        limitations=["covenant_flags unavailable"],
    )
    outcome = run(PersonaGateway(replies))
    report = outcome.report
    assert report is not None

    cro = next(block for block in report.personas if block.persona == "cro")
    assert cro.rationale == "CRO verbatim rationale with a distinct marker."
    assert "CRO verbatim rationale with a distinct marker." in report.markdown
    assert "covenant_flags unavailable" in report.markdown


def test_report_rendering_is_deterministic() -> None:
    first = run(PersonaGateway(agreed_replies()))
    second = run(PersonaGateway(agreed_replies()))

    assert first.report is not None
    assert second.report is not None
    assert first.report.markdown == second.report.markdown
    assert first.report.model_dump() == second.report.model_dump()


def test_two_persona_averaged_report_is_impossible() -> None:
    bundle = load_bundle()
    cro = PersonaVerdict.model_validate_json(verdict_json("cro"))
    growth = PersonaVerdict.model_validate_json(verdict_json("growth"))

    replies = agreed_replies()
    replies["capital"] = GatewayError(
        GatewayErrorCategory.CONNECTION_ERROR, "provider down"
    )
    outcome = run(PersonaGateway(replies))
    assert outcome.status == "incomplete"
    assert outcome.report is None

    from src.agents.orchestration.escalation import (
        EscalationResult,
    )

    non_incomplete = EscalationResult(
        status="escalate",
        reasons=(EscalationReason.DIVERGENCE_THRESHOLD,),
        human_review_required=True,
    )
    with pytest.raises(ValueError, match="exactly 3 verdicts"):
        build_report(
            bundle,
            (cro, growth),
            non_incomplete,
            divergence=0.5,
            divergence_threshold=TIER3.divergence_threshold,
            tier1_confidence=1.0,
            tier1_confidence_proxy=TIER3.tier1_confidence_proxy,
        )
