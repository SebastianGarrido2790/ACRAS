"""Bounded Tier 3 candidate runner tests with a fake gateway (P5-03 / Stage 4).

No provider SDK, network, credential, or live model is used. The fake gateway
returns schema-valid verdicts or a typed ``GatewayError`` so the runner's
completeness, cost, fallback, bound, and refusal behavior is exercised offline.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pytest

import scripts.evaluate_tier3_candidate as candidate_module
from scripts.evaluate_tier3_candidate import (
    AGGREGATE_COST_STOP_USD,
    APPROVED_MAX_COST_PER_CASE_USD,
    APPROVED_MAX_GATEWAY_CALLS_PER_CASE,
    APPROVED_MAX_SECONDS_PER_CASE,
    MAX_CALL_DELAY_S,
    MAX_CASE_DELAY_S,
    CandidateIdentity,
    PacedGateway,
    run_candidate_evaluation,
)
from src.config.loader import AppConfig, load_params
from src.gateway.contracts import (
    GatewayError,
    GatewayErrorCategory,
    GatewayMessage,
    GatewayMessageRole,
    GatewayRequest,
    GatewayResult,
    ProviderUsage,
)
from tests.evaluation_support import (
    LoadedTier3GoldenSet,
    load_tier3_golden_set,
)

FIXTURE_DIR = Path(__file__).parent.parent / "fixtures"
MANIFEST = FIXTURE_DIR / "tier3_golden_manifest.json"
PARAMS = load_params("params.yaml")
PERSONA_MARKER = re.compile(r'"persona": "(cro|growth|capital)"')

IDENTITY = CandidateIdentity(
    git_commit="test-commit",
    prompt_version="test-prompt-digest",
    config_version="provisional-phase5",
    primary_provider="fake-primary",
    primary_model="fake-primary-model",
    fallback_provider="fake-fallback",
    fallback_model="fake-fallback-model",
)


def subset(*case_ids: str) -> LoadedTier3GoldenSet:
    """Return a subset of the versioned golden set in the requested order."""
    loaded = load_tier3_golden_set(MANIFEST)
    by_id = {case.record.case_id: case for case in loaded.cases}
    return LoadedTier3GoldenSet(
        set_version=loaded.set_version,
        cases=tuple(by_id[case_id] for case_id in case_ids),
    )


def verdict_json(
    persona: str,
    *,
    recommendation: str = "conditional",
    lean: float = 0.0,
    confidence: float = 0.8,
) -> str:
    """Build a schema-valid PersonaVerdict JSON string."""
    return json.dumps(
        {
            "persona": persona,
            "recommendation": recommendation,
            "lean": lean,
            "confidence": confidence,
            "rationale": f"RATIONALE-{persona.upper()} marker not to be retained.",
        }
    )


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
        fallback_used: bool = False,
        completion_tokens: int = 20,
    ) -> None:
        self.replies = replies
        self.cost_usd = cost_usd
        self.fallback_used = fallback_used
        self.completion_tokens = completion_tokens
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
            fallback_used=self.fallback_used,
            latency_ms=1.0,
            usage=ProviderUsage(
                prompt_tokens=10,
                completion_tokens=self.completion_tokens,
                total_tokens=10 + self.completion_tokens,
            ),
            cost_usd=self.cost_usd,
        )


class CaseGateway(PersonaGateway):
    """Gateway double that scripts replies per candidate case id."""

    def __init__(
        self,
        replies_by_case: dict[str, dict[str, str | GatewayError]],
        **kwargs: Any,
    ) -> None:
        super().__init__({}, **kwargs)
        self.replies_by_case = replies_by_case

    def complete(self, request: GatewayRequest) -> GatewayResult:
        case_id = request.correlation_id.removeprefix("tier3-candidate-")
        self.replies = self.replies_by_case[case_id]
        return super().complete(request)


def evaluate(
    golden_set: LoadedTier3GoldenSet,
    gateway: PersonaGateway,
    *,
    params: AppConfig = PARAMS,
    aggregate_cost_stop_usd: float = AGGREGATE_COST_STOP_USD,
    sleep: Callable[[float], None] | None = None,
    case_delay_s: float = 0.0,
    call_delay_s: float = 0.0,
):
    """Run the candidate evaluator against a scripted gateway."""
    kwargs: dict[str, Any] = {}
    if sleep is not None:
        kwargs["sleep"] = sleep
    return run_candidate_evaluation(
        golden_set,
        params,
        gateway,
        IDENTITY,
        aggregate_cost_stop_usd=aggregate_cost_stop_usd,
        case_delay_s=case_delay_s,
        call_delay_s=call_delay_s,
        **kwargs,
    )


def test_complete_match_is_ready_and_retains_no_completion_text() -> None:
    gateway = CaseGateway({"SC-01": agreed_replies(), "SC-02": diverged_replies()})
    evaluation = evaluate(subset("SC-01", "SC-02"), gateway)

    assert evaluation.cases_attempted == 2
    assert evaluation.cases_completed == 2
    assert evaluation.cases_failed == 0
    assert evaluation.cases[0].complete is True
    assert evaluation.cases[0].expected == "expected_converge"
    assert evaluation.cases[1].expected == "expected_diverge"
    assert evaluation.detection_rate == 1.0
    assert evaluation.false_escalation_rate == 0.0
    assert evaluation.promotion_ready is True
    assert evaluation.blockers == ()
    assert evaluation.stopped_reason is None

    payload = json.dumps(asdict(evaluation))
    assert "RATIONALE-" not in payload
    assert "raw prompts and completion text are not stored" in payload


def test_expected_diverge_case_is_detected() -> None:
    evaluation = evaluate(subset("SC-02"), PersonaGateway(diverged_replies()))

    assert evaluation.cases[0].expected == "expected_diverge"
    assert evaluation.detected_count == 1
    assert evaluation.detection_rate == 1.0
    assert evaluation.expected_converge_total == 0
    assert evaluation.false_escalation_rate is None


def test_gateway_failure_marks_case_incomplete_and_blocks_promotion() -> None:
    replies = agreed_replies()
    replies["growth"] = GatewayError(GatewayErrorCategory.CONNECTION_ERROR, "provider down")
    evaluation = evaluate(subset("SC-01"), PersonaGateway(replies))

    assert evaluation.cases[0].complete is False
    assert evaluation.cases_failed == 1
    assert evaluation.promotion_ready is False
    assert "incomplete_cases" in evaluation.blockers


def test_unknown_cost_stops_and_blocks_promotion() -> None:
    gateway = PersonaGateway(agreed_replies(), cost_usd=None)
    evaluation = evaluate(subset("SC-01"), gateway)

    assert evaluation.cases[0].cost_unknown is True
    assert evaluation.stopped_reason == "cost_unknown"
    assert evaluation.total_cost_usd is None
    assert evaluation.promotion_ready is False
    assert "unknown_cost" in evaluation.blockers


def test_fallback_provider_use_blocks_promotion() -> None:
    gateway = PersonaGateway(agreed_replies(), fallback_used=True)
    evaluation = evaluate(subset("SC-01"), gateway)

    assert evaluation.fallback_used is True
    assert evaluation.promotion_ready is False
    assert "fallback_provider_used" in evaluation.blockers


def test_per_case_call_breach_stops_before_starting_next_case() -> None:
    config = PARAMS.tier3.model_copy(update={"max_gateway_calls_per_report": 2})
    params = PARAMS.model_copy(update={"tier3": config})
    gateway = PersonaGateway(agreed_replies())

    evaluation = evaluate(subset("SC-01", "SC-02"), gateway, params=params)

    assert evaluation.stopped_reason == "per_case_bound_breach"
    assert "gateway_calls" in evaluation.cases[0].bounds_breached
    assert evaluation.cases_attempted == 1
    assert evaluation.cases_completed == 0
    assert "per_case_bound_breach" in evaluation.blockers
    assert "incomplete_cases" in evaluation.blockers
    assert evaluation.promotion_ready is False
    assert len(gateway.requests) == 3


def test_aggregate_cost_stop_blocks_remaining_cases() -> None:
    gateway = PersonaGateway(agreed_replies(), cost_usd=0.01)
    evaluation = evaluate(
        subset("SC-01", "SC-02"),
        gateway,
        aggregate_cost_stop_usd=0.02,
    )

    assert evaluation.stopped_reason == "aggregate_cost_stop"
    assert evaluation.cases_attempted == 1
    assert evaluation.cases_completed == 1
    assert "aggregate_cost_stop_reached" in evaluation.blockers
    assert evaluation.promotion_ready is False
    assert len(gateway.requests) == 3


def test_case_delay_paces_only_between_completed_cases() -> None:
    sleeps: list[float] = []
    gateway = CaseGateway({"SC-01": agreed_replies(), "SC-02": diverged_replies()})
    evaluation = evaluate(
        subset("SC-01", "SC-02"),
        gateway,
        sleep=sleeps.append,
        case_delay_s=1.5,
    )

    assert evaluation.cases_attempted == 2
    assert sleeps == [1.5]


def test_case_delay_is_skipped_when_run_stops() -> None:
    sleeps: list[float] = []
    evaluation = evaluate(
        subset("SC-01", "SC-02"),
        PersonaGateway(agreed_replies(), cost_usd=0.01),
        aggregate_cost_stop_usd=0.02,
        sleep=sleeps.append,
        case_delay_s=5.0,
    )

    assert evaluation.stopped_reason == "aggregate_cost_stop"
    assert sleeps == []


def test_zero_case_delay_does_not_sleep() -> None:
    sleeps: list[float] = []
    evaluate(
        subset("SC-01", "SC-02"),
        PersonaGateway(agreed_replies()),
        sleep=sleeps.append,
    )

    assert sleeps == []


def test_paced_gateway_spaces_calls_after_completion() -> None:
    now = [0.0]
    sleeps: list[float] = []

    def clock() -> float:
        return now[0]

    def sleep(seconds: float) -> None:
        sleeps.append(seconds)
        now[0] += seconds

    class TimedGateway:
        def complete(self, request: GatewayRequest) -> GatewayResult:
            now[0] += 1.0
            return GatewayResult(
                correlation_id=request.correlation_id,
                content="{}",
                provider="fake-provider",
                model="fake-model",
                latency_ms=1.0,
            )

    paced = PacedGateway(TimedGateway(), 5.0, clock=clock, sleep=sleep)
    request = GatewayRequest(
        correlation_id="pace",
        messages=[GatewayMessage(role=GatewayMessageRole.USER, content="ping")],
        max_tokens=32,
        temperature=0.0,
        json_mode=True,
    )

    paced.complete(request)
    paced.complete(request)

    assert sleeps == [5.0]


def test_zero_call_delay_does_not_sleep() -> None:
    sleeps: list[float] = []
    evaluate(
        subset("SC-01"),
        PersonaGateway(agreed_replies()),
        sleep=sleeps.append,
    )

    assert sleeps == []


@pytest.mark.parametrize("delay", [-0.1, MAX_CALL_DELAY_S + 0.1])
def test_call_delay_out_of_range_is_refused(delay: float) -> None:
    with pytest.raises(ValueError, match="call_delay_s"):
        evaluate(
            subset("SC-01"),
            PersonaGateway(agreed_replies()),
            sleep=lambda _: None,
            call_delay_s=delay,
        )


@pytest.mark.parametrize("delay", [-0.1, MAX_CASE_DELAY_S + 0.1])
def test_case_delay_out_of_range_is_refused(delay: float) -> None:
    with pytest.raises(ValueError, match="case_delay_s"):
        evaluate(
            subset("SC-01"),
            PersonaGateway(agreed_replies()),
            sleep=lambda _: None,
            case_delay_s=delay,
        )


def test_swap_gateway_providers_exchanges_pins() -> None:
    config = PARAMS.gateway
    assert config is not None

    swapped = candidate_module.swap_gateway_providers(config)

    assert swapped.primary == config.fallback
    assert swapped.fallback == config.primary
    assert swapped.cost_rates == config.cost_rates


def test_case_set_over_limit_is_refused() -> None:
    loaded = load_tier3_golden_set(MANIFEST)
    oversized = LoadedTier3GoldenSet(
        set_version=loaded.set_version,
        cases=tuple(loaded.cases[0] for _ in range(21)),
    )

    with pytest.raises(ValueError, match="at most 20 cases"):
        evaluate(oversized, PersonaGateway(agreed_replies()))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("max_gateway_calls_per_report", APPROVED_MAX_GATEWAY_CALLS_PER_CASE + 1),
        ("report_timeout_s", APPROVED_MAX_SECONDS_PER_CASE + 1.0),
        ("cost_cap_usd_per_report", APPROVED_MAX_COST_PER_CASE_USD + 0.01),
    ],
)
def test_over_budget_configuration_is_refused(field: str, value: float) -> None:
    config = PARAMS.tier3.model_copy(update={field: value})
    params = PARAMS.model_copy(update={"tier3": config})

    with pytest.raises(ValueError):
        evaluate(subset("SC-01"), PersonaGateway(agreed_replies()), params=params)


def test_over_approved_aggregate_stop_is_refused() -> None:
    with pytest.raises(ValueError, match="aggregate_cost_stop_usd"):
        evaluate(
            subset("SC-01"),
            PersonaGateway(agreed_replies()),
            aggregate_cost_stop_usd=AGGREGATE_COST_STOP_USD + 0.01,
        )


def test_dirty_working_tree_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_git(*args: str) -> str:
        return "abc123" if args[0] == "rev-parse" else " M src/agents/persona_worker.py"

    monkeypatch.setattr(candidate_module, "_git_output", fake_git)

    with pytest.raises(RuntimeError, match="dirty working tree"):
        candidate_module.resolve_candidate_identity(PARAMS)


def test_clean_tree_resolves_versioned_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_git(*args: str) -> str:
        return "abc123" if args[0] == "rev-parse" else ""

    monkeypatch.setattr(candidate_module, "_git_output", fake_git)

    identity = candidate_module.resolve_candidate_identity(PARAMS)

    assert identity.git_commit == "abc123"
    assert identity.prompt_version
    assert identity.config_version == PARAMS.tier3.calibration
    assert identity.primary_provider == PARAMS.gateway.primary.provider  # type: ignore[union-attr]


def test_missing_gateway_config_is_refused() -> None:
    params = PARAMS.model_copy(update={"gateway": None})

    with pytest.raises(RuntimeError, match="Gateway configuration"):
        candidate_module.resolve_candidate_identity(params)
