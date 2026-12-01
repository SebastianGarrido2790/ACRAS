"""Unit tests for one persona invocation (P4-02 / T3-T10..T3-T12).

All tests use a fake gateway: no provider SDK, network, or live model is
contacted. See ``test_persona_isolation.py`` for the structural isolation and
provider-import checks.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from src.agents.orchestration.escalation import PersonaFailureReason
from src.agents.persona_worker import REPAIR_NOTE, PersonaResult, run
from src.agents.prompts.digest import PersonaKey
from src.config.loader import Tier3Config
from src.gateway.contracts import (
    GatewayError,
    GatewayErrorCategory,
    GatewayRequest,
    GatewayResult,
    ProviderUsage,
)

FIXTURE_DIR = Path(__file__).parent.parent / "fixtures"

CONFIG = Tier3Config(
    divergence_threshold=0.35,
    tier1_confidence_threshold=0.4,
    tier1_confidence_proxy="rating_boundary_margin",
    band_dispersion_ref=1.0,
    max_tokens_per_persona=512,
    max_gateway_calls_per_report=6,
    report_timeout_s=60.0,
    cost_cap_usd_per_report=1.0,
    calibration="provisional-phase5",
)

CORRELATION_ID = "corr-p4-02-test"


def load_bundle(filename: str):
    """Load one recorded v2 evidence bundle fixture."""
    data: dict[str, Any] = json.loads((FIXTURE_DIR / filename).read_text(encoding="utf-8"))
    data.pop("_fixture", None)
    data.pop("_version", None)
    from src.schemas.evidence_bundle import EvidenceBundle

    return EvidenceBundle(**data)


def verdict_json(
    persona: str,
    *,
    recommendation: str = "conditional",
    lean: float = 0.0,
    confidence: float = 0.5,
    rationale: str = "Evidence supports a conditional view under this mandate.",
    limitations: list[str] | None = None,
) -> str:
    """Build a schema-valid PersonaVerdict JSON string."""
    payload: dict[str, Any] = {
        "persona": persona,
        "recommendation": recommendation,
        "lean": lean,
        "confidence": confidence,
        "rationale": rationale,
    }
    if limitations is not None:
        payload["limitations"] = limitations
    return json.dumps(payload)


class FakeGateway:
    """Scripted gateway double that records every outbound request."""

    def __init__(self, replies: list[str | GatewayError]) -> None:
        self.replies = list(replies)
        self.requests: list[GatewayRequest] = []

    def complete(self, request: GatewayRequest) -> GatewayResult:
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, GatewayError):
            raise reply
        return GatewayResult(
            correlation_id=request.correlation_id,
            content=reply,
            provider="fake-provider",
            model="fake-model",
            latency_ms=12.5,
            usage=ProviderUsage(prompt_tokens=10, completion_tokens=20, total_tokens=30),
            cost_usd=0.0,
        )


@pytest.mark.parametrize("persona", ["cro", "growth", "capital"])
def test_request_shape_is_uniform_across_personas(persona: PersonaKey) -> None:
    gateway = FakeGateway([verdict_json(persona)])
    result = run(persona, load_bundle("sc_01_bundle.json"), gateway, CONFIG, CORRELATION_ID)

    assert result.verdict is not None
    assert len(gateway.requests) == 1
    request = gateway.requests[0]
    assert request.correlation_id == CORRELATION_ID
    assert request.json_mode is True
    assert request.temperature == 0.0
    assert request.max_tokens == CONFIG.max_tokens_per_persona
    assert len(request.messages) == 2
    assert request.messages[0].role == "system"
    assert request.messages[1].role == "user"
    assert persona in request.messages[0].content
    assert "EVIDENCE DIGEST" in request.messages[1].content


def test_success_returns_verdict_and_attempt_metadata() -> None:
    gateway = FakeGateway([verdict_json("cro")])
    result = run("cro", load_bundle("sc_01_bundle.json"), gateway, CONFIG, CORRELATION_ID)

    assert isinstance(result, PersonaResult)
    assert result.verdict is not None
    assert result.verdict.persona == "cro"
    assert result.failure_reason is None
    assert result.repair_used is False
    assert len(result.attempts) == 1
    attempt = result.attempts[0]
    assert attempt.attempt == 1
    assert attempt.provider == "fake-provider"
    assert attempt.model == "fake-model"
    assert attempt.latency_ms == 12.5
    assert attempt.cost_usd == 0.0


def test_one_bounded_repair_recovers() -> None:
    gateway = FakeGateway(["not json", verdict_json("cro")])
    result = run("cro", load_bundle("sc_01_bundle.json"), gateway, CONFIG, CORRELATION_ID)

    assert result.verdict is not None
    assert result.failure_reason is None
    assert result.repair_used is True
    assert len(result.attempts) == 2
    assert [a.attempt for a in result.attempts] == [1, 2]
    assert len(gateway.requests) == 2
    repair_request = gateway.requests[1]
    assert len(repair_request.messages) == 3
    assert repair_request.messages[-1].role == "user"
    assert repair_request.messages[-1].content == REPAIR_NOTE
    assert repair_request.temperature == 0.0
    assert repair_request.json_mode is True


def test_repair_note_never_echoes_invalid_output() -> None:
    invalid = "RAW-INVALID-OUTPUT-SHOULD-NOT-ECHO"
    gateway = FakeGateway([invalid, verdict_json("cro")])
    run("cro", load_bundle("sc_01_bundle.json"), gateway, CONFIG, CORRELATION_ID)

    for request in gateway.requests:
        for message in request.messages:
            assert invalid not in message.content


def test_double_invalid_output_fails_without_coercion() -> None:
    gateway = FakeGateway(["{bad", '{"persona": "cro"}'])
    result = run("cro", load_bundle("sc_01_bundle.json"), gateway, CONFIG, CORRELATION_ID)

    assert result.verdict is None
    assert result.failure_reason == PersonaFailureReason.INVALID_AFTER_REPAIR
    assert result.repair_used is True
    assert len(result.attempts) == 2
    assert len(gateway.requests) == 2


def test_missing_required_evidence_forces_limitations_entry() -> None:
    bundle = load_bundle("sc_04_bundle.json")
    gateway = FakeGateway(
        [
            verdict_json("growth", limitations=[]),
            verdict_json(
                "growth",
                limitations=["revenue_growth_rate is not available"],
            ),
        ]
    )
    result = run("growth", bundle, gateway, CONFIG, CORRELATION_ID)

    assert result.verdict is not None
    assert result.repair_used is True
    assert result.verdict.limitations
    assert "revenue_growth_rate" in gateway.requests[0].messages[1].content


def test_missing_required_evidence_still_fails_without_limitations() -> None:
    bundle = load_bundle("sc_04_bundle.json")
    gateway = FakeGateway(
        [verdict_json("capital", limitations=[]), verdict_json("capital", limitations=[])]
    )
    result = run("capital", bundle, gateway, CONFIG, CORRELATION_ID)

    assert result.verdict is None
    assert result.failure_reason == PersonaFailureReason.INVALID_AFTER_REPAIR


def test_mismatched_persona_output_is_rejected() -> None:
    gateway = FakeGateway([verdict_json("growth"), verdict_json("growth")])
    result = run("cro", load_bundle("sc_01_bundle.json"), gateway, CONFIG, CORRELATION_ID)

    assert result.verdict is None
    assert result.failure_reason == PersonaFailureReason.INVALID_AFTER_REPAIR


def test_gateway_failure_is_typed_and_not_repaired() -> None:
    gateway = FakeGateway([GatewayError(GatewayErrorCategory.CONNECTION_ERROR, "provider down")])
    result = run("cro", load_bundle("sc_01_bundle.json"), gateway, CONFIG, CORRELATION_ID)

    assert result.verdict is None
    assert result.failure_reason == PersonaFailureReason.GATEWAY_FAILURE
    assert len(gateway.requests) == 1
    assert result.attempts[0].error_category == GatewayErrorCategory.CONNECTION_ERROR


def test_gateway_timeout_is_typed() -> None:
    gateway = FakeGateway([GatewayError(GatewayErrorCategory.TIMEOUT_ERROR, "timed out")])
    result = run("cro", load_bundle("sc_01_bundle.json"), gateway, CONFIG, CORRELATION_ID)

    assert result.failure_reason == PersonaFailureReason.GATEWAY_TIMEOUT


def test_repair_budget_cannot_be_widened() -> None:
    gateway = FakeGateway([verdict_json("cro")])
    with pytest.raises(ValueError, match="exactly 1 repair"):
        run(
            "cro",
            load_bundle("sc_01_bundle.json"),
            gateway,
            CONFIG,
            CORRELATION_ID,
            max_repairs=2,
        )
    assert gateway.requests == []


def test_worker_does_not_retain_raw_completion_text() -> None:
    marker = "RAW-COMPLETION-TEXT"
    gateway = FakeGateway([verdict_json("cro", rationale=f"{marker} is a valid rationale.")])
    result = run("cro", load_bundle("sc_01_bundle.json"), gateway, CONFIG, CORRELATION_ID)

    assert result.verdict is not None
    serialized = result.model_dump_json()
    assert "fake-provider" in serialized
    assert REPAIR_NOTE not in serialized
    assert "content" not in result.model_dump()
